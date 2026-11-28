"""Unit tests for the EWMA + CUSUM detector (F7)."""

from datetime import date, timedelta

from tunihack_ti.settings import Trends
from tunihack_ti.trends.detect import detect_alarms
from tunihack_ti.trends.schema import DailySeries

D = date(2025, 4, 15)
CFG = Trends(
    history_days=30,
    alpha=0.2,
    drift=0.5,
    threshold=4.0,
    min_count=3,
    ewma_floor=0.5,
    momentum_bonus=1.15,
)


def series(counts: dict[date, int], key: str = "Langflow") -> DailySeries:
    return DailySeries(key=key, kind="family", counts=counts)


def quiet_then_burst(quiet: int = 20, burst_days: int = 3, burst: int = 8) -> dict[date, int]:
    counts: dict[date, int] = {}
    for i in range(quiet):
        counts[D - timedelta(days=quiet + burst_days - 1 - i)] = 0
    for i in range(burst_days):
        counts[D - timedelta(days=burst_days - 1 - i)] = burst
    return counts


def test_spike_raises_alarm_with_since_and_ratio():
    alarm = detect_alarms(series(quiet_then_burst()), D, CFG)
    assert alarm is not None
    assert alarm.key == "Langflow"
    assert alarm.kind == "family"
    assert alarm.statistic >= 2.0
    assert alarm.since <= D
    assert (D - alarm.since).days < 7


def test_flat_series_no_alarm():
    counts = {D - timedelta(days=i): 1 for i in range(30)}
    assert detect_alarms(series(counts), D, CFG) is None


def test_below_min_count_no_alarm():
    counts = quiet_then_burst(burst=2)
    assert detect_alarms(series(counts), D, CFG) is None


def test_spike_is_measured_against_the_baseline_before_it():
    """Flat 2/day, then 8 today: the ratio is 8 / 2, not 8 over an EWMA that already
    absorbed part of today's spike."""
    counts = {D - timedelta(days=i): 2 for i in range(1, 30)}
    counts[D] = 8
    alarm = detect_alarms(series(counts), D, CFG)
    assert alarm is not None
    assert alarm.statistic == 4.0
    assert alarm.since == D
