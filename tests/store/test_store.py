"""Leakage tests: no read on day D may see a row first seen after D (AGENTS.md)."""

import gzip
from datetime import date
from pathlib import Path

import pytest

from tunihack_ti.store import Store
from tunihack_ti.store.schema import (
    TABLES,
    AdvisoryRecord,
    CveRecord,
    EpssFile,
    KevRecord,
    NvdCvssRecord,
    PocRecord,
    SsvcRecord,
)

D = date(2025, 3, 10)
EPSS_ROWS = "CVE-A,0.5,0.9\nCVE-B,0.1,0.2\nCVE-Z,0.9,0.99\n"


def cve(cve_id: str, published: date) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Acme"],
        products=[],
        cwes=[],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def kev(cve_id: str, added: date) -> KevRecord:
    return KevRecord(
        cve_id=cve_id, first_seen=added, vendor="Acme", product="Widget", ransomware="Unknown"
    )


def poc(cve_id: str, created: date) -> PocRecord:
    return PocRecord(
        cve_id=cve_id, first_seen=created, url=f"https://github.com/x/{cve_id}", fork=False
    )


def advisory(ref: str, published: date, revised: date) -> AdvisoryRecord:
    return AdvisoryRecord(
        advisory_id=ref,
        first_seen=revised,
        published=published,
        source="CERT-FR",
        title="t",
        url=f"https://cert.example/{ref}",
        cve_ids=["CVE-A"],
    )


def epss_file(tmp_path: Path, day: date, rows: str) -> EpssFile:
    path = tmp_path / f"epss_{day}.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write(f"#model_version:v2025.03.14,score_date:{day}\ncve,epss,percentile\n{rows}")
    return EpssFile(path=str(path), score_date=day, model_version="v2025.03.14", skip_lines=1)


@pytest.fixture
def store(tmp_path):
    s = Store.open()
    s.replace_cves([cve("CVE-A", date(2025, 3, 1)), cve("CVE-B", date(2025, 3, 20))])
    s.replace_kev([kev("CVE-A", date(2025, 3, 5)), kev("CVE-B", date(2025, 4, 1))])
    s.replace_pocs([poc("CVE-A", date(2025, 3, 2)), poc("CVE-B", date(2025, 3, 22))])
    s.replace_ssvc(
        [
            SsvcRecord(
                cve_id="CVE-A",
                first_seen=date(2025, 3, 3),
                automatable="no",
                technical_impact="partial",
            ),
            SsvcRecord(
                cve_id="CVE-B",
                first_seen=date(2025, 3, 25),
                automatable="yes",
                technical_impact=None,
            ),
        ]
    )
    s.replace_nvd_cvss(
        [
            NvdCvssRecord(
                cve_id="CVE-A", first_seen=date(2025, 3, 1), cvss_score=7.5, cvss_version="3.1"
            ),
            NvdCvssRecord(
                cve_id="CVE-B", first_seen=date(2025, 3, 20), cvss_score=9.8, cvss_version="3.1"
            ),
        ]
    )
    # revised after D: invisible on D even though first published before it
    s.replace_advisories(
        [
            advisory("ADV-1", date(2025, 3, 4), date(2025, 3, 4)),
            advisory("ADV-2", date(2025, 3, 8), date(2025, 3, 12)),
        ]
    )
    for day in (date(2025, 3, 9), date(2025, 3, 11), date(2025, 3, 21)):
        s.put_epss(epss_file(tmp_path, day, EPSS_ROWS), window_days=30)
    yield s
    s.close()


@pytest.mark.parametrize("table", TABLES)
def test_as_of_never_sees_the_future(store, table):
    rows = store.as_of(table, D).to_pylist()
    assert rows, "the fixture should leave something visible on D"
    assert all(r["first_seen"] <= D for r in rows)


def test_as_of_contents_on_d(store):
    assert [r["cve_id"] for r in store.as_of("cve", D).to_pylist()] == ["CVE-A"]
    assert [r["cve_id"] for r in store.as_of("kev", D).to_pylist()] == ["CVE-A"]
    assert [r["cve_id"] for r in store.as_of("poc", D).to_pylist()] == ["CVE-A"]
    assert [r["cve_id"] for r in store.as_of("ssvc", D).to_pylist()] == ["CVE-A"]
    assert [r["cve_id"] for r in store.as_of("nvd_cvss", D).to_pylist()] == ["CVE-A"]
    assert [r["advisory_id"] for r in store.as_of("advisory", D).to_pylist()] == ["ADV-1"]
    epss = [(r["cve_id"], r["first_seen"]) for r in store.as_of("epss", D).to_pylist()]
    assert epss == [("CVE-A", date(2025, 3, 9))]


def test_epss_kept_only_inside_the_pool_window(store, tmp_path):
    rows = {
        (r["cve_id"], r["first_seen"]) for r in store.as_of("epss", date(2026, 1, 1)).to_pylist()
    }
    # CVE-B was published on 20 Mar: no score before that day
    assert ("CVE-B", date(2025, 3, 11)) not in rows
    assert ("CVE-B", date(2025, 3, 21)) in rows
    # CVE-Z is not in cvelist (outside the ingest range): dropped
    assert all(cve_id != "CVE-Z" for cve_id, _ in rows)
    # 61 days after publication: past the window
    assert store.put_epss(epss_file(tmp_path, date(2025, 5, 1), "CVE-A,0.5,0.9\n"), 30) == 0


def test_snapshot_round_trip(store, tmp_path):
    store.export_snapshot(tmp_path / "snap")
    with Store.from_snapshot(tmp_path / "snap") as copy:
        for table in TABLES:
            assert copy.as_of(table, D) == store.as_of(table, D)


def test_writable_snapshot_keeps_keys_for_update_mode(store, tmp_path):
    store.export_snapshot(tmp_path / "snap")
    with Store.from_snapshot(tmp_path / "snap", writable=True) as copy:
        # INSERT OR REPLACE needs the primary key: re-loading a known day adds nothing
        assert copy.put_epss(epss_file(tmp_path, date(2025, 3, 9), EPSS_ROWS), 30) == 0


def test_unknown_table_rejected(store):
    with pytest.raises(ValueError):
        store.as_of("cve; DROP TABLE cve", D)  # pyright: ignore[reportArgumentType]
