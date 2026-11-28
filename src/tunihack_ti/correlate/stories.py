"""F3 threat stories: every item that shares a CVE ID, as a source timeline, as of day D.

One story per CVE (story ID = CVE ID). Chaining CVEs through shared advisories was rejected:
CERT-FR bulletins list ~45 CVEs on average, so stories would merge into unstable blobs.
"""

from dataclasses import dataclass
from datetime import date

from tunihack_ti.api.schemas import StoryItem
from tunihack_ti.correlate.exceptions import StoryNotFoundError
from tunihack_ti.store import Store

CVE_URL = "https://www.cve.org/CVERecord?id={}"
KEV_URL = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search={}"


@dataclass(frozen=True, slots=True)
class Lead:
    """The earliest source and how many days it saw the CVE before the CVE record was public."""

    source: str
    days: int


@dataclass(frozen=True, slots=True)
class Story:
    id: str
    members: list[StoryItem]  # sorted by first_seen: the timeline
    lead: Lead | None


def build_story(store: Store, cve_id: str, as_of: date) -> Story:
    members = sorted(_members(store, cve_id, as_of), key=lambda m: (m.first_seen, m.kind, m.id))
    if not members:
        raise StoryNotFoundError(f"no item mentions {cve_id} on or before {as_of}")
    return Story(id=cve_id, members=members, lead=_lead(members))


def _members(store: Store, cve_id: str, as_of: date) -> list[StoryItem]:
    # advisory first_seen is its latest revision (the CVE may have been added then), so the
    # timeline never claims an advisory knew a CVE before it provably did
    items = [
        StoryItem(
            id=r["advisory_id"],
            kind="advisory",
            source=r["source"],
            first_seen=r["first_seen"],
            url=r["url"],
        )
        for r in store.as_of_for_cve("advisory", cve_id, as_of).to_pylist()
    ]
    items += [
        StoryItem(
            id=r["url"],
            kind="poc",
            source="PoC-in-GitHub",
            first_seen=r["first_seen"],
            url=r["url"],
        )
        for r in store.as_of_for_cve("poc", cve_id, as_of).to_pylist()
    ]
    items += [
        StoryItem(
            id=cve_id,
            kind="cve",
            source="CVE.org",
            first_seen=r["first_seen"],
            url=CVE_URL.format(cve_id),
        )
        for r in store.as_of_for_cve("cve", cve_id, as_of).to_pylist()
    ]
    items += [
        StoryItem(
            id=cve_id,
            kind="kev",
            source="CISA KEV",
            first_seen=r["first_seen"],
            url=KEV_URL.format(cve_id),
        )
        for r in store.as_of_for_cve("kev", cve_id, as_of).to_pylist()
    ]
    return items


def _lead(members: list[StoryItem]) -> Lead | None:
    record = next((m for m in members if m.kind == "cve"), None)
    first = members[0]
    if record is None or first.first_seen >= record.first_seen:
        return None
    return Lead(source=first.source, days=(record.first_seen - first.first_seen).days)
