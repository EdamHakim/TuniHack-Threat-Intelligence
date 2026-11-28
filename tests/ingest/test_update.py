"""Update mode: one failing source never stops the run; nothing is published when all fail."""

import zipfile
from datetime import date
from pathlib import Path

import httpx
import pytest

from tunihack_ti.ingest import epss
from tunihack_ti.ingest import update as update_mod
from tunihack_ti.ingest.exceptions import IngestError
from tunihack_ti.ingest.pipeline import IngestJob
from tunihack_ti.ingest.update import (
    STEPS,
    StepContext,
    StepStatus,
    UpdateFailedError,
    advisory_since,
    update,
)
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store
from tunihack_ti.store.schema import AddResult, CveRecord


def ok_step(ctx: StepContext) -> AddResult:
    return AddResult(added=1, changed=0)


def failing_step(ctx: StepContext) -> AddResult:
    raise IngestError("feed down")


def offline_step(ctx: StepContext) -> AddResult:
    raise httpx.ConnectError("no network")


@pytest.fixture
def job(tmp_path: Path) -> IngestJob:
    snapshot = tmp_path / "snapshot"
    with Store.open() as s:
        s.replace_cves(
            [
                CveRecord(
                    cve_id="CVE-A",
                    first_seen=date(2026, 11, 1),
                    date_updated=None,
                    assigner="acme",
                    vendors=[],
                    products=[],
                    cwes=[],
                    cvss_score=None,
                    cvss_version=None,
                    description=None,
                )
            ]
        )
        s.export_snapshot(snapshot)
    config = get_settings().ingest.model_copy(update={"raw_dir": tmp_path / "raw"})
    return IngestJob(config=config, end=date(2026, 11, 28), pool_days=30, snapshot_dir=snapshot)


def statuses(results: list[update_mod.StepResult]) -> dict[str, StepStatus]:
    return {r.name: r.status for r in results}


def run(job: IngestJob, steps: dict) -> list[update_mod.StepResult]:
    with httpx.Client() as client:  # never used by fake steps
        return update(job, steps=steps, client=client)


def test_failing_step_does_not_stop_run(job):
    before = (job.snapshot_dir / "cve.parquet").stat().st_mtime_ns
    results = run(job, {"a": ok_step, "b": failing_step})
    assert statuses(results) == {"a": StepStatus.OK, "b": StepStatus.FAILED}
    assert (job.snapshot_dir / "cve.parquet").stat().st_mtime_ns != before
    assert "b" in (job.snapshot_dir / "RUN.md").read_text("utf-8")


def test_all_steps_failed_raises_and_keeps_snapshot(job):
    before = {p.name: p.stat().st_mtime_ns for p in job.snapshot_dir.glob("*.parquet")}
    with pytest.raises(UpdateFailedError):
        run(job, {"a": failing_step, "b": offline_step})
    after = {p.name: p.stat().st_mtime_ns for p in job.snapshot_dir.glob("*.parquet")}
    assert after == before
    assert not (job.snapshot_dir / "RUN.md").exists()


def test_epss_skipped_when_cvelist_failed(job):
    called: list[StepContext] = []

    results = run(job, {"cvelist": failing_step, "kev": ok_step, "epss": called.append})
    assert statuses(results)["epss"] is StepStatus.SKIPPED
    assert called == []


def broken_feed_step(ctx: StepContext) -> AddResult:
    raise KeyError("reference")  # a feed changed its JSON shape


def bad_zip_step(ctx: StepContext) -> AddResult:
    raise zipfile.BadZipFile("truncated delta")


@pytest.mark.parametrize("step", [broken_feed_step, bad_zip_step])
def test_parse_errors_count_as_failed(job, step):
    results = run(job, {"a": ok_step, "b": step})
    assert statuses(results) == {"a": StepStatus.OK, "b": StepStatus.FAILED}


def test_httpx_error_counts_as_failed(job):
    results = run(job, {"a": ok_step, "b": offline_step})
    assert statuses(results)["b"] is StepStatus.FAILED


def test_advisory_since():
    start = date(2023, 3, 7)
    assert advisory_since(None, start) == start
    assert advisory_since(date(2026, 11, 20), start) == date(2026, 11, 6)
    assert advisory_since(date(2023, 3, 10), start) == start


def test_epss_step_unpublished_day_is_ok(job, monkeypatch):
    monkeypatch.setattr(epss, "fetch", lambda *args, **kwargs: [])  # every day 404
    results = run(job, {"cvelist": ok_step, "epss": STEPS["epss"]})
    (epss_result,) = [r for r in results if r.name == "epss"]
    assert epss_result.status is StepStatus.OK
    assert epss_result.added == 0
