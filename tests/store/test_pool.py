"""Pool membership and 90-day KEV labels (frozen label rule, AGENTS.md)."""

from datetime import date, timedelta

import pytest

from tunihack_ti.store import Store
from tunihack_ti.store.schema import AdvisoryRecord, CveRecord, KevRecord, NvdCvssRecord, PocRecord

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
    with Store.open() as s:
        s.replace_cves([cve("CVE-X", D)])
        s.replace_kev([kev("CVE-X", added)])
        (row,) = s.model_pool([D], 30, 90).to_pylist()
    assert row["label"] is label and row["kev_date"] == added


def test_pool_many_days_one_query(store):
    rows = store.model_pool([D + timedelta(1), D], 30, 90).to_pylist()
    assert {r["day"] for r in rows} == {D, D + timedelta(1)}
    assert [(r["day"], r["cve_id"]) for r in rows] == sorted((r["day"], r["cve_id"]) for r in rows)


def _epss(s: Store, cve_id: str, day: date, epss: float, pct: float, model: str) -> None:
    s._run("INSERT INTO epss VALUES (?, ?, ?, ?, ?)", [cve_id, day, epss, pct, model])


def _poc(cve_id: str, day: date, fork: bool = False) -> PocRecord:
    return PocRecord(cve_id=cve_id, first_seen=day, url=f"https://x/{cve_id}/{day}", fork=fork)


def _adv(adv_id: str, day: date, source: str, cves: list[str]) -> AdvisoryRecord:
    return AdvisoryRecord(
        advisory_id=adv_id,
        first_seen=day,
        published=day,
        source=source,
        title="t",
        url="https://x",
        cve_ids=cves,
    )


@pytest.fixture
def fstore():
    """Pool CVEs with EPSS, PoC, advisory and KEV rows both before and after D."""
    s = Store.open()
    s.replace_cves(
        [
            cve("CVE-NEW", D),
            cve("CVE-A", D - timedelta(20), ["Acme"]),
            cve("CVE-ORA", D - timedelta(5), ["Oracle Corporation"]),
            cve("CVE-NOVENDOR", D - timedelta(5), []),
        ]
    )
    _epss(s, "CVE-A", D - timedelta(9), 0.2, 0.5, "v2025.03.14")
    _epss(s, "CVE-A", D - timedelta(2), 0.4, 0.9, "v2025.03.14")
    _epss(s, "CVE-A", D + timedelta(3), 0.9, 0.99, "v2025.03.14")  # future
    s.replace_pocs(
        [
            _poc("CVE-A", D - timedelta(4)),
            _poc("CVE-A", D),
            _poc("CVE-A", D - timedelta(3), fork=True),
            _poc("CVE-A", D + timedelta(1)),
        ]
    )
    s.replace_advisories(
        [
            _adv("A1", D - timedelta(3), "CERT-FR", ["CVE-A"]),
            _adv("A2", D - timedelta(2), "ANCS", ["CVE-A"]),
            _adv("A3", D + timedelta(4), "CERT-FR", ["CVE-A"]),  # revised after D
        ]
    )
    s.replace_nvd_cvss(
        [
            NvdCvssRecord(
                cve_id="CVE-A", first_seen=D + timedelta(9), cvss_score=7.5, cvss_version="3.1"
            )
        ]
    )
    ora = lambda i, day: KevRecord(  # noqa: E731
        cve_id=f"CVE-O{i}", first_seen=day, vendor="Oracle", product="DB", ransomware="Unknown"
    )
    s.replace_kev(
        [
            ora(1, D - timedelta(30)),
            ora(2, D - timedelta(1)),
            ora(3, D),
            ora(4, D + timedelta(5)),
            kev("CVE-A", D + timedelta(20)),
        ]
    )
    yield s
    s.close()


def row(s: Store, cve_id: str, day: date = D) -> dict:
    return next(r for r in s.model_pool([day], 30, 90).to_pylist() if r["cve_id"] == cve_id)


