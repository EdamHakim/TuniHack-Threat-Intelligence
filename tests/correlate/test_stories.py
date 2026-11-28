"""F3: one threat story per CVE, its members sorted into a timeline, and nothing after as_of."""

from datetime import date

import pytest

from tunihack_ti.correlate import Lead, StoryNotFoundError, build_story
from tunihack_ti.store import Store
from tunihack_ti.store.schema import AdvisoryRecord, CveRecord, KevRecord, PocRecord

D = date(2025, 3, 10)
CVE_ID = "CVE-2025-0001"


def cve(cve_id: str, published: date) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=published,
        date_updated=None,
        assigner="acme",
        vendors=["Acme"],
        products=["Gateway"],
        cwes=[],
        cvss_score=None,
        cvss_version=None,
        description=None,
    )


def advisory(advisory_id: str, seen: date, cve_ids: list[str]) -> AdvisoryRecord:
    return AdvisoryRecord(
        advisory_id=advisory_id,
        first_seen=seen,
        published=seen,
        source="CERT-FR",
        title="Vulnérabilité dans Acme Gateway",
        url=f"https://cert.cyber.gouv.fr/avis/{advisory_id}/",
        cve_ids=cve_ids,
    )


def poc(url: str, created: date) -> PocRecord:
    return PocRecord(cve_id=CVE_ID, first_seen=created, url=url, fork=False)


@pytest.fixture
def store() -> Store:
    s = Store.open()
    s.replace_cves([cve(CVE_ID, date(2025, 3, 5)), cve("CVE-2025-0002", date(2025, 3, 1))])
    s.replace_advisories(
        [
            advisory("CERTFR-2025-AVI-0001", date(2025, 3, 1), [CVE_ID, "CVE-2025-0002"]),
            advisory("CERTFR-2025-AVI-0002", date(2025, 3, 20), [CVE_ID]),  # after D
            advisory("CERTFR-2025-AVI-0003", date(2025, 3, 2), ["CVE-2025-0002"]),
        ]
    )
    s.replace_pocs(
        [
            poc("https://github.com/x/poc", date(2025, 3, 8)),
            poc("https://github.com/y/poc", date(2025, 3, 11)),  # after D
        ]
    )
    s.replace_kev(
        [
            KevRecord(
                cve_id=CVE_ID,
                first_seen=date(2025, 4, 1),
                vendor="Acme",
                product="Gateway",
                ransomware="Unknown",
            )
        ]
    )
    return s


def test_story_id_is_the_cve_id(store):
    assert build_story(store, CVE_ID, D).id == CVE_ID


def test_members_are_items_sharing_the_cve_sorted_by_first_seen(store):
    members = build_story(store, CVE_ID, D).members
    assert [(m.kind, m.id) for m in members] == [
        ("advisory", "CERTFR-2025-AVI-0001"),
        ("cve", CVE_ID),
        ("poc", "https://github.com/x/poc"),
    ]
    assert [m.first_seen for m in members] == sorted(m.first_seen for m in members)
    assert members[0].source == "CERT-FR"
    assert members[1].url == f"https://www.cve.org/CVERecord?id={CVE_ID}"


def test_nothing_first_seen_after_as_of_leaks_in(store):
    """Leakage: the later advisory, the later PoC and the KEV entry are all after D."""
    members = build_story(store, CVE_ID, D).members
    assert all(m.first_seen <= D for m in members)
    assert "kev" not in {m.kind for m in members}


def test_kev_joins_the_story_once_it_is_public(store):
    members = build_story(store, CVE_ID, date(2025, 4, 1)).members
    assert members[-1].kind == "kev"
    assert members[-1].source == "CISA KEV"


def test_lead_names_the_source_that_saw_it_before_the_cve_record(store):
    # "first seen in CERT-FR, 4 days before the CVE record"
    assert build_story(store, CVE_ID, D).lead == Lead(source="CERT-FR", days=4)


def test_no_lead_when_the_cve_record_came_first(store):
    store.replace_advisories([])
    assert build_story(store, CVE_ID, D).lead is None


def test_story_exists_before_the_cve_record_is_published(store):
    # an advisory can name a reserved CVE before CVE.org publishes it
    story = build_story(store, CVE_ID, date(2025, 3, 2))
    assert [m.kind for m in story.members] == ["advisory"]
    assert story.lead is None  # no CVE record yet to be ahead of


def test_unknown_cve_raises(store):
    with pytest.raises(StoryNotFoundError):
        build_story(store, "CVE-1999-9999", D)


def test_cve_not_yet_public_on_as_of_raises(store):
    with pytest.raises(StoryNotFoundError):
        build_story(store, CVE_ID, date(2025, 2, 1))
