"""Point-in-time trend alarms as of day D (F7)."""

from collections.abc import Sequence
from datetime import date, timedelta

from tunihack_ti.api.schemas import TrendAlarm
from tunihack_ti.rank.families import FamilyMatcher
from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.trends.detect import detect_alarms
from tunihack_ti.trends.series import build_series


def alarms_as_of(
    store: Store,
    matcher: FamilyMatcher,
    as_of: date,
    cfg: Trends,
    family_names: Sequence[str],
) -> list[TrendAlarm]:
    """Active burst alarms on `as_of`, using only CVE births on or before that day."""
    start = as_of - timedelta(days=cfg.history_days - 1)
    series = build_series(store, matcher, start, as_of, family_names)
    alarms = [a for s in series if (a := detect_alarms(s, as_of, cfg)) is not None]
    return sorted(alarms, key=lambda a: (-a.statistic, a.kind, a.key))
