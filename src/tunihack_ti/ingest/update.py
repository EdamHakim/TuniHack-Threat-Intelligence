"""Update mode (`ingest --update`): add new rows on top of the snapshot, every few hours.

Rows already stored are never overwritten, so each keeps the version first seen. Each source is
its own step: a failing one is recorded in RUN.md and the run goes on. NVD is left out (it only
serves the CVSS baseline, scored on the frozen test window).
"""

import logging
import zipfile
from collections.abc import Callable, Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from tunihack_ti.ingest import ancs, certfr, cvelist, epss, kev, poc, vulnrichment
from tunihack_ti.ingest.client import make_client
from tunihack_ti.ingest.exceptions import IngestError
from tunihack_ti.ingest.pipeline import IngestJob
from tunihack_ti.settings import Ingest
from tunihack_ti.store import Store, StoreError
from tunihack_ti.store.schema import AddResult

log = logging.getLogger(__name__)

# a failed run leaves a gap; the look-back lets the next run catch advisories published in it
ADVISORY_LOOKBACK = timedelta(days=14)
# put_epss keeps only scores of CVEs already loaded: EPSS without today's CVEs loses them for good
DEPENDS_ON: dict[str, str] = {"epss": "cvelist"}
# what one broken source can raise (network, changed feed shape, bad zip, rolled-back write);
# anything else is a bug and should stop the run
STEP_ERRORS = (
    IngestError,
    StoreError,
    httpx.HTTPError,
    ValueError,
    KeyError,
    OSError,
    zipfile.BadZipFile,
)


class UpdateFailedError(IngestError):
    """Every source failed, so nothing new was published."""


class StepStatus(Enum):
    OK = "ok"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class StepContext:
    store: Store
    client: httpx.Client
    config: Ingest
    raw_dir: Path  # this run's own download folder: download() reuses files already on disk
    end: date
    pool_days: int


@dataclass(frozen=True, slots=True)
class StepResult:
    name: str
    status: StepStatus
    added: int = 0
    changed: int = 0
    detail: str = ""


Step = Callable[[StepContext], AddResult]


def cvelist_step(ctx: StepContext) -> AddResult:
    """Midnight bulk plus the hourly delta, so a run sees CVEs published since midnight.
    Bulk rows come first: on a key in both, the older (midnight) version is the one kept."""
    url, raw = ctx.config.cvelist_release_url, ctx.raw_dir / "cvelist"
    rows = list(cvelist.read_bulk(cvelist.fetch(ctx.client, url, raw), ctx.config.start))
    delta = cvelist.fetch_delta(ctx.client, url, raw)
    if delta is not None:
        rows += cvelist.read_delta(delta, ctx.config.start)
    return ctx.store.add_cves(rows)


def kev_step(ctx: StepContext) -> AddResult:
    path = kev.fetch(ctx.client, ctx.config.kev_url, ctx.raw_dir / "kev")
    return ctx.store.add_kev(kev.read(path))


def poc_step(ctx: StepContext) -> AddResult:
    path = poc.fetch(ctx.client, ctx.config.poc_url, ctx.raw_dir / "poc")
    return ctx.store.add_pocs(poc.read(path))


def ssvc_step(ctx: StepContext) -> AddResult:
    path = vulnrichment.fetch(ctx.client, ctx.config.vulnrichment_url, ctx.raw_dir / "ssvc")
    return ctx.store.add_ssvc(vulnrichment.read(path))


def certfr_step(ctx: StepContext) -> AddResult:
    since = advisory_since(ctx.store.latest_advisory_published(certfr.SOURCE), ctx.config.start)
    url = ctx.config.certfr_url
    files = certfr.fetch(ctx.client, url, ctx.raw_dir / "certfr", since, 4)
    return ctx.store.add_advisories(certfr.read(files, url, since))


