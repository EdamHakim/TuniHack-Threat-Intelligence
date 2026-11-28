# README Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `README.md` describe what is actually built on `main`, prove the how-to-run steps from a fresh offline clone, and keep its disclosure table in line with `docs/DISCLOSURE.md`.

**Architecture:** Docs only, with no code changes. Task 1 runs every README command from a fresh clone and writes down what happened. Task 2 rewrites the README from that log alone. Task 3 syncs the disclosure tables. One branch, one PR, `Closes #52`.

**Tech Stack:** Markdown, uv, npm, gh.

**Spec:** GitHub issue #52 (`gh issue view 52`), plus the AGENTS.md rules on *planned* markers, disclosure and output wording.

## Global Constraints

- Remove a *planned* marker only after actually running that command (AGENTS.md).
- Every external model, API and dataset appears in both `docs/DISCLOSURE.md` and the README table.
- Wording: "threats to products like yours", never "you are vulnerable". Use "priority", never "threat detected".
- Never type a metric number into the README by hand. Link `eval/` files instead.
- The demo and evaluation run offline from `data/snapshot/`, which is committed (about 47 MB), so a fresh clone needs no `ingest`.
- Do not change the "Our objective (pre-registered)" section. It is frozen.
- Branch `docs/52-readme-refresh`, commits `docs(readme): …`, with no AI trailers.
- Due before 29 Nov 10:00. This is a fix, so it is allowed after the 06:00 freeze.

## Facts found on `main` (28 Nov, commit 671edbf)

- The status banner still says "Today only the profiles, settings, API stubs and the web shell exist". This is false.
- Live endpoints: `/profiles` (GET, POST), `/families`, `/rank`, `/stories/{id}`, `/trends`, `/graph`, `/replay/events` and `/evaluation`. `/ask` returns 503 with no LLM key and 501 with one, until F10 (`src/tunihack_ti/api/main.py:235-243`). The README line "The other endpoints still return empty stubs" is false.
- `uv run tunihack-ti train` does not exist. F4 lives on `feature/5-exploit-model` (not merged), and its command is `uv run python -m tunihack_ti.model [run|score]` (`make model`).
- `make evidence` = `replay` + `evaluate --window validate --window test`. The test window may be scored only once, by the chosen model, so it waits for F4.
- FEATURES.md status: ✅ F1 F2 F7 E2 F9 F10b F11 F12 F14; 🟨 F3 F5 F6 F8 E1; ⬜ F4 F10 F13 S1 S2 F15–F20.

## Review Focus

1. **F4 merges midway through this work.** The README must match `main` at the moment the PR merges. Re-run Task 1 steps 5–6 after any merge to `main` that touches `model/`, `Makefile` or `api/`.
2. **First API request is slow.** The API takes about 30 s to load the snapshot. A reader who calls `/rank` right away gets a refused connection. Task 1 records the real wait, and the README states it.
3. **Windows readers.** `make` is not installed by default. Every `make` target in the README needs its plain `uv run …` equivalent next to it.
4. **`/evaluation` and the Time Machine are empty on a fresh clone.** `eval/` holds only untracked validate files. Task 1 records what a fresh clone serves. The README says which command fills them.
5. **The no-LLM-key path.** With no key set, the assistant panel must be hidden and nothing else may break. The README says so.

---

### Task 1: Fresh-clone run log

**Files:**
- Create: `C:\Users\hakim\AppData\Local\Temp\claude\<session>\scratchpad\run-log.md` (scratch file, never committed)

**Interfaces:**
- Produces: `run-log.md`, with one row per README command: `command | ran? | result (ok / error text / seconds)`. Task 2 reads only this file.

