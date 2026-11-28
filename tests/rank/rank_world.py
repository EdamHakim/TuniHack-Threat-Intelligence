"""A small day-D world for the ranking tests (synthetic CVE IDs, real product names)."""

import gzip
from datetime import date, timedelta
from pathlib import Path

from tunihack_ti.rank.families import FamilyMatcher, load_families
from tunihack_ti.rank.likelihood import make_likelihood
from tunihack_ti.rank.ranking import RankConfig, Ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, EpssFile

D = date(2025, 3, 10)
A = "CVE-2025-0001"  # Fortinet FortiOS, EPSS 0.9
B = "CVE-2025-0002"  # Oracle MySQL Server, EPSS 0.9
P = "CVE-2025-0003"  # a WordPress plugin, EPSS 0.9
C = "CVE-2025-0004"  # Microsoft Windows Server 2022, EPSS 0.5, CNA record edited after D
N = "CVE-2025-0005"  # Acme Widget, CVSS 9.8, EPSS 0.95: in no preset profile
U = "CVE-2025-0006"  # Fortinet FortiOS, no EPSS yet

PRODUCTS: dict[str, tuple[str, str]] = {
    A: ("Fortinet", "FortiOS"),
    B: ("Oracle Corporation", "MySQL Server"),
    P: ("thimpress", "LearnPress – WordPress LMS Plugin for Create and Sell Online Courses"),
    C: ("Microsoft", "Windows Server 2022"),
    N: ("Acme", "Widget"),
    U: ("Fortinet", "FortiOS"),
}
EPSS = {A: 0.9, B: 0.9, P: 0.9, C: 0.5, N: 0.95}


def cve(cve_id: str, vendor: str, product: str) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=D - timedelta(days=5),
        date_updated=D + timedelta(days=5) if cve_id == C else None,
        assigner="acme",
        vendors=[vendor],
        products=[product],
        cwes=[],
        cvss_score=9.8 if cve_id == N else 5.0,
        cvss_version="3.1",
        description=None,
    )


def build_store(tmp_path: Path) -> Store:
    s = Store.open()
    s.replace_cves([cve(i, v, p) for i, (v, p) in PRODUCTS.items()])
    day = D - timedelta(days=1)
    path = tmp_path / "epss.csv.gz"
    rows = "".join(f"{i},{e},0.5\n" for i, e in EPSS.items())
    with gzip.open(path, "wt") as f:
        f.write(f"#model_version:v2025.03.14,score_date:{day}\ncve,epss,percentile\n{rows}")
    s.put_epss(EpssFile(path=str(path), score_date=day, model_version="v", skip_lines=1), 30)
    return s


def build_ranker(store: Store) -> Ranker:
    s = get_settings()
    matcher = FamilyMatcher(
        load_families(s.rank.families_path), s.rank.fuzzy_threshold, s.rank.fuzzy_min_len
    )
    config = RankConfig(pool_days=s.pool_days, plugin_weight=s.rank.plugin_weight)
    return Ranker(store, make_likelihood("epss", store), matcher, config)
