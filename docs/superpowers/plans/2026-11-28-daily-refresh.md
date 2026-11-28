# Daily Data Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `ingest --update`, which adds only new rows on top of the snapshot, and a GitHub Actions job that runs it every 3 hours and force-pushes the result to `data/daily-snapshot`.

**Architecture:** The store gets `add_*` methods that insert only new keys and count changed records. A new orchestrator, `update()`, in `ingest/update.py` runs a registry of source steps. Each step is isolated: a failure is recorded and the run moves on. It then exports the snapshot and writes `RUN.md`. A workflow file restores the previous snapshot from the branch, runs the update and pushes a single orphan commit.

**Tech Stack:** Python 3.12, uv, DuckDB, pyarrow, httpx, pytest, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-28-daily-refresh-design.md`

## Global Constraints

- The update never changes a stored row. On a key conflict, the row first seen wins.
- `first_seen` always comes from the source (CVE `datePublished`, KEV `dateAdded`, EPSS score date, PoC `created_at`, SSVC `timestamp`, advisory date). It is never the fetch time.
- Only `src/tunihack_ti/store/` imports duckdb.
- NVD is not fetched in update mode. `nvd_cvss` is re-exported unchanged.
- CERT-FR/ANCS look back: newest stored advisory `published` minus **14 days**, never earlier than `ingest.start`.
- The EPSS step is skipped when the cvelist step failed. A 404 for a not-yet-published EPSS day is not a failure.
- Exit non-zero only when every step failed, or when the export failed. If every step failed, don't export.
- Workflow: cron `0 */3 * * *` plus `workflow_dispatch`, `concurrency` set, `permissions: contents: write`, target branch `data/daily-snapshot`, one orphan commit, force-pushed. Never touch `main`.
- Commits: `<type>(<scope>): <summary> (#3)`, with no AI trailers. Commit locally only, and never push (the user pushes).
- Checks before each commit: `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`.

## Review Focus

1. **The same key twice in one batch** (a PoC repo listed twice, a CVE in two bulk files): the add must not crash, and the first occurrence wins. Tested in Task 1.
2. **An empty batch** (no new KEV today): the add returns 0 added and 0 changed with no SQL error. Tested in Task 1.
3. **Every source fails** (the runner is offline): the run exits non-zero and leaves the snapshot files as they were. Tested in Task 2.
4. **Today's EPSS file isn't published yet** (404): the EPSS step reports ok with 0 added, not failed. Tested in Task 2.
5. **The first run, when `data/daily-snapshot` doesn't exist yet:** the workflow falls back to the snapshot on `main`. This is checked by hand in Task 4, step 3.

---

### Task 0: Land the prerequisite feed work

The update depends on the uncommitted NVD, Vulnrichment, CERT-FR and ANCS work on `feature/3-remaining-feeds`.

- [ ] **Step 1:** On `feature/3-remaining-feeds`, run the checks. Expected: all green.
- [ ] **Step 2:** Commit that work as the user scoped it, for example `feat(ingest): add vulnrichment, nvd, cert-fr and ancs feeds (#3)` plus `build(snapshot): ...` for the parquet files. Show the user the file list before committing.
- [ ] **Step 3:** Run `git switch -c feature/3-daily-refresh`. Commit the spec and this plan with `docs: add daily refresh design and plan (#3)`.

### Task 1: Store, add only new rows

**Files:**
- Modify: `src/tunihack_ti/store/schema.py` (add `AddResult` and `KEYS`)
- Modify: `src/tunihack_ti/store/db.py` (add `add_*`, `latest_advisory_published`, and the private `_add`)
- Test: `tests/store/test_store_add.py`

**Interfaces:**
- Produces:
  - `AddResult`: `@dataclass(frozen=True, slots=True)` with `added: int` and `changed: int`.
  - `KEYS: dict[Table, tuple[str, ...]]`: `cve`, `kev`, `ssvc` and `nvd_cvss` map to `("cve_id",)`; `poc` to `("cve_id", "url")`; `epss` to `("cve_id", "first_seen")`; `advisory` to `("advisory_id",)`.
  - `Store.add_cves`, `add_kev`, `add_pocs`, `add_ssvc` and `add_advisories`, each `(rows: Sequence[<Record>]) -> AddResult`.
  - `Store.latest_advisory_published() -> date | None`.

- [ ] **Step 1: Write the failing tests** in `tests/store/test_store_add.py`. Reuse the record builders from `tests/store/test_store.py` (move them into `tests/store/conftest.py` if importing between test files gets awkward).
  - `test_add_inserts_only_new_keys`: start with replace_cves([A]), then run add_cves([A, B]); expect `AddResult(added=1, changed=0)` and `count("cve") == 2`.
  - `test_add_keeps_first_seen_version`: stored A has `description="old"`; add A with `"new"`. Expect `AddResult(added=0, changed=1)`, and the stored description is still `"old"`.
  - `test_add_poc_uses_cve_and_url`: the same cve_id with two different urls gives added=2, and the same pair again gives added=0.
  - `test_add_duplicate_key_in_batch`: add_kev([X(day1), X(day2)]) on an empty store gives added=1, and the stored first_seen is day1.
  - `test_add_empty_batch`: `add_ssvc([]) == AddResult(0, 0)`.
  - `test_latest_advisory_published`: None on an empty store, and the max `published` after two advisories.
- [ ] **Step 2:** Run `uv run pytest tests/store/test_store_add.py -v`. Expected: FAIL (ImportError on `AddResult`).
- [ ] **Step 3: Implement** `_add(table: Table, rows: Sequence[BaseModel]) -> AddResult`, modelled on `_replace`:
  - Dedupe in Python on `KEYS[table]`, keeping the first occurrence.
  - Register an Arrow `src` table.
  - Count `changed` as rows in `src` that join the table on the key and differ in any column (`IS DISTINCT FROM` over the full row).
  - Insert the anti-join (`INSERT INTO t BY NAME SELECT src.* FROM src ANTI JOIN t USING (<key>)`) inside BEGIN/COMMIT, with ROLLBACK on `duckdb.Error`.
  - The public `add_*` methods are one-liners.
- [ ] **Step 4:** Run `uv run pytest tests/store -v`. Expected: PASS, and the existing leakage tests still pass.
- [ ] **Step 5:** Commit with `feat(store): add rows without overwriting first-seen versions (#3)`.

### Task 2: Update orchestrator and run summary

**Files:**
- Create: `src/tunihack_ti/ingest/update.py` (the steps registry, `update()`, and the `RUN.md` writer)
- Modify: `src/tunihack_ti/store/schema.py` only if a shared type is needed; otherwise keep the types in `update.py`
- Modify: `src/tunihack_ti/settings.py` and `config/settings.yaml`: add `Ingest.history_since: date`, set to `2026-11-28`, with the yaml comment "first update run; CNA edits before this day are not kept". `render_run` takes it from there.
- Test: `tests/ingest/test_update.py`

**Interfaces:**
- Consumes: `Store.from_snapshot`, `Store.add_*`, `Store.latest_advisory_published`, `Store.epss_days`, `Store.put_epss` and `Store.export_snapshot`, plus the existing fetchers: `cvelist.fetch/read_bulk`, `kev`, `poc`, `vulnrichment`, `certfr.fetch/read`, `ancs.fetch/read`, `epss.days/fetch/describe`.
- Produces:
  - `StepContext`: frozen dataclass with `store: Store`, `client: httpx.Client`, `config: Ingest`, `end: date` and `pool_days: int`.
  - `StepResult`: frozen dataclass with `name: str`, `status: StepStatus` (an Enum of `OK`, `FAILED` and `SKIPPED`), `added: int`, `changed: int` and `detail: str`.
  - `STEPS: dict[str, Callable[[StepContext], AddResult]]`, in the order cvelist, kev, poc, ssvc, certfr, ancs, epss. There is one module-level function per source.
  - `update(job: IngestJob, steps: Mapping[str, Callable[[StepContext], AddResult]] = STEPS, client: httpx.Client | None = None) -> list[StepResult]`. It raises `UpdateFailedError(IngestError)` when every step failed or the export failed.
  - `advisory_since(latest: date | None, start: date) -> date`, which returns `max(start, latest - 14 days)` and `start` when `latest` is None.
  - `render_run(results: list[StepResult], ran_at: datetime, history_since: date) -> str`. It renders a Markdown table with one row per step, the run time, and the line "Edit history kept from <history_since>". The builder picks the layout.

- [ ] **Step 1: Write the failing tests** in `tests/ingest/test_update.py`. Use a tiny snapshot written by `Store.export_snapshot` into `tmp_path`, and fake steps passed through `steps=`.
  - `test_failing_step_does_not_stop_run`: `{"a": ok_step, "b": raises IngestError}`. Expect results `[OK, FAILED]`, the snapshot re-exported, and `RUN.md` present and mentioning `b`.
  - `test_all_steps_failed_raises_and_keeps_snapshot`: every step raises. Expect `UpdateFailedError`, and the parquet mtimes are unchanged.
  - `test_epss_skipped_when_cvelist_failed`: `{"cvelist": raises, "epss": records_call}`. Expect epss status `SKIPPED`, and the step is never called.
  - `test_httpx_error_counts_as_failed`: a step raising `httpx.ConnectError` gives `FAILED`.
  - `test_advisory_since`: `(None, start) -> start`, `(date(2026,11,20), date(2023,3,7)) -> date(2026,11,6)`, and `(date(2023,3,10), date(2023,3,7)) -> date(2023,3,7)`.
  - `test_epss_step_unpublished_day_is_ok`: run the real `epss` step with the EPSS fetch patched (via `monkeypatch` on `epss.fetch`) to return `[]`, the way `epss.fetch` already does on `NotPublishedError`. Expect status `OK` with `added == 0`.
- [ ] **Step 2:** Run `uv run pytest tests/ingest/test_update.py -v`. Expected: FAIL (ModuleNotFoundError).
- [ ] **Step 3: Implement `update.py`:**
  - Each step function mirrors the matching block in `pipeline.run`, but calls `add_*`.
  - CERT-FR and ANCS pass `advisory_since(store.latest_advisory_published(), cfg.start)` in place of `cfg.start`.
  - The EPSS step's `added` is the sum of `put_epss` returns, with `changed=0`.
  - `update()` loads `Store.from_snapshot(job.snapshot_dir)`, opens `make_client()` unless one is injected, and runs the steps in order. It catches `(IngestError, httpx.HTTPError)` per step and skips `epss` when `cvelist` is not OK.
  - It then exports and writes `job.snapshot_dir / "RUN.md"`, and logs one line per step. Don't log and also raise the same error.
- [ ] **Step 4:** Run `uv run pytest tests/ingest -v`. Expected: PASS.
- [ ] **Step 5:** Commit with `feat(ingest): add incremental update that keeps first-seen rows (#3)`.

### Task 3: CLI flag, make target, README

**Files:**
- Modify: `src/tunihack_ti/ingest/__main__.py`, `Makefile`, `README.md`
- Test: `tests/ingest/test_main.py`

**Interfaces:**
- Consumes: `update(job)` and `UpdateFailedError` from Task 2.

- [ ] **Step 1: Write the failing test** `test_update_flag_calls_update`. Monkeypatch `tunihack_ti.ingest.__main__.update` and `.run` to record calls, then call `main(["--update"])`. Expect `update` called once and `run` never called. Also test that `main([])` calls `run` only.
- [ ] **Step 2:** Run `uv run pytest tests/ingest/test_main.py -v`. Expected: FAIL (`main` takes no args).
- [ ] **Step 3: Implement** `main(argv: Sequence[str] | None = None) -> None` with `argparse` and a `--update` flag. On `UpdateFailedError`, log once and `raise SystemExit(1)`.
  - Add a `make update` target: `uv run python -m tunihack_ti.ingest --update`.
  - Add a README section "Fresh data" with the update command and the two `git fetch` / `git checkout origin/data/daily-snapshot -- data/snapshot` lines from the spec, plus `git restore data/snapshot` to go back.
- [ ] **Step 4:** Run `uv run pytest tests/ingest -v`, then the full checks. Expected: PASS.
- [ ] **Step 5:** Run `uv run python -m tunihack_ti.ingest --update` locally once, against the real snapshot and network. Expected: `RUN.md` written, and most steps OK. Note any step that fails and why. Don't commit the changed parquet or RUN.md files: run `git restore data/snapshot` and delete `RUN.md`.
- [ ] **Step 6:** Commit with `feat(ingest): add --update flag and make update (#3)`.

### Task 4: Scheduled workflow

**Files:**
- Create: `.github/workflows/daily-snapshot.yml`

- [ ] **Step 1: Write the workflow:**
  - Triggers: `on: schedule: - cron: "0 */3 * * *"` plus `workflow_dispatch`.
  - `permissions: contents: write`.
  - `concurrency: {group: daily-snapshot, cancel-in-progress: false}`.
  - One job on `ubuntu-latest`. Use `actions/checkout` and `astral-sh/setup-uv` pinned to exact release tags, both at least two weeks old, then run `uv sync --frozen`.
  - Restore step: `if git fetch --depth 1 origin data/daily-snapshot; then git checkout FETCH_HEAD -- data/snapshot; fi`, which falls back to `main`'s snapshot on the first run.
  - Run `uv run python -m tunihack_ti.ingest --update`, then `cat data/snapshot/RUN.md >> "$GITHUB_STEP_SUMMARY"` with `if: always()` and the file present.
  - Publish step: in a temp dir, `git init`, copy `data/snapshot/`, commit as `github-actions[bot]` with `chore(snapshot): refresh <UTC timestamp> (#3)`, then `git push --force "https://x-access-token:${{ github.token }}@github.com/${{ github.repository }}" HEAD:refs/heads/data/daily-snapshot`.
- [ ] **Step 2:** Lint with `uvx actionlint .github/workflows/daily-snapshot.yml`, or run `uv run python -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/daily-snapshot.yml` if actionlint is unavailable. Expected: no errors.
- [ ] **Step 3:** Commit with `ci: refresh the snapshot every 3 hours on a data branch (#3)`. Then the user verifies by hand after merging to `main`: run the workflow from the Actions tab, confirm the job summary shows the step table, and confirm the branch `data/daily-snapshot` exists with one commit (this covers Review Focus 5). A second manual run should still show one commit (force-push).

### Task 5: Bookkeeping

- [ ] **Step 1:** In `docs/FEATURES.md`, keep F2 at 🟨 until the first scheduled run succeeds, then set it to ✅. `docs/DISCLOSURE.md` needs no change, because there are no new sources.
- [ ] **Step 2:** Give the user the push command for `feature/3-daily-refresh` and a PR description in chat. The title is `feat(ingest): refresh the snapshot every 3 hours (#3, part N)`, and the body follows the repo template. Say clearly that the schedule only starts after the merge to `main`, and that the target is before 05:00 UTC.