def ancs_step(ctx: StepContext) -> AddResult:
    since = advisory_since(ctx.store.latest_advisory_published(ancs.SOURCE), ctx.config.start)
    pages = ancs.fetch(ctx.client, ctx.config.ancs_url, ctx.raw_dir / "ancs", since, 2)
    return ctx.store.add_advisories(ancs.read(pages, ctx.config.ancs_url))


def epss_step(ctx: StepContext) -> AddResult:
    """Days not loaded yet; a day FIRST has not published (yet) is skipped by epss.fetch."""
    loaded = ctx.store.epss_days()
    wanted = [d for d in epss.days(ctx.config.start, ctx.end) if d not in loaded]
    paths = epss.fetch(
        ctx.client, ctx.config.epss_url, ctx.raw_dir / "epss", wanted, ctx.config.workers
    )
    added = sum(ctx.store.put_epss(epss.describe(p), ctx.pool_days) for p in sorted(paths))
    return AddResult(added=added, changed=0)


STEPS: dict[str, Step] = {
    "cvelist": cvelist_step,
    "kev": kev_step,
    "poc": poc_step,
    "ssvc": ssvc_step,
    "certfr": certfr_step,
    "ancs": ancs_step,
    "epss": epss_step,
}


def advisory_since(latest: date | None, start: date) -> date:
    return start if latest is None else max(start, latest - ADVISORY_LOOKBACK)


def update(
    job: IngestJob, steps: Mapping[str, Step] = STEPS, client: httpx.Client | None = None
) -> list[StepResult]:
    """Run every step on the snapshot, then export it with RUN.md.

    Raises UpdateFailedError, leaving the snapshot untouched, when no step succeeded."""
    ran_at = datetime.now(UTC)
    job.config.raw_dir.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        store = stack.enter_context(Store.from_snapshot(job.snapshot_dir, writable=True))
        http = client or stack.enter_context(make_client())
        raw = Path(stack.enter_context(TemporaryDirectory(dir=job.config.raw_dir)))
        ctx = StepContext(store, http, job.config, raw, job.end, job.pool_days)
        results: dict[str, StepResult] = {}
        for name, step in steps.items():
            results[name] = run_step(name, step, ctx, results)
        if not any(r.status is StepStatus.OK for r in results.values()):
            raise UpdateFailedError(f"every source failed: {render_failures(results)}")
        store.export_snapshot(job.snapshot_dir)
    done = list(results.values())
    run_md = render_run(done, ran_at, job.config.history_since)
    (job.snapshot_dir / "RUN.md").write_text(run_md, "utf-8")
    return done


def run_step(name: str, step: Step, ctx: StepContext, done: Mapping[str, StepResult]) -> StepResult:
    needed = DEPENDS_ON.get(name)
    if needed is not None and needed in done and done[needed].status is not StepStatus.OK:
        log.warning("%s: skipped, %s did not succeed", name, needed)
        return StepResult(name, StepStatus.SKIPPED, detail=f"{needed} did not succeed")
    try:
        added = step(ctx)
    except STEP_ERRORS as e:
        log.warning("%s: failed: %s", name, e)  # recorded and survived, not re-raised
        return StepResult(name, StepStatus.FAILED, detail=str(e))
    log.info("%s: +%d rows, %d changed", name, added.added, added.changed)
    return StepResult(name, StepStatus.OK, added.added, added.changed)


def render_failures(results: Mapping[str, StepResult]) -> str:
    return "; ".join(f"{r.name}: {r.detail}" for r in results.values())


def render_run(results: list[StepResult], ran_at: datetime, history_since: date) -> str:
    lines = [
        "# Snapshot refresh",
        "",
        f"Ran at {ran_at:%Y-%m-%d %H:%M} UTC. Rows are only added, never overwritten.",
        f"Edit history kept from {history_since}: CNA edits made before that day are not kept.",
        "",
        "| Source | Status | Added | Changed (kept as first seen) | Detail |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        detail = r.detail.replace("|", "/").replace("\n", " ")[:200]
        lines.append(f"| {r.name} | {r.status.value} | {r.added} | {r.changed} | {detail} |")
    return "\n".join(lines) + "\n"
