"""Series builder and leakage tests for F7."""

from datetime import date, timedelta

from tunihack_ti.rank.families import FamilyMatcher
from tunihack_ti.rank.schema import Family, Rule
from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord
from tunihack_ti.trends import alarms_as_of, build_series

D = date(2025, 4, 15)
CFG = Trends(
    history_days=14,
    alpha=0.2,
    drift=0.5,
    threshold=4.0,
    min_count=3,
    ewma_floor=0.5,
    momentum_bonus=1.15,
)


def matcher() -> FamilyMatcher:
    families = {
        "Langflow": Family(family="Langflow", core=[Rule(product="langflow")]),
        "Ollama": Family(family="Ollama", core=[Rule(product="ollama")]),
    }
    return FamilyMatcher(families, fuzzy_max_edits=0, fuzzy_min_len=6)


def cve(
    cve_id: str,
    published: date,
    *,
    product: str = "langflow",
    cwes: list[str] | None = None,
) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Langflow"],
        products=[product],
        cwes=cwes or [],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def test_build_series_counts_family_and_cwe():
    s = Store.open()
    s.replace_cves(
        [
            cve("CVE-1", D, cwes=["CWE-78"]),
            cve("CVE-2", D, cwes=["CWE-78"]),
            cve("CVE-3", D - timedelta(days=1), product="ollama", cwes=["CWE-22"]),
        ]
    )
    series = build_series(s, matcher(), D - timedelta(days=1), D, ["Langflow", "Ollama"])
    by_key = {x.key: x for x in series}
    assert by_key["Langflow"].counts[D] == 2
    assert by_key["Ollama"].counts[D - timedelta(days=1)] == 1
    assert by_key["CWE-78"].counts[D] == 2
    assert by_key["CWE-22"].counts[D - timedelta(days=1)] == 1


def test_alarms_leakage_future_cve_ignored():
    s = Store.open()
    # quiet history, then a burst on D, plus a fake future spike after as_of
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 - i)) for i in range(5)]
    rows.extend(cve(f"CVE-B{i}", D, cwes=["CWE-78"]) for i in range(6))
    rows.append(cve("CVE-FUTURE", D + timedelta(days=1), cwes=["CWE-78"]))
    s.replace_cves(rows)

    as_of = D
    with_future = alarms_as_of(s, matcher(), as_of, CFG, ["Langflow"])
    s.replace_cves([r for r in rows if r.cve_id != "CVE-FUTURE"])
    without = alarms_as_of(s, matcher(), as_of, CFG, ["Langflow"])
    assert [a.model_dump() for a in with_future] == [a.model_dump() for a in without]


def test_empty_window_no_crash():
    s = Store.open()
    assert build_series(s, matcher(), D, D - timedelta(days=1), ["Langflow"]) == []
    assert alarms_as_of(s, matcher(), D, CFG, ["Langflow"]) == []
