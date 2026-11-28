"""F8 replay events: first top-k day before the KEV date, misses, and the label horizon."""

from datetime import date, timedelta

from tunihack_ti.evaluate.replay import replay_events
from tunihack_ti.evaluate.schema import Window
from tunihack_ti.profiles import Profile
from tunihack_ti.rank.schema import Watch

WINDOW = Window("test", date(2025, 7, 1), date(2025, 7, 31))
LABEL = 10
CAUGHT, MISSED, EARLY, LATE, LONG = "CVE-1", "CVE-2", "CVE-3", "CVE-4", "CVE-5"
KEV = {
    CAUGHT: date(2025, 7, 5),
    MISSED: date(2025, 7, 20),
    EARLY: date(2025, 6, 30),  # before the window: not an event
    LATE: date(2025, 8, 2),  # after the window: not an event
    LONG: date(2025, 7, 25),  # in the pool, but only more than LABEL days before KEV
}


class StubRanker:
    """In the pool every day; CAUGHT in the top k from 2 Jul, LONG on 1 Jul only."""

    def __init__(self) -> None:
        self.days: list[date] = []

    def watch(self, as_of: date, k: int, profile: Profile | None) -> Watch:
        self.days.append(as_of)
        pool = {CAUGHT, MISSED, EARLY, LATE} | ({LONG} if as_of <= date(2025, 7, 1) else set())
        top = {CAUGHT} if as_of >= date(2025, 7, 2) else set()
        top |= {LONG} if as_of == date(2025, 7, 1) else set()
        return Watch(
            pool=frozenset(pool - {c for c in pool if KEV[c] <= as_of}), top=frozenset(top)
        )


def run() -> tuple[StubRanker, list[tuple[str, date | None, int | None]]]:
    ranker = StubRanker()
    events = replay_events(ranker, KEV, None, WINDOW, 20, LABEL)  # pyright: ignore[reportArgumentType]
    return ranker, [(e.cve_id, e.first_top20, e.lead_days) for e in events]


def test_caught_and_missed_in_kev_order():
    _, events = run()
    assert events == [(CAUGHT, date(2025, 7, 2), 3), (MISSED, None, None)]


def test_walk_starts_label_days_before_the_window():
    ranker, _ = run()
    assert ranker.days[0] == WINDOW.start - timedelta(days=LABEL)
    assert ranker.days[-1] < WINDOW.end


def test_top_k_more_than_label_days_before_kev_is_no_warning():
    # LONG was top k on 1 Jul, 24 days before its KEV date: outside the frozen label
    _, events = run()
    assert LONG not in [c for c, _, _ in events]