def test_cve_published_on_d_has_null_epss(fstore):
    r = row(fstore, "CVE-NEW")
    assert r["epss"] is None and r["epss_percentile"] is None and r["epss_trend"] is None
    assert r["epss_model"] is None and r["epss_max"] is None
    assert r["age_days"] == 0 and r["poc_count"] == 0 and r["advisory_sources"] == []


def test_epss_asof_carries_over_a_missing_day(fstore):
    r = row(fstore, "CVE-A")
    assert r["epss_seen"] == D - timedelta(2) and r["epss_model"] == 1
    assert r["epss_trend"] == pytest.approx(0.9 - 0.5)
    assert r["epss_raw_trend"] == pytest.approx(0.4 - 0.2)
    assert r["epss_max"] == 0.9 and r["age_days"] == 20 and r["nvd_cvss"] == 7.5


def test_poc_counts_non_forks_up_to_d(fstore):
    r = row(fstore, "CVE-A")
    assert r["poc_count"] == 2 and r["poc_seen"] == D


def test_vendor_kev_count_normalises_names_and_is_strictly_before_d(fstore):
    assert row(fstore, "CVE-ORA")["vendor_kev_count"] == 2
    assert row(fstore, "CVE-ORA")["vendor_kev_seen"] == D - timedelta(1)
    assert row(fstore, "CVE-NOVENDOR")["vendor_kev_count"] == 0


def test_advisory_revised_after_d_is_not_counted(fstore):
    r = row(fstore, "CVE-A")
    assert r["advisory_count"] == 2 and r["advisory_sources"] == ["ANCS", "CERT-FR"]
    assert r["advisory_seen"] == D - timedelta(2)


EVAL_ONLY = ["label", "kev_date", "nvd_cvss"]  # nvd_cvss is today's NVD score, not point-in-time


def test_features_ignore_rows_after_d(fstore):
    full = fstore.model_pool([D], 30, 90).drop_columns(EVAL_ONLY)
    with fstore.truncated(D) as cut:
        assert full.equals(cut.model_pool([D], 30, 90).drop_columns(EVAL_ONLY))
    assert full.num_rows == 4


def test_epss_trend_is_null_when_all_rows_are_newer_than_a_week_before_d(fstore):
    fstore.replace_cves([cve("CVE-YOUNG", D - timedelta(3))])
    _epss(fstore, "CVE-YOUNG", D - timedelta(2), 0.1, 0.3, "v2025.03.14")
    _epss(fstore, "CVE-YOUNG", D - timedelta(1), 0.2, 0.4, "v2025.03.14")
    r = row(fstore, "CVE-YOUNG")
    assert r["epss_trend"] is None and r["epss_raw_trend"] is None and r["epss"] == 0.2


def test_vendor_that_normalises_to_nothing_has_no_kev_count(fstore):
    fstore.replace_cves([cve("CVE-SAG", D - timedelta(5), ["Software AG"])])
    fstore.replace_kev(
        [
            KevRecord(
                cve_id="CVE-SAG0",
                first_seen=D - timedelta(9),
                vendor="Software AG",
                product="X",
                ransomware="Unknown",
            )
        ]
    )
    assert row(fstore, "CVE-SAG")["vendor_kev_count"] == 0


def test_advisory_public_before_kev_but_revised_after_counts_as_redated():
    with Store.open() as s:
        s.replace_cves([cve("CVE-R", D - timedelta(40))])
        s.replace_kev([kev("CVE-R", D)])
        s.replace_advisories(
            [
                AdvisoryRecord(
                    advisory_id="R1",
                    first_seen=D + timedelta(5),
                    published=D - timedelta(10),
                    source="CERT-FR",
                    title="t",
                    url="https://x",
                    cve_ids=["CVE-R"],
                )
            ]
        )
        assert s.redated_shares()["advisory"] == 1.0
        assert s.redated_shares()["ssvc"] == 0.0
        assert s.edited_cve_count(30) == 0
