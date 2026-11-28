"""EWMA baseline + one-sided CUSUM burst detection (F7)."""

from datetime import date, timedelta

from tunihack_ti.api.schemas import TrendAlarm
from tunihack_ti.settings import Trends
from tunihack_ti.trends.schema import DailySeries


def detect_alarms(series: DailySeries, as_of: date, cfg: Trends) -> TrendAlarm | None:
    """Return an active alarm on `as_of`, or None when the series is quiet that day."""
    start = as_of - timedelta(days=cfg.history_days - 1)
    days: list[date] = []
    day = start
    while day <= as_of:
        days.append(day)
        day += timedelta(days=1)

    ewma: float | None = None
    cusum = 0.0
    run_start: date | None = None
    today_count = 0
    today_baseline = cfg.ewma_floor

    for d in days:
        count = float(series.counts.get(d, 0))
        # residual against the baseline *before* today: updating the EWMA with today's count
        # first would let a spike absorb a share (alpha) of itself
        baseline = count if ewma is None else ewma
        residual = count - baseline
        ewma = cfg.alpha * count + (1.0 - cfg.alpha) * baseline
        cusum = max(0.0, cusum + residual - cfg.drift)
        if cusum > 0 and run_start is None:
            run_start = d
        if cusum == 0.0:
            run_start = None
        if d == as_of:
            today_count = int(count)
            today_baseline = baseline

    if cusum < cfg.threshold or today_count < cfg.min_count or run_start is None:
        return None

    ratio = today_count / max(today_baseline, cfg.ewma_floor)
    return TrendAlarm(
        key=series.key,
        kind=series.kind,
        since=run_start,
        statistic=round(ratio, 1),
    )
