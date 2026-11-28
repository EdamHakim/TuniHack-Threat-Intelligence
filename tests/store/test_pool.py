"""Pool membership and 90-day KEV labels (frozen label rule, AGENTS.md)."""

from datetime import date, timedelta

import pytest

from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, KevRecord

D = date(2025, 3, 10)


def cve(cve_id: str, published: date, vendors=None, products=None) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=vendors or ["Acme"],
        products=products or [],
        cwes=[],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def kev(cve_id: str, added: date) -> KevRecord:
    return KevRecord(
        cve_id=cve_id, first_seen=added, vendor="Acme", product="Widget", ransomware="Unknown"
    )


@pytest.fixture
def store():
    s = Store.open()
    s.replace_cves(
        [
            cve("CVE-IN29", D - timedelta(29), ["Acme"], ["Widget"]),
            cve("CVE-OUT30", D - timedelta(30)),
            cve("CVE-FUTURE", D + timedelta(1)),
            cve("CVE-KEVD", D - timedelta(2)),
        ]
    )
    s.replace_kev([kev("CVE-KEVD", D)])
    yield s
    s.close()


def test_pool_window_is_30_days(store):
    rows = {r["cve_id"]: r for r in store.model_pool([D], 30, 90).to_pylist()}
    assert "CVE-IN29" in rows and "CVE-OUT30" not in rows and "CVE-FUTURE" not in rows
    r = rows["CVE-IN29"]
    assert r["published"] == D - timedelta(29)
    assert r["vendors"] == ["Acme"] and r["products"] == ["Widget"]
    assert r["label"] is False and r["kev_date"] is None


def test_pool_excludes_cves_already_in_kev(store):
    assert "CVE-KEVD" not in {r["cve_id"] for r in store.model_pool([D], 30, 90).to_pylist()}


@pytest.mark.parametrize(
    ("added", "label"),
    [(D + timedelta(1), True), (D + timedelta(90), True), (D + timedelta(91), False)],
)
def test_label_boundaries(added, label):
    s = Store.open()
    s.replace_cves([cve("CVE-X", D)])
    s.replace_kev([kev("CVE-X", added)])
    (row,) = s.model_pool([D], 30, 90).to_pylist()
    s.close()
    assert row["label"] is label and row["kev_date"] == added


def test_pool_many_days_one_query(store):
    rows = store.model_pool([D + timedelta(1), D], 30, 90).to_pylist()
    assert {r["day"] for r in rows} == {D, D + timedelta(1)}
    assert [(r["day"], r["cve_id"]) for r in rows] == sorted((r["day"], r["cve_id"]) for r in rows)
