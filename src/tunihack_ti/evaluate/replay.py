"""F8 Time Machine events from the real ranker: `uv run python -m tunihack_ti.evaluate.replay`.

For each KEV addition in the test window that a reader could have been warned about (the CVE
sat in their pool within `label_days` before its KEV date), the first day it was in their
top k. The ranker sees only data public on each day; only the KEV dates (the label) look
ahead. Writes `<out_dir>/replay-test.json`, which GET /replay/events serves.

Regenerate it with the chosen model, alongside the final `make evidence` run.
"""

from datetime import date, timedelta

from pydantic import BaseModel

from tunihack_ti.api.schemas import ReplayEvent
from tunihack_ti.evaluate.guard import EVIDENCE_FILE, refuse_test_run
from tunihack_ti.evaluate.harness import windows
from tunihack_ti.evaluate.schema import Window
from tunihack_ti.profiles import Profile, load_profiles
from tunihack_ti.rank import Ranker, make_ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store

GLOBAL = "global"  # key of the no-profile replay; preset ids are never "global"
FILE_NAME = "replay-test.json"


class ReplayFile(BaseModel):
    start: date
    end: date
    k: int
    likelihood: str
    events: dict[str, list[ReplayEvent]]  # GLOBAL or a preset profile id → events


def replay_events(
    ranker: Ranker,
    kev: dict[str, date],
    profile: Profile | None,
    window: Window,
    k: int,
    label_days: int,
) -> list[ReplayEvent]:
    """Walk from `label_days` before the window, so early KEV additions get their lead too."""
    catchable: set[str] = set()
    first: dict[str, date] = {}
    day = window.start - timedelta(days=label_days)
    while day < window.end:
        watch = ranker.watch(day, k, profile)
        horizon = day + timedelta(days=label_days)
        for cve_id in watch.pool:
            added = kev.get(cve_id)
            if added is None or not day < added <= horizon:
                continue
            if not window.start <= added <= window.end:
                continue
            catchable.add(cve_id)
            if cve_id in watch.top:
                first.setdefault(cve_id, day)
        day += timedelta(days=1)
    return [
        ReplayEvent(
            cve_id=c,
            kev_date=kev[c],
            first_top20=first.get(c),
            lead_days=(kev[c] - first[c]).days if c in first else None,
        )
        for c in sorted(sorted(catchable), key=kev.__getitem__)  # by KEV date, then ID
    ]


def main() -> None:
    s = get_settings()
    window = windows(s.split)["test"]
    refuse_test_run(
        s.rank.likelihood,
        s.model.dir / "scores.parquet",
        window,
        s.evaluate.out_dir / EVIDENCE_FILE,
    )
    readers: dict[str, Profile | None] = {GLOBAL: None, **load_profiles()}
    with Store.from_snapshot(s.snapshot_dir) as store:
        ranker = make_ranker(store, s.rank, s.pool_days, s.trends)
        kev = store.kev_dates()
        events: dict[str, list[ReplayEvent]] = {}
        for name, profile in readers.items():
            events[name] = replay_events(ranker, kev, profile, window, s.k, s.label_days)
            print(f"{name}: {len(events[name])} events")
    out = ReplayFile(
        start=window.start, end=window.end, k=s.k, likelihood=s.rank.likelihood, events=events
    )
    s.evaluate.out_dir.mkdir(parents=True, exist_ok=True)
    path = s.evaluate.out_dir / FILE_NAME
    path.write_text(out.model_dump_json(indent=2) + "\n", "utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
