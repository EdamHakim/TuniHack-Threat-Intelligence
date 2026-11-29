# F18 Assistant Answers From the Evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `/ask` also answers accuracy and misses questions from the frozen evidence. It cites `[EVIDENCE]` or a miss's CVE id and quotes only numbers it was shown.

**Architecture:** `assistant/evidence.py` builds a display-ready `<evidence>` block from the evidence file. `answer_question` adds that block to the prompt, widens the allowed ids and runs a number check on evidence answers. `/ask` and `/evaluation` share one evidence-file loader. `Assistant.tsx` renders the new citations.

**Tech Stack:** Python 3.12, FastAPI, pytest; React + TS.

**Spec:** `docs/superpowers/specs/2026-11-29-f18-assistant-evidence-design.md`

## Global Constraints

- The LLM never ranks and never computes numbers. Any number in an evidence answer must appear in the context it was shown.
- Misses with `kev_date > as_of` never reach the prompt.
- No hard-coded UI strings: new text goes in `en.json` and `fr.json`.
- Checks: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`, and `npm run build` in `web/`.
- Conventional Commits, no AI trailers.

## Review Focus

- French decimals "3,9 %" must pass when the block says "3.9%" (Task 2 test).
- An answer citing `[EVIDENCE]` with a made-up number ("about 10%") must fall back (Task 2 test).
- A miss with `kev_date` after `as_of`, cited by the model, must fall back, because it is not allowed (Task 2 test).
- With no evidence file, `/ask` still works for ranked-list questions (Task 3 test).
- Ranked-only answers quoting a score that isn't in the evidence must keep working, because the number check doesn't apply to them (Task 2 test).

---

### Task 1: Evidence block

**Files:**
- Create: `src/tunihack_ti/assistant/evidence.py`
- Test: `tests/assistant/test_evidence.py`

**Interfaces — Produces:**
```python
EVIDENCE_ID = "EVIDENCE"
@dataclass(frozen=True) class EvidenceBlock: text: str; miss_ids: frozenset[str]
def evidence_block(evidence: dict[str, Any] | None, as_of: date) -> EvidenceBlock
```
- `None` → text `"No evaluation evidence is available."`, no misses.
- Otherwise, take `view = evaluation_view(evidence)` and `w = evidence["window"]`. Line 1 reads `Window: {name} ({start} to {end}) · source: make evidence · {name} window`. Then comes one `{metric} = {value}` line per metric in `view.metrics` (in order), and then `Misses (added to KEV on or before {as_of}, never in the top 20):` with one `{cve_id} · KEV {kev_date}` line per miss with `kev_date <= as_of`. If none qualify, the misses line says `none`.
- Display values: keys ending in `precision`, `recall` or `auc_pr`, plus `burst.base_rate` → `f"{v*100:.1f}%"`. `burst.lift` → `f"{v:.2f}"`. `success` → `yes`/`no`. Everything else → `str(int(v))`.

- [ ] **Step 1: Write failing tests** (the fixture is a minimal evidence dict with window, k, days, success, oracle_precision, oracle_recall, burst_backtest `{lift: 2.2659, base_rate: 0.0156}`, and sources: a `prototype` with precision 0.0393…, recall 0.18, auc_pr 0.0145, median_lead_days 8, flagged 60, positive_cves 134, and misses `[{cve_id: "CVE-2025-1111", kev_added: "2025-07-20"}, {cve_id: "CVE-2026-2222", kev_added: "2026-02-01"}]`):
  - `test_metrics_are_display_ready`: the text contains `prototype.precision = 3.9%`, `burst.lift = 2.27`, `prototype.median_lead_days = 8`, `success = yes` and `test (2025-07-01 to 2026-06-30)`.
  - `test_misses_after_as_of_are_left_out`: `evidence_block(ev, date(2025, 8, 1))` has `miss_ids == {"CVE-2025-1111"}`, and `CVE-2026-2222` is not in the text.
  - `test_no_evidence`: `evidence_block(None, D).text == "No evaluation evidence is available."` and the misses are empty.
- [ ] **Step 2:** `uv run pytest tests/assistant/test_evidence.py -q` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(assistant): build a display-ready evidence block (#65)`.

### Task 2: Prompt, allowed ids and number check

**Files:**
- Modify: `src/tunihack_ti/assistant/grounding.py`
- Test: `tests/assistant/test_grounding.py`

