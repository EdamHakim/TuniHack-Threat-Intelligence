"""Ranker caches trend alarms per (as_of, profile)."""

from datetime import date, timedelta

from tunihack_ti.profiles import Asset, Profile
from tunihack_ti.rank import make_ranker
from tunihack_ti.settings import Trends, get_settings
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord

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


def cve(cve_id: str, published: date) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Langflow"],
        products=["langflow"],
        cwes=["CWE-78"],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def test_trends_lru_reuses_result():
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    rows.extend(cve(f"CVE-B{i}", D) for i in range(6))
    store.replace_cves(rows)
    ranker = make_ranker(
        store,
        get_settings().rank.model_copy(update={"likelihood": "epss"}),
        pool_days=30,
        trends=CFG,
    )
    first = ranker.trends(D, None)
    second = ranker.trends(D, None)
    assert first is second
    other = Profile(
        id="ai", name="ai", assets=[Asset(family="Langflow", criticality="internet-facing")]
    )
    profiled = ranker.trends(D, other)
    assert profiled is not first
    assert ranker.trends(D, other) is profiled
