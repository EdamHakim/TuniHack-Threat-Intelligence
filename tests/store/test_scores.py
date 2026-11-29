"""Daily score file (F4 → F5): per-day replace, empty when missing."""

from datetime import date

import pyarrow as pa

from tunihack_ti.store import SCORES_SCHEMA, Store, read_scores, scored_days, write_scores
from tunihack_ti.store.schema import CveRecord, KevRecord

D1, D2 = date(2025, 7, 1), date(2025, 7, 2)


def day_table(*days: date, likelihood: float = 0.1) -> pa.Table:
    rows = [
        {
            "day": d,
            "cve_id": f"CVE-{i}",
            "likelihood": likelihood,
            "rank": i + 1,
            "reasons": "[]",
            "contested": False,
            "model": "final",
            "cvss": None,
            "epss": 0.5,
        }
        for d in days
        for i in range(2)
    ]
    return pa.Table.from_pylist(rows, schema=SCORES_SCHEMA)


def test_write_scores_replaces_only_its_days(tmp_path):
    p = tmp_path / "scores.parquet"
    write_scores(day_table(D1, D2), p)
    write_scores(day_table(D2, likelihood=0.9), p)
    t = read_scores(p).to_pylist()
    assert {r["day"] for r in t} == {D1, D2} and len(t) == 4
    assert all(r["likelihood"] == 0.9 for r in t if r["day"] == D2)
    assert all(r["likelihood"] == 0.1 for r in t if r["day"] == D1)
    assert scored_days(p) == {D1, D2}
    assert {r["day"] for r in read_scores(p, [D1]).to_pylist()} == {D1}


def test_read_scores_missing_file_is_empty(tmp_path):
    t = read_scores(tmp_path / "none.parquet")
    assert t.num_rows == 0 and t.schema == SCORES_SCHEMA
    assert scored_days(tmp_path / "none.parquet") == set()


def _cve(cve_id: str, day: date, vendor: str) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=day,
        date_updated=None,
        assigner="x",
        vendors=[vendor],
        products=[],
        cwes=[],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def test_last_cve_day_and_kev_vendor_match_rate():
    with Store.open() as s:
        s.replace_cves([_cve("CVE-1", D1, "Oracle Corporation"), _cve("CVE-2", D2, "Acme")])
        s.replace_kev(
            [
                KevRecord(cve_id=c, first_seen=D1, vendor=v, product="p", ransomware="Unknown")
                for c, v in [("CVE-8", "Oracle"), ("CVE-9", "Nobody Inc")]
            ]
        )
        assert s.last_cve_day() == D2
        assert s.kev_vendor_match_rate() == 0.5
