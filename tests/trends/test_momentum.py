"""Emerging badge and momentum bonus from active F7 alarms."""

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


def cve(cve_id: str, published: date, product: str = "langflow") -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Langflow"],
        products=[product],
        cwes=["CWE-78"],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def test_emerging_story_gets_momentum_bonus(tmp_path):
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=25 + i)) for i in range(3)]
    n = 0
    for j in range(3):
        for _ in range(3):
            rows.append(cve(f"CVE-B{n}", D - timedelta(days=j)))
            n += 1
    # nine CVEs over the last 3 days on Langflow → burst
    store.replace_cves(rows)

    settings = get_settings().rank.model_copy(
        update={"families_path": get_settings().rank.families_path, "likelihood": "epss"}
    )
    ranker = make_ranker(store, settings, pool_days=30, trends=CFG)
    profile = Profile(
        id="ai",
        name="ai",
        assets=[Asset(family="Langflow", criticality="internet-facing")],
    )
    result = ranker.rank_profile(profile, D, k=20)
    assert result.stories, "expected Langflow stories in the burst window"
    assert any(s.emerging for s in result.stories)
    emerging = next(s for s in result.stories if s.emerging)
    assert emerging.score.momentum == 1.15


def test_quiet_day_keeps_momentum_one():
    store = Store.open()
    store.replace_cves([cve("CVE-1", D - timedelta(days=5))])
    ranker = make_ranker(
        store,
        get_settings().rank.model_copy(update={"likelihood": "epss"}),
        pool_days=30,
        trends=CFG,
    )
    profile = Profile(
        id="ai",
        name="ai",
        assets=[Asset(family="Langflow", criticality="internet-facing")],
    )
    stories = ranker.rank_profile(profile, D, k=20).stories
    assert stories
    assert all(not s.emerging and s.score.momentum == 1.0 for s in stories)
