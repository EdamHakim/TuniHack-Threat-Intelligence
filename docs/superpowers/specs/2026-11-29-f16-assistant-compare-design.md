# F16: Assistant compares two threats (design)

Issue #63. Approved 29 Nov 2026, after the 06:00 feature freeze, as an agreed exception: it is small and touches only the assistant.

## Intent

A reader asks "Why is Langflow above Next.js?" / « Pourquoi Langflow avant Next.js ? » and gets an answer built from the two stories' scores and model reason codes (F4 SHAP), citing both story IDs.

## Goals / non-goals

- Goal: comparison answers use only the ranked-list JSON the assistant already receives, and cite both stories.
- Non-goal: any API, schema or UI change; any new LLM call; re-ranking.
- Anti-goal: the LLM explains the gap with outside knowledge, or cites only one side.

## Approaches

1. **Prompt rule plus a citation check (chosen).** Add a comparison rule to `SYSTEM` in `assistant/grounding.py`, and in `answer_question` require every listed story ID named in the question to be cited. Smallest change; reuses the existing grounding.
2. A separate `/compare` endpoint taking two IDs. Cleaner input, but it changes the API contract and the UI, which is too much after the freeze.
3. Prompt rule only. Cheapest, but nothing enforces "cites both".

## Design

- `SYSTEM` gains a rule: when asked why one item ranks above another, compare their scores and top reason codes, give the source and date of each number, and cite both IDs.
- `answer_question`: the IDs from the ranked list that appear in the question (`CVE_ID` regex, intersected with the allowed set) must all be in the answer's citations, or the result is the fallback (`grounded=False`).
- Tests in `tests/assistant/`, using a fake `LlmClient`: an English and a French question naming two CVEs. An answer citing both is grounded; citing only one falls back.
- `docs/FEATURES.md`: F16 set to ✅.

## Builder's calls

- The "must cite both" check only fires when the question contains story IDs. Questions that name products ("Langflow") rely on the prompt rule. Matching product names in the question would be fuzzy and isn't worth doing after the freeze.
