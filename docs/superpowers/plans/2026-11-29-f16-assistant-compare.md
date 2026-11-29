# F16 Assistant Compares Two Threats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The assistant answers "why is A above B" from the two stories' scores and reason codes, and must cite every listed story ID the question names.

**Architecture:** A prompt rule in `SYSTEM` plus one extra check in `answer_question`, both in `src/tunihack_ti/assistant/grounding.py`. No API, schema or UI change.

**Tech Stack:** Python 3.12, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-11-29-f16-assistant-compare-design.md`

## Global Constraints

- After the feature freeze: touch only `grounding.py`, its test file and `docs/FEATURES.md`.
- The LLM never ranks; it uses only the ranked-list JSON and cites story IDs in `[CVE-…]` brackets.
- Checks: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`.
- Conventional Commits, no AI trailers.

## Review Focus

- A question naming one ID only must still work: just that ID must be cited (no false fallbacks).
- A question naming an ID that is not in the list must not force a fallback by itself. Only IDs in the allowed set are required; the existing check already blocks citing outside IDs.
- A question naming the same ID twice counts it once.
- A question with no IDs ("why is Langflow above Next.js?") behaves exactly as today.
- Lowercase `cve-2025-3248` in the question: `CVE_ID` is case-sensitive, so it is not required. Acceptable; noted, not tested.

---

### Task 1: Comparison rule and "cite what the question names" check

**Files:**
- Modify: `src/tunihack_ti/assistant/grounding.py` (`SYSTEM`, `answer_question`)
- Test: `tests/assistant/test_grounding.py`
- Modify: `docs/FEATURES.md` (F16 row: ⬜ → ✅)

**Interfaces:**
- Consumes: `ground(answer, allowed) -> AskResponse`, `CVE_ID`, `ranked_ids`, the `FakeLlm` and `ranked()` test helpers (ranked list = `CVE-2025-3248`, `CVE-2025-29927`).
- Produces: unchanged signature `answer_question(llm, question, ranked) -> AskResponse`.

- [ ] **Step 1: Write the failing tests** in `tests/assistant/test_grounding.py`

Add `import pytest` (the file does not import it yet).

```python
Q_EN = "Why is CVE-2025-3248 above CVE-2025-29927?"
Q_FR = "Pourquoi CVE-2025-3248 avant CVE-2025-29927 ?"

@pytest.mark.parametrize("q", [Q_EN, Q_FR])
def test_comparison_citing_both_passes(q):
    r = answer_question(FakeLlm("Higher likelihood [CVE-2025-3248] than [CVE-2025-29927]."), q, ranked())
    assert r.grounded and r.story_ids == ["CVE-2025-3248", "CVE-2025-29927"]

@pytest.mark.parametrize("q", [Q_EN, Q_FR])
def test_comparison_citing_one_falls_back(q):
    r = answer_question(FakeLlm("It ranks first [CVE-2025-3248]."), q, ranked())
    assert not r.grounded and r.answer == ""

def test_question_naming_an_unlisted_id_does_not_force_fallback():
    r = answer_question(FakeLlm("Top item [CVE-2025-3248]."), "Is CVE-2020-0001 above CVE-2025-3248?", ranked())
    assert r.grounded

def test_prompt_has_comparison_rule():
    assert "ranks above another" in SYSTEM and "cite both" in SYSTEM
```

The existing `test_model_sees_only_the_ranked_list_and_the_question` already covers the no-ID question.

- [ ] **Step 2: Run to verify they fail**

Run: `uv run pytest tests/assistant/test_grounding.py -v`
Expected: `test_comparison_citing_one_falls_back[*]` and `test_prompt_has_comparison_rule` FAIL; the others pass.

- [ ] **Step 3: Implement in `grounding.py`**

- Add a rule line to `SYSTEM`, before the UNKNOWN line, containing the exact phrases "ranks above another" and "cite both": compare the two items' scores and top reason codes, give each number's source and date, and cite both IDs.
- In `answer_question`: `allowed = set(ranked_ids(ranked))`, `named = set(CVE_ID.findall(question)) & allowed`, `r = ground(...)`; if `r.grounded` and `not named <= set(r.story_ids)`, return `AskResponse(answer="", story_ids=[], grounded=False)`. Comment the why in one line.

- [ ] **Step 4: Run all checks**

Run: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`
Expected: all pass.

- [ ] **Step 5: Mark F16 ✅ in `docs/FEATURES.md` and commit**

```bash
git add src/tunihack_ti/assistant/grounding.py tests/assistant/test_grounding.py docs/FEATURES.md docs/superpowers
git commit -m "feat(assistant): compare two threats citing both stories (#63)"
```
