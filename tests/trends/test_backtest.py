"""F7 backtest: alarms vs later KEV (label only)."""

from datetime import date, timedelta

import pytest

from tunihack_ti.rank.families import FamilyMatcher
from tunihack_ti.rank.schema import Family, Rule
from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, KevRecord
from tunihack_ti.trends.backtest import backtest_alarms

D = date(2025, 4, 1)
CFG = Trends(
    history_days=30,
    alpha=0.2,
    drift=0.5,
    threshold=4.0,
    min_count=3,
    ewma_floor=0.5,
    momentum_bonus=1.15,
)


def matcher() -> FamilyMatcher:
    return FamilyMatcher(
        {"Langflow": Family(family="Langflow", core=[Rule(product="langflow")])},
        fuzzy_max_edits=0,
        fuzzy_min_len=6,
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


def test_hit_when_kev_follows_burst():
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    for i in range(6):
        rows.append(cve(f"CVE-B{i}", D))
    store.replace_cves(rows)
    store.replace_kev(
        [
            KevRecord(
                cve_id="CVE-B0",
                first_seen=D + timedelta(days=10),
                vendor="Langflow",
                product="langflow",
                ransomware="Unknown",
            )
        ]
    )
    result = backtest_alarms(store, matcher(), D, D, CFG, ["Langflow"], label_days=90)
    assert result.alarms >= 1
    assert result.hits >= 1
    assert result.median_lead_days is not None
    assert result.median_lead_days >= 10


def test_false_alarm_without_later_kev():
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    rows.extend(cve(f"CVE-B{i}", D) for i in range(6))
    store.replace_cves(rows)
    result = backtest_alarms(store, matcher(), D, D, CFG, ["Langflow"], label_days=90)
    assert result.alarms >= 1
    assert result.hits == 0
    assert result.false_alarms == result.alarms


def test_kev_public_before_the_alarm_is_not_a_hit():
    """A KEV entry between the burst start and the day the alarm fires was already known:
    counting it would credit the alarm with anticipating the past."""
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    rows.extend(cve(f"CVE-B{i}", D - timedelta(days=1)) for i in range(3))
    rows.extend(cve(f"CVE-C{i}", D) for i in range(6))
    store.replace_cves(rows)
    store.replace_kev(
        [
            KevRecord(
                cve_id="CVE-B0",
                first_seen=D,  # public on the alarm day, after the burst started
                vendor="Langflow",
                product="langflow",
                ransomware="Unknown",
            )
        ]
    )
    result = backtest_alarms(store, matcher(), D, D, CFG, ["Langflow"], label_days=90)
    assert result.alarms >= 1
    assert result.hits == 0


def kev(cve_id: str, added: date) -> KevRecord:
    return KevRecord(
        cve_id=cve_id, first_seen=added, vendor="Langflow", product="langflow", ransomware=""
    )


def test_kev_cve_born_before_the_burst_is_not_a_hit():
    """Only CVEs born during the burst count: an old CVE of the same family entering KEV
    says nothing about the burst."""
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    rows.extend(cve(f"CVE-B{i}", D) for i in range(6))
    store.replace_cves(rows)
    store.replace_kev([kev("CVE-Q0", D + timedelta(days=10))])
    result = backtest_alarms(store, matcher(), D, D, CFG, ["Langflow"], label_days=90)
    assert result.alarms >= 1
    assert result.hits == 0


def test_base_rate_and_lift_against_random_days():
    """One burst on D, its CVE enters KEV later; over a 10-day window the same test on a
    random day hits only on D, so the base rate is 1/10 and the lift is 10."""
    store = Store.open()
    rows = [cve(f"CVE-Q{i}", D - timedelta(days=20 + i)) for i in range(3)]
    rows.extend(cve(f"CVE-B{i}", D) for i in range(6))
    store.replace_cves(rows)
    store.replace_kev([kev("CVE-B0", D + timedelta(days=10))])
    end = D + timedelta(days=9)
    result = backtest_alarms(store, matcher(), D, end, CFG, ["Langflow"], label_days=90)
    assert (result.alarms, result.hits) == (2, 2)  # family + CWE-78 series
    assert result.base_rate == pytest.approx(0.1)
    assert result.lift == pytest.approx(10.0)
