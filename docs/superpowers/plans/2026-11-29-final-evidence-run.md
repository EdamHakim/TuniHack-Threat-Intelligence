# Final Evidence Run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score the test window once with the F4 model and commit the evidence files that the report and video quote.

**Architecture:** Switch `rank.likelihood` to `model`. A new check refuses any test-window run that would be secretly EPSS or a second look. Then run `make evidence` once and commit `eval/`.

**Tech Stack:** Python 3.12, uv, pytest, pyarrow (scores file), existing `tunihack_ti.evaluate`.

**Spec:** `docs/superpowers/specs/2026-11-29-final-evidence-run-design.md`

## Global Constraints

- Frozen: profiles, split (test 2025-07-01 → 2026-06-30), K = 20, label, metrics. Do not touch.
- `data/model/` is git-ignored and never committed. CI without it must still pass (a missing scores file already falls back to EPSS).
- Check functions never raise: they return their result (user rule).
- Branch `feature/10-final-evidence-run`. Commits look like `<type>(<scope>): <summary> (#10)`, with no AI attribution. Never push.
- Checks before each commit: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`.

## Review Focus

1. Scores file exists but is empty or unreadable: the check must report missing days, not crash. Covered by a test in Task 1.
2. A validation-only run (`--window validate`) must never be blocked by the check. Covered by a test in Task 1.
3. Scores that cover the test window except its last day (an off-by-one at the window end): must refuse. Covered by a test in Task 1.
4. `replay-test.json` already exists from the earlier EPSS run: replay must overwrite it, not refuse. Only `evidence-test.json` blocks a rerun. Covered by a test in Task 1.
5. The acceptance cases with the model on: they passed on 29 Nov with the teammate's scores (4/4). Task 2 reruns them.

---

### Task 1: Test-run check

**Files:**
- Create: `src/tunihack_ti/evaluate/guard.py`
- Modify: `src/tunihack_ti/evaluate/__main__.py` (call it when `"test"` is among the windows)
- Modify: `src/tunihack_ti/evaluate/replay.py:71` (`main`, call it first)
- Test: `tests/evaluate/test_guard.py`

**Interfaces:**
- Consumes: `tunihack_ti.store.scored_days(path: Path) -> set[date]`, `tunihack_ti.evaluate.schema.Window`.
- Produces: `refusals(likelihood: str, scores_path: Path, window: Window, evidence_path: Path) -> list[str]`. It returns one plain-English message per failed condition, and `[]` means go. `EVIDENCE_FILE = "evidence-test.json"`.

- [ ] **Step 1: Write the failing tests** in `tests/evaluate/test_guard.py`. Build a tiny scores file with `write_scores` in `tmp_path` that covers a 3-day `Window("test", date(2025,7,1), date(2025,7,3))`.
  - `test_complete_model_run_is_allowed`: the result is `[]`.
  - `test_epss_likelihood_is_refused`: `likelihood="epss"` gives one message, which contains `"rank.likelihood"`.
  - `test_missing_last_day_is_refused`: scores cover only 07-01 and 07-02. One message, which contains `"2025-07-03"`.
  - `test_missing_scores_file_is_refused`: a path that doesn't exist gives one message, which contains `"3"` (the number of missing days).
  - `test_existing_evidence_is_refused`: create `tmp_path / "evidence-test.json"`. One message, which contains `"evidence-test.json"`.
  - `test_replay_file_does_not_block`: `replay-test.json` exists in the out dir and nothing else is wrong, so the result is `[]`.
  - `test_problems_add_up`: epss, plus a missing file, plus existing evidence gives 3 messages.
- [ ] **Step 2:** Run `uv run pytest tests/evaluate/test_guard.py -q`. Expected: it fails with an ImportError.
- [ ] **Step 3: Implement `refusals`** in `guard.py`. Compare the window's full day span against `scored_days`. List at most the first 5 missing days, plus the count.
- [ ] **Step 4: Wire it in.**
  - In `evaluate/__main__.py`, when `"test" in names`, call it with `s.rank.likelihood`, `s.model.dir / "scores.parquet"`, `known["test"]` and `s.evaluate.out_dir / EVIDENCE_FILE`. If it returns problems, print each to stderr and `raise SystemExit(1)` before opening the store.
  - Do the same at the top of `replay.main`.
  - A validate-only run never calls it. Add `test_validate_only_skips_the_check`: call `evaluate.__main__.main(["--window", "validate"])` with `refusals` monkeypatched to raise `AssertionError`, and `Evaluator.run` and `write` stubbed so the test stays fast. It must not raise.
- [ ] **Step 5:** Run `uv run pytest tests/evaluate -q`. Expected: all pass.
- [ ] **Step 6: Commit** `feat(evaluate): refuse a test-window run that is not the model or not the first (#10)`.

### Task 2: Rank with the model

**Files:**
- Modify: `config/settings.yaml:30` (`likelihood: epss` becomes `likelihood: model`)
- Modify: `README.md` (status line 5 and the "Works, off by default" paragraph: the model is now the default when `data/model/scores.parquet` is present, EPSS otherwise)
- Modify: `docs/FEATURES.md` (F5/F6/F8 status text that says "EPSS by default")
- Modify: `docs/EXPLAINED.md:190` (same sentence)

- [ ] **Step 1:** Make the YAML change.
- [ ] **Step 2:** Run the full checks with `data/model/` present. Expected: everything passes, including `tests/acceptance` (4/4).
- [ ] **Step 3:** Move `data/model` to `data/model.off` and run `uv run pytest -q`. Expected: everything passes (the EPSS fallback). Then move it back.
- [ ] **Step 4:** Update the docs wording. Use no numbers yet.
- [ ] **Step 5: Commit** `feat(rank): rank with the f4 model when its scores are present (#10)`.

### Task 3: The one test-window run

**Files:**
- Create (generated): `eval/evidence-test.json`, `eval/evidence-test.md`
- Replace (generated): `eval/evidence-validate.json`, `eval/evidence-validate.md`, `eval/replay-test.json`
- Modify: `docs/FEATURES.md` (E1 becomes ✅, with a status line naming the files)

- [ ] **Step 1:** Delete the three untracked `eval/` files left by the earlier EPSS run. They aren't committed, so the run writes them fresh.
- [ ] **Step 2:** Run `make evidence` in the background (replay ~20 min, then evaluate). Expected: `wrote eval/replay-test.json`, `wrote eval/evidence-validate.*`, `wrote eval/evidence-test.*`, and exit 0.
- [ ] **Step 3:** Run `uv run python -m tunihack_ti.evaluate --window test`. Expected: exit 1, with the `evidence-test.json` message. This proves the guard works for real.
- [ ] **Step 4:** Read `eval/evidence-test.md` and check that `replay-test.json` has `"likelihood": "model"`. Report precision@20, recall@20, lead time and AUC-PR against both baselines, with their intervals, exactly as written in the file. Never round by hand or edit.
- [ ] **Step 5: Commit** `feat(evaluate): commit the test-window evidence scored once with the f4 model (#10)` with the `eval/` files and FEATURES.
