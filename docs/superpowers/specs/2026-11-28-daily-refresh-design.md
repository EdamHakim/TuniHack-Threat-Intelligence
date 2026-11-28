# Daily data refresh (F2, #3)

## Intent

Two goals:

1. The demo's "today" view shows CVEs published this morning, not CVEs from the day the snapshot was built.
2. Judges can see that the collection runs every day without anyone starting it.

Today `uv run python -m tunihack_ti.ingest` rebuilds every table from scratch (`Store.replace_*`), and nothing runs on a schedule. A full rebuild takes too long to run daily, because it pulls the whole cvelistV5 bulk, every NVD yearly feed and the full CERT-FR crawl. It also overwrites CNA-edited records, which loses the "record as of D" that AGENTS.md asks for.

## Goals

- An **update mode**: `uv run python -m tunihack_ti.ingest --update` (and `make update`). It starts from the existing snapshot, adds only rows it has not seen, and writes the snapshot back.
- A **scheduled GitHub Actions workflow** runs the update mode once a day and keeps the result on a dedicated branch.
- A **run summary** per run: rows added per table, sources that failed, and the run time. It goes into the Actions job summary and into `data/snapshot/RUN.md` on the snapshot branch.

## Non-goals

- No new data sources. All eight sources from DESIGN.md already have fetchers.
- No change to the API or frontend. Wiring the today view to the store is separate work (F5 and the ranked list view).
- No changes to the frozen split, label, K or model training. Rows added after 2026-06-30 fall outside every evaluation window.
- NVD CVSS stays in the full rebuild only. It serves the CVSS baseline, which is scored on the frozen test window.

## Anti-goals (a failure even if it runs)

- A daily run that **overwrites** rows already stored. An edited CNA record or SSVC assessment must keep the version first seen, or point-in-time replay breaks.
- One source failing (for example ANCS blocking a cloud IP) makes the whole run fail, so no snapshot gets published.
- A bot commit on `main`, or repo history growing about 47 MB a day.
- The demo depending on the network: the demo still runs offline from `data/snapshot/`.

## Constraints

- Point-in-time rule: every row keeps its source-defined `first_seen` (CVE `datePublished`, KEV `dateAdded`, EPSS score date, PoC `created_at`, SSVC `timestamp`, advisory date). The update mode never resets `first_seen`.
- Only `store/` touches DuckDB.
- httpx with the existing retry client. Fetchers raise `IngestError`.
- The snapshot is about 47 MB in Parquet (cve 27 MB, epss 19 MB).
- Feature freeze is 29 Nov at 06:00. The first scheduled run should be live before then.

## Approaches

| | Approach | Trade-off |
|---|---|---|
| A | Update command run locally (Task Scheduler or cron) | Simple. Runs only while the laptop is on, so the only proof of daily runs is a local log. |
| **B (chosen)** | **The same command, scheduled in GitHub Actions** | **Public run history. Needs somewhere to keep the snapshot between runs, and a cloud runner may be blocked by small sites.** |
| C | Scheduler inside FastAPI | Rejected. It ties the demo server to the venue Wi-Fi. |

Where the cloud run keeps its result was decided as **a separate branch, `data/daily-snapshot`, holding one commit that is force-pushed each run**. This keeps `main` untouched and the repo small. Committing to `main` daily (+47 MB per day) and Actions artifacts (expire after 90 days, need a zip download before the demo) were rejected.

## Design

### Store: add only new rows

- New `Store.add_<table>(rows) -> int` methods, one per table except `nvd_cvss`. They insert rows whose primary key is not already present (`INSERT ... ON CONFLICT DO NOTHING`, or an anti-join) and return how many were added.
- PoC has no single-column key. Its identity is `(cve_id, url)`, so a repo listed again is not added twice.
- `replace_*` stays for the full rebuild.
- A count of **changed records** per table (same key, different content) is logged and written to the summary but not stored. AGENTS.md: "otherwise report how many records changed".

### Ingest: `--update` mode

The orchestrator in `pipeline.py` gets a second entry point, `update(job)`, that:

1. Loads the store with `Store.from_snapshot(snapshot_dir)`.
2. Runs each source as its own step: cvelist, KEV, PoC, Vulnrichment, CERT-FR, ANCS, EPSS. A step that raises `IngestError` or `httpx.HTTPError` is recorded as failed in the summary, and the run continues.
3. Limits the crawlers to recent data. CERT-FR and ANCS start from the newest advisory `published` date in the store minus 14 days, not from `ingest.start`, because revised advisories keep their reference. EPSS keeps its existing "skip days already loaded" logic.
4. cvelistV5: downloads the latest midnight bulk release, as the full ingest does, and adds unseen CVE IDs. *(Builder's call: the hourly delta assets are an optional optimisation if the bulk turns out too slow on the runner.)*
5. Exports the snapshot and writes `RUN.md`.
6. Exits non-zero only when **every** source failed or the export failed.

Two rules the independent steps must respect:

- **EPSS depends on cvelist.** `put_epss` keeps only scores for CVEs already in the `cve` table inside the pool window, and `epss_days()` then marks the day as loaded. If cvelist failed, the EPSS step is skipped and recorded as "skipped: cvelist failed". The next run picks the day up, so no CVE loses its EPSS as of D.
- **Advisory revisions.** Both readers set `first_seen` to the latest revision date (`certfr.py:49`, `ancs.py:101`), and `advisory_id` is the key. Under first-wins, a revision of an advisory already stored is dropped. That is accepted for now: F3 needs the advisory's CVE link, and revisions rarely change it. The 14-day look-back exists to catch new advisories missed by a failed run, not revisions. Revisions are counted as changed records in `RUN.md`. *(Designer's call. Storing each revision under `(advisory_id, first_seen)` would change the schema and F3, so it is out of scope.)*

`__main__.py` gets an `--update` flag via `argparse`. `make update` runs the same command.

### Workflow: `.github/workflows/daily-snapshot.yml`

- Triggers: `schedule` every 3 hours (`0 */3 * * *`), plus `workflow_dispatch` for a manual run before the demo. Every 3 hours rather than daily so that several real runs appear before the 29 Nov 10:00 deadline, and new CVEs show up within 3 hours. EPSS publishes once a day; runs before that day's file appears just skip it (the "days already loaded" logic picks it up on a later run). A 404 for today's EPSS file is a skip, not a failure.
- `permissions: contents: write`, and `concurrency` so two runs never overlap.
- Steps:
  1. Check out `main`.
  2. Restore `data/snapshot/` from `origin/data/daily-snapshot` if that branch exists, otherwise keep the one on `main`.
  3. Run `uv sync`, then `uv run python -m tunihack_ti.ingest --update`.
  4. Append `RUN.md` to `$GITHUB_STEP_SUMMARY`.
  5. Create an orphan commit holding only `data/snapshot/`.
  6. Force-push it to `data/daily-snapshot`.
- No secrets are needed, because every source is public.

### Using it for the demo

```bash
git fetch origin data/daily-snapshot
git checkout origin/data/daily-snapshot -- data/snapshot
```

Running `git restore data/snapshot` goes back to the committed snapshot. The README gets this as a short "Fresh data" section, together with the update command.

### Tests (`tests/ingest/`, `tests/store/`)

- `add_*` inserts only new keys and leaves an existing row unchanged when the same key comes in with different content.
- The changed-record count is correct.
- `update()` with one fake source raising `IngestError` still exports the snapshot, and the summary lists that source as failed.
- The CERT-FR and ANCS start date is derived from the store (newest `published` minus 14 days).
- No new leakage tests are needed, because no new feature is added. The existing `first_seen` gates are unchanged.

## Dependencies and starting state

- This builds on the uncommitted feed work on `feature/3-remaining-feeds`: the NVD, Vulnrichment, CERT-FR and ANCS fetchers and the `ssvc`, `nvd_cvss` and `advisory` tables. That work is committed first. This change goes on a new branch cut from it.
- GitHub runs scheduled and manual workflows only from the default branch. The schedule goes live once both changes are merged to `main`, which the user does. Target: before the 06:00 freeze.
- The first run starts from the snapshot on `main`. That snapshot came from a full rebuild, so CNA records edited before it hold their edited version. Point-in-time history of edits therefore starts on the snapshot date. `RUN.md` states that date.
- The update re-exports `nvd_cvss` unchanged, because `from_snapshot` loads every table. That keeps the snapshot complete for the CVSS baseline.
- EPSS grows by about one pool window of rows per day (the `put_epss` window). Over the demo period this is accepted, and nothing is pruned.

## Decided by the user

- Goal: a fresh "today" for the demo, plus proof of daily runs.
- Approach B (GitHub Actions).
- Results go to a separate branch with one commit, force-pushed each run.
- The schedule runs every 3 hours, not daily.

## Calls made by the designer (check these)

- The branch is named `data/daily-snapshot`.
- When today's EPSS file isn't published yet, the run skips it rather than failing.
- NVD is excluded from the update mode.
- The CERT-FR/ANCS look-back is 14 days.
- On a key conflict the first-seen row wins.
- The run fails only when every source fails.

## Left to the builder

- Whether to use cvelist hourly deltas instead of the bulk.
- The exact layout of `RUN.md`.
- Whether `add_*` is one generic private helper (preferred, DRY) or one method each.
