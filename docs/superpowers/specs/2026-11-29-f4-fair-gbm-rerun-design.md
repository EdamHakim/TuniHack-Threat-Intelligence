# F4 follow-up: give the boosted models a fair try (design)

Issue #5 · 29 Nov 2026 · small change · status: approved 29 Nov 2026

## Why

A stronger headline number for the report and video. The headline is the test-window result that
E1 (#10) will measure; validation only picks the model. In the first run LightGBM scored 0 and
XGBoost was probably held back, because of class weighting (`is_unbalance` makes LightGBM's
probabilities saturate at 0 and 1). Random forest won with validation precision@20 0.0522.

## Goals

- Re-run the validation comparison with a small set of candidates, fixed now, before any result:
  - the current four, unchanged (logreg, random_forest, lightgbm, xgboost);
  - `lightgbm_plain`, `xgboost_plain`: the same settings without class weighting;
  - `lightgbm_rank`: LightGBM `lambdarank` with one query group per pool day;
  - `xgboost_rank`: XGBoost `rank:ndcg` with one query group per pool day.
- Week-block bootstrap 95% intervals for every model's and baseline's validation precision@20, in
  `eval/model_selection.json`.
- Reasons stay the model's own SHAP. A LightGBM or XGBoost winner gets them from the library's
  native TreeSHAP (`pred_contrib` / `pred_contribs`), which takes minutes, not hours.

## Non-goals and anti-goals

- No new features, no stride change, no hyper-parameter search (too few positives: it would tune to
  validation noise).
- Never look at or compute test-window metrics. Never pick on anything but validation.
- No candidate added after seeing these results; this list is final for the freeze.

## Constraints (unchanged, frozen)

Splits, K = 20, the label, `random_state=0`, monotone constraints on the same five features (the
rankers keep them), selection = highest mean validation precision@20, ties to the earlier name.

## Approaches

- **A. Fixed candidate set in the existing comparison (picked by the user).** About 30 min of code
  and 15 min of running.
- B. A, plus new features and every-day training. More upside, about 2 h or more with leakage tests;
  too tight before 06:00.
- C. A hyper-parameter search. Dropped: with about 300 positives it overfits validation.

## Design

- `train.py`: the four new names in `MODEL_NAMES` (after the current four, so ties keep the old
  ones). Rankers fit on rows sorted by day with group sizes per day. Their raw scores are mapped to
  a probability by a one-feature logistic fit on the training rows (my call): order is kept, so
  precision@20 is unchanged, and F5 still gets a value in [0, 1] to multiply by relevance.
- `metrics.py`: `precision_ci(frame, score, k, reps=1000)`: resample whole ISO weeks of daily
  precision@20 with replacement, seed 0, return the 2.5% and 97.5% points.
- `explain.py`: LightGBM and XGBoost winners use native contributions (bias column dropped);
  random forest keeps the parallel `shap` path; logreg unchanged.
- New command `python -m tunihack_ti.model select` (my call): runs only the comparison and writes
  `eval/model_selection.json`. Then:
  - if `random_forest` still wins, stop. Its settings and seed are unchanged, so the existing
    `model.joblib` and `scores.parquet` are what a full run would produce again;
  - if another model wins, run the full `python -m tunihack_ti.model` (fast with native SHAP).
- Tests: rankers train and predict in [0, 1]; native contributions give 3 reasons per row and match
  `shap` on a few rows; the bootstrap interval contains the mean and is reproducible.

## Left to the builder

Exact LightGBM/XGBoost ranker settings (start from the current ones: 400 trees, lr 0.05), and the
JSON field name for the intervals.
