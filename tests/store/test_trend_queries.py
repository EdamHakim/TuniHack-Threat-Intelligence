"""Leakage tests for F7: CVE births in [start, end] never include later days."""

from datetime import date, timedelta

from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord

D = date(2025, 3, 10)


def cve(
    cve_id: str,
    published: date,
    *,
    vendors: list[str] | None = None,
    products: list[str] | None = None,
    cwes: list[str] | None = None,
) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=vendors or ["Acme"],
        products=products or ["Widget"],
        cwes=cwes or [],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def birth_ids(store: Store, start: date, end: date) -> list[str]:
    return store.cve_births(start, end).column("cve_id").to_pylist()


def test_cve_births_window_bounds_inclusive():
    s = Store.open()
    s.replace_cves(
        [
            cve("CVE-BEFORE", D - timedelta(days=1)),
            cve("CVE-START", D),
            cve("CVE-MID", D + timedelta(days=2)),
            cve("CVE-END", D + timedelta(days=5)),
            cve("CVE-AFTER", D + timedelta(days=6)),
        ]
    )
    assert birth_ids(s, D, D + timedelta(days=5)) == [
        "CVE-START",
        "CVE-MID",
        "CVE-END",
    ]


def test_cve_births_empty_range():
    s = Store.open()
    s.replace_cves([cve("CVE-A", D)])
    assert birth_ids(s, D + timedelta(days=1), D) == []


def test_cve_births_leakage_cuts_off_after_end():
    s = Store.open()
    s.replace_cves([cve("CVE-ON", D), cve("CVE-LATER", D + timedelta(days=1))])
    rows = s.cve_births(D, D).to_pylist()
    assert [r["cve_id"] for r in rows] == ["CVE-ON"]
    assert all(r["first_seen"] <= D for r in rows)


def test_cve_births_returns_family_fields():
    s = Store.open()
    s.replace_cves(
        [
            cve(
                "CVE-X",
                D,
                vendors=["Langflow"],
                products=["Langflow"],
                cwes=["CWE-78"],
            )
        ]
    )
    row = s.cve_births(D, D).to_pylist()[0]
    assert row["vendors"] == ["Langflow"]
    assert row["products"] == ["Langflow"]
    assert row["cwes"] == ["CWE-78"]
