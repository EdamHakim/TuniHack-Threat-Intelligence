# Final evidence run (E1, #10 part 3)

## Intent

Score the test window (2025-07-01 → 2026-06-30) once, with the F4 model chosen on validation, and commit the result. Every number in the report and the video comes from these files (AGENTS.md: "Evidence is mandatory").

## Goals

- `make evidence` produces `eval/evidence-validate.*`, `eval/evidence-test.*` and `eval/replay-test.json` with the F4 model as the prototype's likelihood, next to the CVSS and EPSS baselines.
- The test window can only be scored by the model, only with complete scores, and only once.

## Non-goals

- Re-fitting or speeding up the model. The teammate's `data/model/` (scores.parquet, model.joblib) is used as is; it was checked on 29 Nov: all 181 validation days (`selection` model) and all 365 test days (`final` model) present, pools identical to our snapshot on five sample days, no null or out-of-range scores.
- Demo-machine setup (copying `data/model/` there).
- Any change to metrics, split, K, label or profiles (frozen).

## Anti-goals

- A test-window result that is secretly EPSS: `ModelLikelihood` falls back to EPSS on a day with no scores, silently.
- A second look at the test window that replaces the first.

## Constraints

- `data/model/` is git-ignored; CI and teammates without it must keep working.
- Feature freeze 06:00, deadline 10:00 on 29 Nov 2026.

## Approaches

1. **Chosen: `rank.likelihood: model` in settings, plus a guard on test-window runs.** One YAML line; a missing scores file already falls back to EPSS (`read_scores` returns an empty table), so CI is unaffected. The guard makes the fallback impossible where it matters.
2. A `--likelihood` CLI flag on evaluate and replay. Rejected: two entry points to change, and the demo would still rank with EPSS.
3. Trust the run without a guard. Rejected: one mistaken rerun or one missing day would break the evidence with nothing to show it.

## Design

- `config/settings.yaml`: `rank.likelihood: model`.
- A check run before any test-window scoring, by both `python -m tunihack_ti.evaluate --window test` and `python -m tunihack_ti.evaluate.replay`. It refuses (exit 1, clear message, nothing written) when:
  1. `rank.likelihood` is not `model`;
  2. any test-window day is missing from `scores.parquet` (checked with `store.scored_days`);
  3. `eval/evidence-test.json` already exists. Rerunning on purpose means deleting that committed file, which shows in git.
- Validation-only runs (`make evidence-validate`) are not guarded.
- Each refusal has a test under `tests/evaluate/`.
- Run `make evidence` once, commit the `eval/` outputs, set E1 to ✅ in `docs/FEATURES.md`, and update the README status lines that say the model is off by default.

## Left to the builder

- Where the check lives (a small function in `tunihack_ti/evaluate`) and its exception type.
- Exact message wording.