**Interfaces:**
- Consumes: `EvidenceBlock` and `EVIDENCE_ID` (Task 1).
- Produces: `answer_question(llm, question, ranked, evidence: EvidenceBlock | None = None) -> AskResponse` (with `None`, the behaviour is the same as today plus an empty-evidence block; the existing tests stay green). `NUMBER = re.compile(r"\d+(?:[.,]\d+)?")`, and `numbers(text: str) -> set[str]` gives the tokens with `,` turned into `.` after removing `CVE_ID` matches.
- The prompt: the user message adds `<evidence>\n{block.text}\n</evidence>` after the ranked list. `SYSTEM` gets these rules: "For questions about how accurate the ranking is, what it missed or how it compares with CVSS and EPSS, use only the <evidence> block: cite [EVIDENCE] for a metric and the CVE id for a miss" and "Quote numbers exactly as they are written; never compute, round or convert a number".
- Grounding: `allowed = ranked ids | block.miss_ids | {EVIDENCE_ID}`. After `ground(...)`, if the answer is grounded and its `story_ids` include `EVIDENCE_ID` or any miss id, then `numbers(answer) <= numbers(block.text) | numbers(ranked JSON)`, or the result is the fallback. The comparison check from F16 stays.

- [ ] **Step 1: Write failing tests** (the block is built with `evidence_block(fixture, date(2025, 8, 1))`. To avoid copying, move the fixture dict into `tests/assistant/conftest.py` as an `evidence` fixture, used by both test files):
  - `test_evidence_answer_with_quoted_numbers_passes`: "Precision@20 is 3.9% over the test window [EVIDENCE]." → grounded, `story_ids == ["EVIDENCE"]`.
  - `test_french_decimal_comma_passes`: "La précision@20 est de 3,9 % [EVIDENCE]." → grounded.
  - `test_made_up_number_falls_back`: "Precision is about 10% [EVIDENCE]." → not grounded.
  - `test_visible_miss_can_be_cited`: "We missed [CVE-2025-1111], added to KEV on 2025-07-20." → grounded.
  - `test_future_miss_cannot_be_cited`: "We missed [CVE-2026-2222]." → not grounded.
  - `test_ranked_answer_skips_the_number_check`: "Top item [CVE-2025-3248] with score 0.5." → grounded (0.5 is in the ranked JSON, but the check doesn't run here anyway).
  - `test_prompt_carries_the_evidence_block`: the user prompt contains `<evidence>` and `prototype.precision = 3.9%`.
- [ ] **Step 2:** `uv run pytest tests/assistant -q` → the new tests FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(assistant): answer from the evidence with a number check (#65)`.

### Task 3: API wiring

**Files:**
- Modify: `src/tunihack_ti/api/main.py`
- Test: `tests/api/test_ask_api.py`

**Interfaces:** add `def evidence_file(settings: Settings) -> dict[str, Any] | None` (it holds the test-then-validate loop now inside `evaluation()`). `evaluation()` uses it: `None` → empty response, otherwise `evaluation_view(...)`. `ask()` passes `evidence_block(evidence_file(settings), req.as_of)` to `answer_question`.

- [ ] **Step 1: Write failing tests**
  - `test_prompt_includes_evidence_cut_at_as_of`: override `get_settings` with `evaluate.out_dir = tmp_path` and write `evidence-test.json` (reuse the fixture via `tests/conftest.py` if it's shared; otherwise write a minimal dict inline). Assert the stub LLM's user prompt contains `<evidence>` and the early miss, but not the late one.
  - `test_no_evidence_file_still_answers`: with an empty `out_dir`, POST /ask → 200, and the prompt contains "No evaluation evidence is available."
- [ ] **Step 2:** `uv run pytest tests/api/test_ask_api.py -q` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Full checks → pass (`tests/api/test_evaluation_api.py` must stay green).
- [ ] **Step 5:** Commit `feat(api): give the assistant the evaluation evidence (#65)`.

### Task 4: UI citations and docs

**Files:** `web/src/Assistant.tsx`, `web/src/i18n/en.json`, `web/src/i18n/fr.json`, `docs/FEATURES.md` (F18 ✅), `README.md` (the assistant status line also says "and answers accuracy/misses questions from the evaluation evidence"), `docs/DISCLOSURE.md` (the OpenAI row's F10 clause also says "and the evaluation evidence").

**UI:** in the "Based on:" line, `EVIDENCE` renders as `<span className="pill">{t('ask.evidence')}</span>`. Any other id that isn't in the list currently on screen renders as `<span className="pill mono">{id}</span>`, not as a button. Ranked ids stay buttons. `Assistant` doesn't know the list, so add a prop `rankedIds: Set<string>` passed from `App.tsx` (built from the stories it already renders: global `cves` ids, or profile `stories` + `global_watch`). Keys: `ask.evidence`: "Evaluation evidence" / "Preuves d'évaluation". Also add a sentence to `ask.note` in both languages saying it can also answer how accurate the ranking has been: en "It can also answer how accurate the ranking has been, from the evaluation evidence." / fr "Il peut aussi dire à quel point le classement a été juste, à partir des preuves d'évaluation."

- [ ] **Step 1:** Implement; `cd web && npm run build` → success.
- [ ] **Step 2:** Preview: with the stubbed `/ask` (as in the F15 check), an answer citing `EVIDENCE` and a miss renders the label and a plain miss id. Take a screenshot.
- [ ] **Step 3:** Full checks → pass. Commit `feat(web): show evidence citations in the assistant (#65)`.
