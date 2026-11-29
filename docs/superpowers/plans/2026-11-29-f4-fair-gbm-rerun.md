# F4 fair rerun of the boosted models: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four fixed boosted candidates (two unweighted, two day-grouped rankers), bootstrap intervals and a `select` command, then re-run the validation comparison once.

**Architecture:** Candidates live in `model/train.py` next to the current four. Rankers keep a one-feature logistic calibrator inside `Fitted` so `predict` still returns [0, 1]. `model/explain.py` uses native TreeSHAP for LightGBM/XGBoost. `model/metrics.py` gains a week-block bootstrap. `pipeline.select_only` writes the JSON without rescoring.

**Tech Stack:** Python 3.12, LightGBM 4.7, XGBoost 3.4, scikit-learn, shap 0.54, pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-f4-fair-gbm-rerun-design.md`

## Global Constraints

- Worktree `D:\Everything\Hackathons\TuniHack 12.0\TuniHack-f4`, branch `feature/5-exploit-model`. Never run git in `...\TuniHack-Threat-Intelligence`. Commit locally, never push.
- Commits: Conventional Commits ending `(#5)`, lowercase, imperative, ≤ 72 chars, no AI trailers.
- Checks before each commit: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest --deselect tests/scripts/test_issues.py` (2 known failures from main there).
- Candidate list is final: `MODEL_NAMES = ("logreg", "random_forest", "lightgbm", "xgboost", "lightgbm_plain", "xgboost_plain", "lightgbm_rank", "xgboost_rank")`. Existing four unchanged.
- `random_state=0` everywhere; same five monotone features (`MONOTONE`) on every LightGBM/XGBoost candidate, rankers included.
- Selection: highest mean validation precision@20, ties to the earlier name. Never compute a metric on a day ≥ 2025-07-01.
- Only `store/` imports duckdb.

## Review Focus

1. A `model.joblib` saved before this change (no `calib` attribute) must still load and predict (the `score` command uses it) — test in Task 1.
2. `_round` in `pipeline.py` must handle the new `[lo, hi]` list values, or the JSON write crashes after a 15-minute run — test in Task 3.
3. `select_only` must never touch `scores.parquet` or `model.joblib` — test in Task 3.
4. A validation week with no rows or a day with no positives must not crash the bootstrap — test in Task 3.
5. Ranker training rows that arrive unsorted by day must still form correct groups — test in Task 1.

---

### Task 1: Four new candidates and ranker calibration

**Files:**
- Modify: `src/tunihack_ti/model/train.py`
- Test: `tests/model/test_train.py`

**Interfaces:**
- Produces: `MODEL_NAMES` (8 names above); `RANKERS = frozenset({"lightgbm_rank", "xgboost_rank"})`; `NAN_NATIVE` gains the four new names; `Fitted.calib: object | None = None` (last field, with default); `Fitted.raw(pool) -> np.ndarray` (the model's own output: `predict_proba[:, 1]` for classifiers, `predict` margin for rankers); `Fitted.predict` = `calib.predict_proba(raw[:, None])[:, 1]` when `calib` is set, else `raw`.

- [ ] **Step 1: Write the failing tests**

```python
NEW = ["lightgbm_plain", "xgboost_plain", "lightgbm_rank", "xgboost_rank"]

@pytest.mark.parametrize("name", NEW)
def test_new_candidates_predict_probabilities(name):
    p = fit(name, TRAIN, []).predict(VAL)
    assert p.shape == (len(VAL),) and ((p >= 0) & (p <= 1)).all() and len(np.unique(p)) > 10

@pytest.mark.parametrize("name", ["lightgbm_rank", "xgboost_rank"])
def test_ranker_calibration_keeps_order(name):
    f = fit(name, TRAIN, [])
    raw, p = f.raw(VAL), f.predict(VAL)
    assert (np.argsort(raw, kind="stable") == np.argsort(p, kind="stable")).all()

def test_ranker_groups_do_not_depend_on_row_order():
    a = fit("lightgbm_rank", TRAIN, []).predict(VAL)
    b = fit("lightgbm_rank", TRAIN.sample(frac=1, random_state=3), []).predict(VAL)
    assert np.allclose(a, b, atol=1e-6)

def test_fitted_saved_before_calib_still_predicts():
    f = fit("random_forest", TRAIN, [])
    del f.__dict__["calib"]  # as unpickled from an old model.joblib
    assert f.predict(VAL).shape == (len(VAL),)
```

Extend `test_more_signal_never_lowers_the_score`'s `name` parametrize to `["lightgbm", "xgboost", *NEW]`.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/model/test_train.py -q`
Expected: FAIL (`unknown model 'lightgbm_plain'`).

- [ ] **Step 3: Implement in `train.py`**

- `make_model`: `lightgbm_plain` = the `lightgbm` settings without `is_unbalance`; `xgboost_plain` = the `xgboost` settings without `scale_pos_weight`; `lightgbm_rank` = `LGBMRanker(objective="lambdarank", ...)` with the `lightgbm_plain` settings; `xgboost_rank` = `XGBRanker(objective="rank:ndcg", ...)` with the `xgboost_plain` settings.
- `fit`: for `RANKERS`, sort the train frame by `day` (stable) before building `X`/`y`; LightGBM gets `group=` the per-day sizes in that order, XGBoost gets `qid=` the day as integer codes. Then `calib = LogisticRegression(random_state=0).fit(raw[:, None], y)`.
- `Fitted.predict` uses `getattr(self, "calib", None)` so old pickles work.

- [ ] **Step 4: Run and see them pass**

Run: `uv run pytest tests/model/test_train.py tests/model/test_pipeline.py -q`
Expected: PASS (`tiny_run` sets `n_estimators=20` on every non-logreg model; rankers accept it).

- [ ] **Step 5: Commit** — `feat(model): add unweighted and day-ranked boosted candidates (#5)`

---

### Task 2: Native TreeSHAP for LightGBM and XGBoost

**Files:**
- Modify: `src/tunihack_ti/model/explain.py` (`_shap`)
- Test: `tests/model/test_explain.py`

**Interfaces:**
- Consumes: `Fitted.name`, `Fitted.model`, `RANKERS` from Task 1.
- Produces: `_shap(f, X) -> np.ndarray` of shape `(rows, len(X.columns))`, unchanged contract.

- [ ] **Step 1: Write the failing tests**

Add `"lightgbm_rank"` and `"xgboost_plain"` to the `fitted` fixture params (the existing reason tests then cover them). Add:

```python
@pytest.mark.parametrize("name", ["lightgbm", "xgboost"])
def test_native_contributions_match_shap(name):
    pool = _pool(400, 0)  # the module's synthetic pool helper
    f = fit(name, pool, [])
    X = build_matrix(pool.head(50), f.cwes, impute=f.impute).reindex(columns=f.columns, fill_value=0.0)
    ref = np.asarray(shap.TreeExplainer(f.model)(X).values)
    ref = ref[:, :, -1] if ref.ndim == 3 else ref
    assert np.allclose(_shap(f, X), ref, atol=1e-4)
```

- [ ] **Step 2: Run** `uv run pytest tests/model/test_explain.py -q` — the new params FAIL only if the shap path cannot explain rankers; the equality test passes today, so it guards Step 3.

- [ ] **Step 3: Implement** — names starting `lightgbm`: `f.model.predict(X, pred_contrib=True)[:, :-1]`; names starting `xgboost`: `f.model.get_booster().predict(xgboost.DMatrix(X), pred_contribs=True)[:, :-1]`. Random forest keeps the parallel `shap` path; logreg unchanged.

- [ ] **Step 4: Run** `uv run pytest tests/model -q` — PASS.

- [ ] **Step 5: Commit** — `perf(model): use native tree shap for boosted winners (#5)`

---

### Task 3: Bootstrap intervals and the `select` command

**Files:**
- Modify: `src/tunihack_ti/model/metrics.py`, `src/tunihack_ti/model/train.py` (`select.report`), `src/tunihack_ti/model/pipeline.py`, `src/tunihack_ti/model/__main__.py`, `Makefile` (add `select` target)
- Test: `tests/model/test_metrics.py`, `tests/model/test_pipeline.py`

**Interfaces:**
- Produces: `precision_ci(frame, score, k, reps=1000, seed=0) -> list[float]` (`[lo, hi]`, 2.5 % and 97.5 % of the mean daily precision@k over resampled ISO weeks); report key `f"precision_at_{k}_ci"` on every model and baseline; `pipeline.select_only(store, s) -> train.Selection`; CLI `python -m tunihack_ti.model select` printing `winner <name>: validation precision@20 <p> [<lo>, <hi>]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_precision_ci_contains_mean_and_is_reproducible():
    rng = np.random.default_rng(0)
    days = pd.date_range("2025-01-01", periods=60).date
    f = pd.DataFrame({"day": np.repeat(days, 30), "cve_id": [f"C{i}" for i in range(1800)],
                      "label": rng.random(1800) < 0.05, "s": rng.random(1800)})
    lo, hi = precision_ci(f, "s", 20)
    assert lo <= precision_at_k(f, "s", 20) <= hi and [lo, hi] == precision_ci(f, "s", 20)

def test_precision_ci_single_week_without_positives():
    f = pd.DataFrame({"day": [date(2025, 1, 1)] * 5, "cve_id": list("abcde"), "label": 0, "s": 1.0})
    assert precision_ci(f, "s", 20) == [0.0, 0.0]
```

In `test_pipeline.py`:

```python
def test_select_only_writes_json_and_leaves_scores(tiny_run, tmp_path):
    s = _copy(tiny_run, tmp_path)
    before = {p.name: p.stat().st_mtime_ns for p in s.model.dir.iterdir()}
    sel = select_only(tiny_run.store, s)
    assert {p.name: p.stat().st_mtime_ns for p in s.model.dir.iterdir()} == before
    out = json.loads(s.model.selection_out.read_text("utf-8"))
    assert out["winner"] == sel.winner
    lo, hi = out["scores"][sel.winner]["precision_at_20_ci"]
    assert lo <= out["scores"][sel.winner]["precision_at_20"] <= hi
```

`_copy` must also point `selection_out` into `tmp_path` (it is shared otherwise). Extend `test_selection_json`'s expectation: every entry of `out["scores"]` has `precision_at_20_ci`.

- [ ] **Step 2: Run and see them fail** — `uv run pytest tests/model -q`: FAIL (`precision_ci` missing).

- [ ] **Step 3: Implement**

- `precision_ci`: daily values from `_day_hits`; group days by `(iso year, iso week)`; draw `n_weeks` weeks with replacement `reps` times with `np.random.default_rng(seed)`; each draw's statistic = mean of the drawn weeks' daily values; return `[float(q2.5), float(q97.5)]`.
- `select.report` adds the CI key. `_round` rounds lists element-wise.
- Move the JSON block of `run` into `_write_report(store, s, sel, columns, rows)`; `run` and `select_only` both call it. `select_only` builds only the train and validation frames and reports `rows = {"train": …, "val": …}`; it writes nothing under `s.model.dir`.
- CLI choice `select`; Makefile `select:` → `uv run python -m tunihack_ti.model select`.

- [ ] **Step 4: Run** the full checks — PASS.

- [ ] **Step 5: Commit** — `feat(model): add bootstrap intervals and a select-only command (#5)`

---

### Task 4: Run the comparison once and record it

**Files:**
- Modify: `eval/model_selection.json` (generated), `README.md` (add the `select` command line), `docs/DESIGN.md` only if it lists the candidates
- No new code.

- [ ] **Step 1: Run** `uv run python -m tunihack_ti.model select` in the background (about 15 min). Expected last line: `winner <name>: validation precision@20 …`.
- [ ] **Step 2: Decide by the rule.** If the winner is `random_forest`, stop: keep `model.joblib` and `scores.parquet`. Otherwise run `uv run python -m tunihack_ti.model` (refit + rescore with native SHAP; time it), then re-check: 3 reasons per row, `selection` tags only on 2025-01-01…2025-06-30, `final` only from 2025-07-01, no NaN likelihood, acceptance tests pass with `rank.likelihood: model` (revert the setting after).
- [ ] **Step 3: Commit** — `docs(model): record the fair boosted-model comparison (#5)` with `eval/model_selection.json` and the README line.
