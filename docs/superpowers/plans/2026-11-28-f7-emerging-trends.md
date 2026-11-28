# F7 Emerging-trend alarms — Implementation Plan

> **For agentic workers:** execute task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the synthetic `/trends` stub with real point-in-time burst alarms (CUSUM / EWMA) on daily CVE counts per product family and per CWE; mark matching ranked stories as `emerging` and apply a small momentum bonus; ship a backtest helper E1 can call.

**Architecture:** New `tunihack_ti.trends` package. `Store` gains one analytical query for daily CVE births (and their CWEs). A `FamilyMatcher` (already in F5) maps each CVE to families. An `AlarmDetector` runs EWMA baseline + CUSUM on each series up to `as_of`. The API serves `TrendsResponse` unchanged. Ranking reads active alarms to set `emerging` and `momentum`.

**Tech Stack:** Python 3.12, uv, DuckDB via `Store` only, pydantic, FastAPI, pytest. No new ML deps.

**Issue:** [#8](https://github.com/EdamHakim/TuniHack-Threat-Intelligence/issues/8) · Spec source: `docs/FEATURES.md` F7, `docs/DESIGN.md` §3.7

## Current state

| Piece | Status |
|---|---|
| `GET /trends` contract (`TrendAlarm`: key, kind, since, statistic) | Frozen — keep |
| Frontend `TrendStrip` + mascot burst bubble | Ready — consume real alarms |
| Ranker `emerging=False`, `MOMENTUM=1.0` | Placeholders waiting on F7 |
| `synthetic.trends` | Stand-in (7d vs prior 4 weeks ratio) — delete after wire-up |
| `src/tunihack_ti/trends/` | Missing |

## Global constraints

- All DuckDB access through `tunihack_ti.store.Store`. No other module imports duckdb.
- Point-in-time: every series day `d` uses only CVEs with `first_seen == d` (and `d <= as_of`). Leakage test required.
- **KEV is never a feature** for raising an alarm. KEV is used only in the **backtest** (label: did exploitation get confirmed after the alarm?).
- Never use NVD-enriched CPE/CVSS for family matching; use CNA `vendors`/`products` + `FamilyMatcher` (same as F5).
- API shapes in `api/schemas.py` do not change. `TrendAlarm.statistic` stays a float the UI shows as `×{stat}`.
- Wording stays TI-safe: alarms are "bursts" / "trends to watch", never "threat detected".
- Commits: Conventional Commits ending in `(#8)`, no co-author trailer. Never push.
- Before each commit: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`.

## Algorithm (decided for the hackathon)

**Series**

1. For each calendar day `d` in `[as_of - history_days, as_of]`, count CVEs with `first_seen = d`.
2. **Family series:** for each family in `families.yaml` (or the profile's assets when a profile is set), count CVEs that `FamilyMatcher` matches that day.
3. **CWE series:** for each CWE id appearing on those CVEs, daily count of CVEs listing that CWE.

**Detector (EWMA + CUSUM)**

- Baseline: EWMA of daily counts with smoothing `alpha` (default `0.2`).
- CUSUM on the residual `count - ewma` (one-sided, upward only):  
  `S_t = max(0, S_{t-1} + residual_t - drift)`.
- Alarm when `S_t >= threshold` and today's count `>= min_count` (avoid sparse noise).
- `since` = first day of the current positive CUSUM run (reset when `S` returns to 0).
- `statistic` = `round(count_today / max(ewma, floor), 1)` so the UI's `×N` stays meaningful (same spirit as the synthetic stub).

Defaults in `settings.yaml` under `trends:` (not frozen):

```yaml
trends:
  history_days: 90
  alpha: 0.2
  drift: 0.5
  threshold: 4.0
  min_count: 3
  ewma_floor: 0.5
  momentum_bonus: 1.15   # multiplier when a story's family or CWE is alarming
```

Tune only on validation-window behaviour if needed; do **not** peek at test-window KEV for tuning.

**Profile filter:** with a profile, only emit `kind=family` alarms for families in that profile (and CWE alarms unchanged, or optionally restrict CWEs to CVEs matching the profile — prefer unrestricted CWE so global bursts still show). Global mode (`profile=None`): all family + CWE alarms.

**Ranking hook**

- Active alarms on `as_of` = alarms where the CUSUM is still above threshold on `as_of`.
- A scored CVE/story is `emerging=True` if any matched family key or any of its CWEs appears in active alarms.
- `momentum = momentum_bonus` when emerging, else `1.0`. Score = likelihood × relevance × momentum.

**Backtest (for E1, not the live API)**

- Over a window, for each fired alarm, look forward `label_days` (90) for any KEV `dateAdded` on a CVE that belongs to that family/CWE and was published near the burst.
- Emit: alarm count, hit rate, median lead days (alarm `since` → KEV), false-alarm count.
- Pure function over `Store`; E1 calls it from `make evidence`. Do not hand-edit numbers.

## Out of scope (this issue)

- F11 AI-stack filter UI (frontend already filters TrendStrip by `AI_FAMILIES` client-side).
- Changing `TrendAlarm` schema or i18n keys.
- Precomputing every test-window day (nice-to-have cache later; on-request is fine for demo).
- Stretch F13 scam panel.

## Review focus

- Leakage: series never include `first_seen > as_of`.
- KEV not used in detector inputs.
- Empty snapshot / early `as_of` → empty `alarms`, no crash.
- Profile with no matching families → empty family alarms (CWE may still fire).
- Ranking: non-emerging stories keep `momentum=1.0`; emerging get the bonus and the badge.
- `/trends` response validates as `TrendsResponse`.

---

### Task 0: Claim the issue

- [ ] Assign `#8` to yourself on GitHub and move the project card to **In progress**.
- [ ] Confirm with Edam that F4 will register a real `LikelihoodSource` later; F7 must not block on it (EPSS likelihood is fine).

### Task 1: Store — daily CVE births query

**Files:**
- Modify: `src/tunihack_ti/store/db.py`, `src/tunihack_ti/store/__init__.py` if re-exports matter
- Test: `tests/store/test_trend_queries.py`

**Interface:**
- `Store.cve_births(start: date, end: date) -> pa.Table`  
  Columns: `cve_id`, `first_seen`, `vendors`, `products`, `cwes`  
  Filter: `start <= first_seen <= end`. Ordered by `first_seen`, `cve_id`.

- [ ] **Step 1:** Failing tests — window bounds, inclusive ends, empty range, leakage (`end` cuts off later CVEs).
- [ ] **Step 2:** Implement via parameterized SQL through `_read` / `_run` only.
- [ ] **Step 3:** Commit `feat(store): query cve births for trend series (#8)`

### Task 2: Series builder + detector

**Files:**
- Create: `src/tunihack_ti/trends/__init__.py`, `schema.py`, `series.py`, `detect.py`, `exceptions.py`
- Modify: `config/settings.yaml`, `src/tunihack_ti/settings.py` (`Trends` settings model)
- Test: `tests/trends/test_series.py`, `tests/trends/test_detect.py`

**Interfaces:**
- `DailySeries(key: str, kind: Literal["family","cwe"], counts: dict[date, int])`
- `build_series(store, matcher, start, end, families: Iterable[str] | None) -> list[DailySeries]`
- `detect_alarms(series: DailySeries, as_of: date, cfg: Trends) -> TrendAlarm | None`
- `alarms_as_of(store, matcher, as_of, cfg, profile_families: set[str] | None) -> list[TrendAlarm]`

- [ ] Unit-test EWMA/CUSUM on a hand-built spike (quiet then burst → one alarm with expected `since` and `statistic >= 2`).
- [ ] Unit-test no alarm when counts stay flat.
- [ ] Leakage test: CVE first_seen `as_of+1` never changes alarms on `as_of`.
- [ ] Commit `feat(trends): ewma-cusum burst detector (#8)`

### Task 3: Wire `GET /trends`

**Files:**
- Modify: `src/tunihack_ti/api/main.py` (drop synthetic for `/trends`)
- Modify: `tests/api/test_contract.py` (still 200; optionally assert schema)
- Test: `tests/trends/test_api_trends.py` (TestClient + tiny in-memory store override if needed)

- [ ] Reuse the snapshot-backed ranker/store already loaded at lifespan; build matcher from `settings.rank`.
- [ ] Profile → filter family alarms to profile asset families; `None` → all.
- [ ] Sort alarms by `-statistic`, then `key` for stability.
- [ ] Commit `feat(api): serve real /trends from F7 detector (#8)`

### Task 4: Ranking — `emerging` + momentum

**Files:**
- Modify: `src/tunihack_ti/rank/ranking.py`, `src/tunihack_ti/rank/factory.py` (inject detector or call `alarms_as_of`)
- Test: `tests/rank/test_ranking.py` (extend) or `tests/trends/test_momentum.py`

- [ ] Replace `MOMENTUM = 1.0` constant with per-row momentum from active alarms.
- [ ] Set `emerging=True` when family/CWE hits an active alarm; keep `False` otherwise.
- [ ] Breakdown.momentum reflects the multiplier used.
- [ ] Commit `feat(rank): emerging badge and momentum from trend alarms (#8)`

### Task 5: Backtest helper (E1 input)

**Files:**
- Create: `src/tunihack_ti/trends/backtest.py`
- Test: `tests/trends/test_backtest.py`

**Interface:**
- `backtest_alarms(store, matcher, start, end, cfg, label_days) -> BacktestResult`  
  Fields: `alarms`, `hits`, `false_alarms`, `median_lead_days` (or `None`).

- [ ] Synthetic mini timeline: burst on family X, KEV added 10 days later on a matching CVE → hit with lead≈10; burst with no later KEV → false alarm.
- [ ] Commit `feat(trends): backtest burst alarms against later KEV (#8)`

### Task 6: Bookkeeping

- [ ] Update `docs/FEATURES.md`: F7 → ✅ (or 🟨 if backtest-only remains thin).
- [ ] Remove or gate dead `synthetic.trends` if unused.
- [ ] Assign project card → **Done** when Tasks 1–5 are green.
- [ ] Commit `docs(features): mark F7 emerging-trend alarms done (#8)`

## Suggested order tonight (~3–4 h)

```
Task 0 → Task 1 (30m) → Task 2 (75m) → Task 3 (30m) → Task 4 (45m) → Task 5 (30m) → Task 6 (15m)
```

If time runs short before freeze: **Tasks 1–4 are the Must demo path** (strip + badges). Task 5 can land as a thin stub returning zeros as long as the function exists for E1 to call.

## Dependencies / coordination

| Who | Need |
|---|---|
| You (Hamza) | Own #8 end-to-end |
| Edam (F4) | No hard dependency; momentum multiplies whatever likelihood exists |
| Yessine (F3) | No hard dependency; ranking already builds stories |
| Frontend | No change expected if `TrendAlarm` shape holds |
| E1 owner | Consumes `backtest_alarms` after this lands |
