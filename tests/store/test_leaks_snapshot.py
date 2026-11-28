"""Leak checks on the real snapshot (~30 s to load, so one store per module)."""

from datetime import date

import pytest
from test_pool import EVAL_ONLY

from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store

pytestmark = [
    pytest.mark.snapshot,
    pytest.mark.skipif(
        not (get_settings().snapshot_dir / "cve.parquet").exists(), reason="no snapshot"
    ),
]


@pytest.fixture(scope="module")
def snapshot_store():
    with Store.from_snapshot(get_settings().snapshot_dir) as s:
        yield s


@pytest.mark.parametrize("day", [date(2024, 6, 3), date(2025, 3, 3), date(2025, 9, 1)])
def test_real_pool_ignores_the_future(snapshot_store, day):
    a = snapshot_store.model_pool([day], 30, 90).drop_columns(EVAL_ONLY)
    with snapshot_store.truncated(day) as cut:
        assert a.equals(cut.model_pool([day], 30, 90).drop_columns(EVAL_ONLY))


def test_advisory_revision_dates_hide_little_before_kev(snapshot_store):
    shares = snapshot_store.redated_shares()
    print("redated_shares", shares, "edited>30d", snapshot_store.edited_cve_count(30))
    assert set(shares) == {"advisory", "ssvc"}
    assert shares["advisory"] <= 0.10, shares
