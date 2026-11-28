"""Smoke F7 against the committed snapshot (offline demo data)."""

from datetime import date

import pytest

from tunihack_ti.profiles import load_profiles
from tunihack_ti.rank import make_ranker
from tunihack_ti.rank.ranking import Ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store

# validation-window days: never chosen by peeking at test-window KEV (AGENTS.md)
SMOKE_DAYS = (date(2025, 3, 15), date(2025, 4, 15), date(2025, 5, 1), date(2025, 6, 15))


@pytest.fixture(scope="module")
def ranker() -> Ranker:
    s = get_settings()
    return make_ranker(Store.from_snapshot(s.snapshot_dir), s.rank, s.pool_days, s.trends)


def test_snapshot_trends_contract(ranker: Ranker):
    day = SMOKE_DAYS[1]
    alarms = ranker.trends(day, None)
    assert isinstance(alarms, list)
    for a in alarms:
        assert a.kind in {"family", "cwe"}
        assert a.since <= day
        assert a.statistic > 0


def test_snapshot_trends_fire_on_some_validation_day(ranker: Ranker):
    assert any(ranker.trends(day, None) for day in SMOKE_DAYS)


def test_snapshot_trends_profile_filters_families(ranker: Ranker):
    day = next(d for d in SMOKE_DAYS if ranker.trends(d, None))
    ai = load_profiles()["ai-startup"]
    wanted = {a.family for a in ai.assets}
    for alarm in ranker.trends(day, ai):
        if alarm.kind == "family":
            assert alarm.key in wanted


def test_trends_cache_returns_same_object(ranker: Ranker):
    day = SMOKE_DAYS[1]
    first = ranker.trends(day, None)
    second = ranker.trends(day, None)
    assert first is second
