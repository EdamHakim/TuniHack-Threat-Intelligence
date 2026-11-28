"""Leakage tests for the F5 ranking queries: the day-D pool and EPSS as of D."""

import gzip
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, EpssFile, KevRecord

D = date(2025, 3, 10)


def cve(cve_id: str, published: date) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Acme"],
        products=["Widget"],
        cwes=[],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def kev(cve_id: str, added: date) -> KevRecord:
    return KevRecord(
        cve_id=cve_id, first_seen=added, vendor="Acme", product="Widget", ransomware="Unknown"
    )


def put_epss(store: Store, tmp_path: Path, day: date, rows: str) -> None:
    path = tmp_path / f"epss_{day}.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write(f"#model_version:v2025.03.14,score_date:{day}\ncve,epss,percentile\n{rows}")
    store.put_epss(
        EpssFile(path=str(path), score_date=day, model_version="v2025.03.14", skip_lines=1),
        window_days=30,
    )


def pool_ids(store: Store, day: date) -> list[str]:
    return store.pool(day, 30).column("cve_id").to_pylist()


def test_pool_window_bounds():
    s = Store.open()
    s.replace_cves(
        [
            cve("CVE-OLD", D - timedelta(days=30)),
            cve("CVE-EDGE", D - timedelta(days=29)),
            cve("CVE-TODAY", D),
            cve("CVE-FUTURE", D + timedelta(days=1)),
        ]
    )
    assert pool_ids(s, D) == ["CVE-EDGE", "CVE-TODAY"]


def test_pool_drops_only_kev_known_on_d():
    s = Store.open()
    s.replace_cves([cve("CVE-KNOWN", D), cve("CVE-LATER", D)])
    s.replace_kev([kev("CVE-KNOWN", D), kev("CVE-LATER", D + timedelta(days=1))])
    # a CVE that enters KEV after D is a future positive: it must stay in the pool
    assert pool_ids(s, D) == ["CVE-LATER"]


def test_epss_as_of_takes_latest_row_not_after_d(tmp_path):
    s = Store.open()
    s.replace_cves([cve("CVE-A", D - timedelta(days=5))])
    for offset, score in ((-2, "0.1"), (-1, "0.2"), (1, "0.9")):
        put_epss(s, tmp_path, D + timedelta(days=offset), f"CVE-A,{score},0.5\n")
    rows = s.epss_as_of(["CVE-A"], D).to_pylist()
    assert [(r["cve_id"], r["first_seen"], r["epss"]) for r in rows] == [
        ("CVE-A", D - timedelta(days=1), 0.2)
    ]


def test_epss_as_of_omits_cves_without_rows(tmp_path):
    s = Store.open()
    s.replace_cves([cve("CVE-A", D - timedelta(days=5)), cve("CVE-B", D - timedelta(days=5))])
    put_epss(s, tmp_path, D, "CVE-A,0.3,0.5\n")
    assert s.epss_as_of(["CVE-A", "CVE-B"], D).column("cve_id").to_pylist() == ["CVE-A"]
    assert s.epss_as_of([], D).num_rows == 0


def test_reads_are_safe_from_many_threads():
    # FastAPI runs sync endpoints in a threadpool over the one shared Store
    store = Store.open()
    store.replace_cves([cve(f"CVE-2025-{i:04d}", D - timedelta(days=1)) for i in range(200)])
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = [f.result() for f in [pool.submit(pool_ids, store, D) for _ in range(64)]]
    assert all(len(r) == 200 for r in results)