- [ ] **Step 1:** Clone `main` into the scratchpad: `git clone --depth 1 <repo-url> fresh && cd fresh`. Expected: `data/snapshot/*.parquet` is present.
- [ ] **Step 2:** Turn off network access for the rest of the task where possible. At minimum, confirm that nothing below downloads data. Run `uv sync`. Expected: exit code 0 (the package cache is allowed).
- [ ] **Step 3:** Run `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`. Record pass and fail counts.
- [ ] **Step 4:** Run `uv run python -m tunihack_ti.evaluate --window validate`. Expected: `eval/evidence-validate.{json,md}` are written. Record the run time. Do **not** run `--window test`.
- [ ] **Step 5:** Start `uv run uvicorn tunihack_ti.api.main:app` in the background. Poll `curl -s localhost:8000/profiles` until it answers and record the seconds. Then curl `/families`, `/rank?k=20`, `/trends`, `/graph`, `/replay/events`, `/evaluation` and `POST /ask`. Record the status code and whether each body is empty.
- [ ] **Step 6:** If F4 is merged: run `uv run python -m tunihack_ti.model run` and record the winner line and the run time. Otherwise, record "not on main".
- [ ] **Step 7:** Run `cd web && npm ci && npm run build`. Then run `npm run dev` and load `localhost:5173` in the browser pane with no LLM key set. Record that the assistant panel is hidden and that the ranked list loads.
- [ ] **Step 8:** Stop the servers. Check that `run-log.md` has a row for every command in the README's "How to run" block, plus `make replay`. `uv run python -m tunihack_ti.evaluate.replay` takes about 20 min: run it in the background and record the run time, or record "not run" so the README keeps the command marked *planned*.

### Task 2: Rewrite the README to match the log

**Files:**
- Modify: `README.md`: status banner (line 5), the Architecture *planned* note, the "How to run" block, the paragraph after "Fresh data" (starting "`/rank` and `/stories/{id}` now rank…"), and a new "What works and what does not" section placed before "Limitations".
- Modify: `docs/FEATURES.md`, only if Task 1 contradicts a status mark.

**Interfaces:**
- Consumes: `run-log.md` from Task 1.

- [ ] **Step 1:** Replace the banner with a dated status line (for example "Status (29 Nov 2026): working prototype; see *What works and what does not*"). Remove the Architecture *planned* note, or reduce it to the parts not yet built (the model box, if F4 is not merged, and the assistant).
- [ ] **Step 2:** In "How to run", start with "a fresh clone already has `data/snapshot/`; `ingest` is only needed to rebuild it". Replace the `tunihack-ti train` line with `uv run python -m tunihack_ti.model run` (`make model`). Keep it marked *planned* unless the log shows it ran on `main`. Keep `make evidence` marked *planned* until the final test-window run has actually happened. Give every `make` target its `uv run` form. Add the startup wait from the log.
- [ ] **Step 3:** Replace the "other endpoints still return empty stubs" paragraph with the real endpoint state from the log: live, empty until a command runs (and which command), or 501 for `/ask`.
- [ ] **Step 4:** Add "What works and what does not". Build one list from the FEATURES.md marks (✅ works, 🟨 partial plus one line on what is missing, ⬜ not built) and one list of the commands the log shows failing. Plain sentences, no hedging.
- [ ] **Step 5:** Verify: `grep -n -i "planned\|stub\|tunihack-ti train" README.md`. Every hit must be a *planned* marker or note the log justifies, or the `/ask` line. Also check that every relative link in the README resolves (`ls` each path).
- [ ] **Step 6:** Commit with `git commit -m "docs(readme): describe what is built and how to run it"`.

### Task 3: Sync the disclosure tables

**Files:**
- Modify: `README.md`, section "External models, APIs and datasets"
- Modify: `docs/DISCLOSURE.md`, *First used* column

- [ ] **Step 1:** Compare the rows: every row of DISCLOSURE's "Data sources and APIs" and "Models and external AI services" tables must appear in the README table under the same name. Add a Claude Code row (an external AI model used to write code) to the README table, labelled "Development tool".
- [ ] **Step 2:** If F4 is merged, set *First used* for "scikit-learn, LightGBM, XGBoost, SHAP" to the merge date. The Claude API stays "Not yet" until F10 lands.
- [ ] **Step 3:** Verify that every row name in both DISCLOSURE tables appears in the README, for example `diff <(grep -oP '^\| \K[^|]+' docs/DISCLOSURE.md | sort) …` for those two tables, or check by eye. Expected: no gaps.
- [ ] **Step 4:** Commit with `git commit -m "docs(disclosure): align readme table with disclosure"`. Open the PR: title `docs(readme): refresh readme to match what is built`, body `Closes #52` plus a summary of the run log (commands that worked and timings).
