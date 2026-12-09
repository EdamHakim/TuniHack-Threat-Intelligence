"""F10 citation check: only answers citing stories from the shown list get through."""

from datetime import date

import pytest

from tunihack_ti.api.schemas import (
    AskResponse,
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


# models and chat users also write CVE ids with dashes that only look like "-"
DASHES = ["­", "‐", "‑", "‒", "–", "—", "−", "－"]


@pytest.mark.parametrize("d", DASHES)
def test_odd_dashes_cannot_hide_a_cve_outside_the_list(d):
    assert not ground(f"CVE{d}2021{d}44228 is worse than [CVE-2025-3248].", ALLOWED).grounded


@pytest.mark.parametrize("d", DASHES)
def test_listed_cve_with_odd_dashes_can_be_cited(d):
    r = ground(f"Urgent — [CVE{d}2025{d}3248].", ALLOWED)
    assert r.grounded and r.story_ids == ["CVE-2025-3248"]
    assert r.answer == "Urgent — [CVE-2025-3248]."  # dashes in the prose stay


@pytest.mark.parametrize("d", DASHES)
def test_odd_dashes_in_the_question_are_enforced(d):
    q = f"Why is CVE{d}2025{d}3248 above CVE{d}2025{d}29927?"
    r = answer_question(FakeLlm("It ranks first [CVE-2025-3248]."), q, ranked())
    assert not r.grounded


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


# F18: evidence answers, cut at as_of, with a number check
def block(ev):
    from tunihack_ti.assistant.evidence import evidence_block

    return evidence_block(ev, date(2025, 8, 1))


def ask_evidence(reply: str, ev) -> tuple[FakeLlm, AskResponse]:
    llm = FakeLlm(reply)
    return llm, answer_question(llm, "How often are you right?", ranked(), block(ev))


def test_evidence_answer_with_quoted_numbers_passes(evidence):
    _, r = ask_evidence("Precision@20 is 3.9% over the test window [EVIDENCE].", evidence)
    assert r.grounded and r.story_ids == ["EVIDENCE"]


def test_french_decimal_comma_passes(evidence):
    _, r = ask_evidence("La précision@20 est de 3,9 % [EVIDENCE].", evidence)
    assert r.grounded


def test_made_up_number_falls_back(evidence):
    _, r = ask_evidence("Precision is about 10% [EVIDENCE].", evidence)
    assert not r.grounded and r.answer == ""


def test_visible_miss_can_be_cited(evidence):
    _, r = ask_evidence("We missed [CVE-2025-1111], added to KEV on 2025-07-20.", evidence)
    assert r.grounded and r.story_ids == ["CVE-2025-1111"]


def test_future_miss_cannot_be_cited(evidence):
    _, r = ask_evidence("We missed [CVE-2026-2222].", evidence)
    assert not r.grounded


def test_ranked_answer_skips_the_number_check(evidence):
    _, r = ask_evidence("Top item [CVE-2025-3248] with score 0.5, roughly 42 days.", evidence)
    assert r.grounded


def test_prompt_carries_the_evidence_block(evidence):
    llm, _ = ask_evidence("UNKNOWN", evidence)
    system, user = llm.prompts[0]
    assert "<evidence>" in user and "prototype.precision = 3.9%" in user
    assert "[EVIDENCE]" in system and "never compute" in system


def test_no_evidence_block_still_says_so():
    llm = FakeLlm("Langflow first [CVE-2025-3248].")
    assert answer_question(llm, "Which first?", ranked()).grounded
    assert "No evaluation evidence is available." in llm.prompts[0][1]


def test_dates_do_not_vouch_for_made_up_numbers(evidence):
    # real evidence lists many KEV dates; their day/month parts must not count as shown numbers
    evidence["sources"][0]["misses"].append({"cve_id": "CVE-2025-3333", "kev_added": "2025-07-10"})
    _, r = ask_evidence("Precision is about 10% [EVIDENCE].", evidence)
    assert not r.grounded


def test_bare_number_cannot_borrow_a_percentage(evidence):
    # burst.base_rate is "1.6%": a derived "1.6 times" ratio is not a quoted number
    _, r = ask_evidence("Precision@20 is 3.9%, about 1.6 times EPSS [EVIDENCE].", evidence)
    assert not r.grounded


def test_made_up_date_falls_back(evidence):
    _, r = ask_evidence("We missed [CVE-2025-1111], added to KEV on 2025-07-21.", evidence)
    assert not r.grounded
