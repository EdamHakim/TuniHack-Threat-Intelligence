"""F15 brief writer: texts as of D only, every sentence cited, outside ids blocked."""

from datetime import date

import pytest

from tunihack_ti.assistant import LlmClient
from tunihack_ti.assistant.brief import BRIEF_SYSTEM, brief_texts, write_story_brief
from tunihack_ti.store import Store
from tunihack_ti.store.schema import AdvisoryRecord, CveRecord

D = date(2025, 3, 10)
CVE = "CVE-2025-0001"
ADV = "CERTFR-2025-AVI-0001"
LATE = "CERTFR-2025-AVI-0009"


class FakeLlm(LlmClient):
    def __init__(self, reply: str | None) -> None:
        self.reply = reply
        self.prompts: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str | None:
        self.prompts.append((system, user))
        return self.reply


RECORD = CveRecord(
    cve_id=CVE,
    first_seen=date(2025, 3, 5),
    date_updated=None,
    assigner="acme",
    vendors=["Acme"],
    products=["Gateway"],
    cwes=[],
    cvss_score=None,
    cvss_version=None,
    description="Acme Gateway lets a remote user run code.",
)


def advisory(advisory_id: str, seen: date) -> AdvisoryRecord:
    return AdvisoryRecord(
        advisory_id=advisory_id,
        first_seen=seen,
        published=seen,
        source="CERT-FR",
        title="Vulnérabilité dans Acme Gateway",
        url=f"https://cert.cyber.gouv.fr/avis/{advisory_id}/",
        cve_ids=[CVE],
    )


@pytest.fixture
def store() -> Store:
    s = Store.open()
    s.replace_cves([RECORD])
    s.replace_advisories([advisory(ADV, date(2025, 3, 1)), advisory(LATE, date(2025, 3, 11))])
    return s


def brief(store: Store, reply: str | None, lang: str = "en"):
    llm = FakeLlm(reply)
    return write_story_brief(llm, store, CVE, D, lang), llm


def test_texts_after_as_of_never_reach_the_prompt(store):
    assert [t.id for t in brief_texts(store, CVE, D)] == [CVE, ADV]
    _, llm = brief(store, "UNKNOWN")
    assert LATE not in llm.prompts[0][1] and ADV in llm.prompts[0][1]


def test_cited_sentences_get_source_and_date(store):
    r, _ = brief(store, f"Acme Gateway flaw [{CVE}]. CERT-FR warned about it [{ADV}].")
    assert r.grounded
    assert [(s.text, s.source_id, s.source, s.date) for s in r.sentences] == [
        ("Acme Gateway flaw.", CVE, "CVE.org", date(2025, 3, 5)),
        ("CERT-FR warned about it.", ADV, "CERT-FR", date(2025, 3, 1)),
    ]


@pytest.mark.parametrize(
    "reply",
    [
        f"Flaw [{CVE}]. You are vulnerable.",  # uncited sentence
        f"Flaw [{CVE}]. Like the older one [CVE-2024-9999].",  # id outside the story
        f"Flaw like cve-2024-9999 [{CVE}].",  # unbracketed outside id, any case
        f"Flaw [{CVE}, {ADV}].",  # two ids in one bracket
        f"Flaw [{LATE}].",  # a text after D
        f"A [{CVE}]. B [{CVE}]. C [{CVE}]. D [{CVE}].",  # more than three sentences
        "UNKNOWN",
        None,
    ],
)
def test_bad_replies_are_not_grounded(store, reply):
    r, _ = brief(store, reply)
    assert not r.grounded and r.sentences == []


def test_odd_dashes_cannot_hide_a_cve_outside_the_texts(store):
    r, _ = brief(store, f"Like CVE‑2021‑44228 [{CVE}].")
    assert not r.grounded


def test_cited_cve_with_odd_dashes_passes(store):
    r, _ = brief(store, "Acme Gateway flaw [CVE‑2025‑0001].")
    assert r.grounded and r.sentences[0].source_id == CVE


def test_no_texts_skips_the_llm():
    s = Store.open()
    s.replace_cves([RECORD.model_copy(update={"description": None})])
    r, llm = brief(s, f"Flaw [{CVE}].")
    assert not r.grounded and llm.prompts == []


def test_prompt_rules(store):
    assert "Never give remediation" in BRIEF_SYSTEM and "UNKNOWN" in BRIEF_SYSTEM
    _, llm = brief(store, "UNKNOWN", "fr")
    assert "French" in llm.prompts[0][1]


def test_products_come_from_the_dated_cve_record(store):
    _, llm = brief(store, "UNKNOWN")
    assert "Products: Acme Gateway" in llm.prompts[0][1]
