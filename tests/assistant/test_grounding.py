"""F10 citation check: only answers citing stories from the shown list get through."""

from datetime import date

import pytest

from tunihack_ti.api.schemas import (
    GlobalRankResponse,
    RankedCve,
    RankResponse,
    ScoreBreakdown,
    StorySummary,
)
from tunihack_ti.assistant import LlmClient, answer_question
from tunihack_ti.assistant.grounding import SYSTEM, cited_ids, ground, ranked_ids

ALLOWED = {"CVE-2025-3248", "CVE-2025-29927"}


class FakeLlm(LlmClient):
    def __init__(self, reply: str | None) -> None:
        self.reply = reply
        self.prompts: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str | None:
        self.prompts.append((system, user))
        return self.reply


def ranked() -> GlobalRankResponse:
    score = ScoreBreakdown(likelihood=0.5, relevance=1, momentum=1, score=0.5)
    cves = [RankedCve(cve_id=i, score=score, reasons=[], contested=False) for i in ALLOWED]
    return GlobalRankResponse(as_of=date(2025, 4, 15), k=20, cves=cves)


def test_cited_answer_passes_with_ids_in_order():
    r = ground("Langflow first [CVE-2025-3248], then [CVE-2025-29927] [CVE-2025-3248].", ALLOWED)
    assert r.grounded and r.story_ids == ["CVE-2025-3248", "CVE-2025-29927"]


def test_uncited_answer_is_blocked():
    r = ground("Patch Langflow first.", ALLOWED)
    assert not r.grounded and r.answer == "" and r.story_ids == []


def test_citation_outside_the_list_is_blocked():
    assert not ground("See [CVE-2021-44228] and [CVE-2025-3248].", ALLOWED).grounded


def test_unknown_and_refusal_are_blocked():
    assert not ground("UNKNOWN", ALLOWED).grounded
    assert not ground(None, ALLOWED).grounded


def test_cited_ids_dedupes_and_splits_lists():
    assert cited_ids("[CVE-2025-3248](x), [CVE-2025-29927; CVE-2025-3248]") == [
        "CVE-2025-3248",
        "CVE-2025-29927",
    ]


def test_comma_separated_citations_pass():
    assert ground("Both matter [CVE-2025-3248, CVE-2025-29927].", ALLOWED).grounded


def test_unbracketed_cve_outside_the_list_is_blocked():
    assert not ground("CVE-2021-44228 is worse than [CVE-2025-3248].", ALLOWED).grounded
    assert ground("CVE-2025-29927 follows [CVE-2025-3248].", ALLOWED).grounded


def test_profile_ids_include_global_watch():
    score = ScoreBreakdown(likelihood=0.5, relevance=1, momentum=1, score=0.5)
    s = StorySummary(
        id="A",
        title="a",
        score=score,
        reasons=[],
        matched_families=[],
        contested=False,
        emerging=False,
    )
    r = RankResponse(
        profile="p",
        as_of=date(2025, 4, 15),
        k=20,
        stories=[s],
        global_watch=[s.model_copy(update={"id": "B"})],
    )
    assert ranked_ids(r) == ["A", "B"]


def test_model_sees_only_the_ranked_list_and_the_question():
    llm = FakeLlm("Top item [CVE-2025-3248].")
    r = answer_question(llm, "Pourquoi Langflow est en premier ?", ranked())
    assert r.grounded
    system, user = llm.prompts[0]
    assert system == SYSTEM
    assert ranked().model_dump_json() in user and "Pourquoi Langflow" in user


def test_prompt_forbids_scenarios_and_ranking():
    assert "never rank" in SYSTEM and "Never describe what would happen" in SYSTEM


Q_EN = "Why is CVE-2025-3248 above CVE-2025-29927?"
Q_FR = "Pourquoi CVE-2025-3248 avant CVE-2025-29927 ?"


@pytest.mark.parametrize("q", [Q_EN, Q_FR])
def test_comparison_citing_both_passes(q):
    llm = FakeLlm("Higher likelihood [CVE-2025-3248] than [CVE-2025-29927].")
    r = answer_question(llm, q, ranked())
    assert r.grounded and r.story_ids == ["CVE-2025-3248", "CVE-2025-29927"]


@pytest.mark.parametrize("q", [Q_EN, Q_FR])
def test_comparison_citing_one_falls_back(q):
    r = answer_question(FakeLlm("It ranks first [CVE-2025-3248]."), q, ranked())
    assert not r.grounded and r.answer == ""


def test_question_naming_an_unlisted_id_does_not_force_fallback():
    q = "Is CVE-2020-0001 above CVE-2025-3248?"
    r = answer_question(FakeLlm("Top item [CVE-2025-3248]."), q, ranked())
    assert r.grounded


def test_prompt_has_comparison_rule():
    assert "ranks above another" in SYSTEM and "cite both" in SYSTEM


def test_lowercase_ids_in_the_question_are_enforced():
    q = "why is cve-2025-3248 above cve-2025-29927?"
    r = answer_question(FakeLlm("It ranks first [CVE-2025-3248]."), q, ranked())
    assert not r.grounded


def test_lowercase_unlisted_cve_in_the_answer_is_blocked():
    assert not ground("Like cve-2020-0001 [CVE-2025-3248].", ALLOWED).grounded
