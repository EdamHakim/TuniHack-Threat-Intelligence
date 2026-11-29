# AGENTS.md

Guidance for AI coding agents working in this repo.

## Project

TuniHack 12.0 (OSSEC, ENSI), **Threat Intelligence track**. One working AI prototype, built in 24 hours.
Hard deadline: **29 Nov 2026, 10:00**, for the repo, a demo video of at most 3:00, and the written report. **Feature freeze: 29 Nov, 06:00.** After the freeze, only fixes go in.

The prototype ranks new CVEs by how likely they are to be confirmed exploited (added to CISA KEV) within 90 days. It weights them by the product families a reader cares about and explains every rank. It also links items into threat stories and raises burst alarms for emerging trends. The **Time Machine** replays past days using only the data that existed on each day.

Read these before changing anything; they are the source of truth:

- [docs/DESIGN.md](docs/DESIGN.md): the key decisions and why.
- [docs/FEATURES.md](docs/FEATURES.md): feature IDs (F1–F20, E1, E2, S1, S2), areas, priorities and status.
- [README.md](README.md): purpose, how to run, and the disclosure summary.

If this file and DESIGN.md disagree, DESIGN.md wins. Fix this file.

## Stay inside the TI track (hard rule)

Do not build features that belong to another track:

| Track | Owns | So we never |
|---|---|---|
| Detection | recognising a threat as it appears (phishing, fake content, intrusion) | classify an individual message, URL, file or domain as malicious |
| Smart Auditing | inspecting a system, code or AI model for its own flaws and proposing fixes | read or scan anyone's code, config or dependency files; ask for software versions or internet-exposed systems; give remediation steps |
| Protection | guarding an asset during an attack | block, filter or enforce anything |
| Response & Recovery | handling confirmed incidents | triage incidents or reconstruct events |

Test each feature by asking: "Is this anticipating or prioritising threats from outside signals?" If not, it is out of scope. The reader's profile is a ticked list of product families. It may filter and re-weight the ranking, but it must never turn into an audit.

## Competition rules that constrain the code

- **Defensive only.** Never download, store or show exploit code, and never scan systems we don't own. Proof-of-concept repos are metadata only: URL, `created_at`, fork flag.
- **Public, open or synthetic data only.** No personal data anywhere. Label synthetic data as synthetic.
- **Evidence is mandatory**, and every number in the report or video comes from code (`make evidence`). Never hand-edit results.
- **Disclose everything.** Every external model, API and dataset goes in `docs/DISCLOSURE.md` and the README table as soon as it is used.

## Point-in-time rule (the one that holds everything together)

Every query, feature, link, trend and score takes an `as_of` date D. It may only use rows whose `first_seen` is on or before D. "Today" is just `as_of = today`. One leak destroys the evidence, so:

- **KEV is the label, never a feature.** Never use SSVC `exploitation` either, because it is partly derived from KEV.
- Never use **NVD-enriched CPE or CVSS** as features or for matching; NVD added them weeks after publication. Use what existed at publication instead: the CNA-provided `affected`, CWE and CVSS from CVE.org `cvelistV5`. Current NVD CVSS is allowed **only** for the CVSS baseline.
- From `cvelistV5`, read the **`cna` container only**. Never read `adp` containers: CISA-ADP carries SSVC `Exploitation` and a KEV entry.
- A CNA can edit its record after publication. Use the record as of D when history is available; otherwise report how many records changed.
- Never use **PoC stars**: the index only has today's count, which grows after exploitation news. Use the PoC count and `created_at`.
- Use **EPSS as of D**, from the historical files, never today's scores. EPSS v4 replaced v3 on 17 Mar 2025; keep the model version as a feature.
- SSVC coverage starts around May 2024. Keep "missing" as an explicit value; never impute it.
- **SSVC is not a model feature for now.** The store dates each SSVC row by its latest assessment, and CISA re-assesses a CVE when it adds it to KEV: 96% of KEV CVEs have their SSVC row dated on or after the KEV addition. So "SSVC missing" stands in for the label. It may come back only with the first assessment date and a passing missing-data check.
- Beyond `first_seen ≤ D`, every source whose stored date can be a later revision (advisories, SSVC) gets a **missing-data check**: the share of KEV CVEs whose row was public before their KEV date but is stored with a date on or after it. Such a source leaks through its absence. A true first date (PoC `created_at`, EPSS score date) is not a leak, even when it falls after KEV.
- Compute the **vendor/product KEV count** only from KEV entries added before D.
- Rows that fit the final model must have D ≤ 2025-04-01, so their 90-day labels are known before the test window opens.
- Every new feature gets a leakage test under `tests/`.

## Frozen decisions (do not change)

Do not change these after anyone has looked at test-window KEV entries:

- the preset profiles and their criticality tags in `config/profiles.yaml`;
- the time split: train up to 2024-12-31, validate 2025-01-01 → 2025-06-30, **test 2025-07-01 → 2026-06-30**;
- **K = 20** everywhere: metrics, lead time, false negatives and the Time Machine counter;
- the label: positive on D when D < KEV `dateAdded` ≤ D + 90; CVEs already in KEV on D are left out of the pool;
- the metrics (precision@20 over all days, recall@20 over days with at least one positive, lead time, AUC-PR), reported with the oracle ceiling and week-block bootstrap intervals, and the success bar;
- model selection on the validation window only; the test window is scored once, by the chosen model.

The baselines are **sort by CVSS** and **sort by EPSS as of D**. The profile illustrations also show EPSS × asset relevance. The headline metric is the global, CVE-level ranking with no profile.

## Output rules (UI, API and LLM)

- Say "threats to products like yours", never "you are vulnerable". Say "priority" or "threat to watch", never "threat detected".
- **Source and date on every fact** ("EPSS 0.42 · FIRST · 12 Mar 2025"). Show missing data as "unknown", never fill it in.
- Reason codes are the top SHAP factors from the model. The backend returns factor codes and values, and the frontend renders them from templates.
- The **LLM never ranks**. The assistant (F10) receives only the current ranked-list JSON and must cite story IDs. Uncited answers are replaced by a fallback message. It says "I don't know from the available data" rather than guessing, and never writes "what happens if I don't patch" scenarios. If no LLM key is set, the panel is hidden and nothing else breaks.
- **Bilingual UI**: no hard-coded strings. All text lives in `web/src/i18n/en.json` and `fr.json`. Source texts (CVE descriptions, advisories) stay in their original language.

## Stack and layout

| Layer | Choice |
|---|---|
| Python | 3.12, `uv`, ruff, basedpyright, pytest |
| Storage | DuckDB, plus a Parquet snapshot in `data/snapshot/`. All storage access goes through one data-access module; never call DuckDB from other modules. Postgres for user data later, when there are multiple users |
| ML | several models compared on the validation window (at least logistic regression, LightGBM, XGBoost, random forest); shap for reasons; scikit-learn (sentence-transformers only for stretch S1) |
| Backend | FastAPI + pydantic; settings in a pydantic `BaseSettings` reading `config/settings.yaml` |
| HTTP | httpx, with retry and backoff on 429/5xx |
| Matching | rapidfuzz (fuzzy product-name fallback) |
| Frontend | React + Vite + TypeScript in `web/`, styled with Tailwind CSS v4; react-force-graph. Vite, not Next.js (decided; reasons in DESIGN.md §3) |

```
src/tunihack_ti/{ingest,correlate,model,rank,trends,evaluate,api,store}/   store = the only module that touches the database
config/          settings.yaml, profiles.yaml (frozen presets)
data/snapshot/   frozen public data for the demo and evaluation
eval/            generated evidence (written by src/tunihack_ti/evaluate)
web/             React frontend
tests/<area>/    tests per area, plus leakage tests and acceptance cases
docs/            design, features, disclosure, report sources
```

The API contract is in DESIGN.md §5. Don't change endpoint shapes without telling the frontend owner.

Checks to run before every commit, once the skeleton exists:

```bash
uv run ruff check . && uv run ruff format --check .
uv run basedpyright
uv run pytest
```

`make check` runs the same commands. Every `make` target must also work as a plain `uv run …` command, for teammates without `make`.

## Required tests

- Leakage tests for every point-in-time feature.
- The **four acceptance cases** (FEATURES.md E2), run against a preset profile with real CVEs:
  1. An exploited CVE in a product the profile uses ranks in the top 20.
  2. A CVE in a product the profile doesn't use ranks low, with the reason "not in your products".
  3. A CVSS ≥ 9 CVE with no exploitation signal ranks below case 1.
  4. An important CVE with a moderate CVSS still ranks in the top 20, with its reasons.

  These add to the held-out evaluation; they never replace it.

## Data and network

- Sources: NVD API 2.0, CVE.org `cvelistV5`, CISA KEV, CISA Vulnrichment, FIRST EPSS history, PoC-in-GitHub (metadata only), CERT-FR, ANCS/tunCERT.
- The venue Wi-Fi is unreliable and NVD is rate-limited, so pull everything early. The demo and evaluation run **offline from `data/snapshot/`**. Commit the snapshot, or a script that fetches it. Never commit raw API pulls or the DuckDB file.
- Never commit secrets. API keys go in `.env`, which is git-ignored.

## Bookkeeping

- When a feature lands, update its status in `docs/FEATURES.md` (⬜ 🟨 ✅ ❌).
- Work is tracked as GitHub issues, created from FEATURES.md by `uv run python scripts/issues.py --apply` (dry run without the flag); priority and area labels mirror FEATURES.md; the title starts with the area only, e.g. `[AI] F4: ...` (priority is a label, never title text). Issues carry no owner: assign yourself to the issue you take on.
- Remove a *planned* marker from the README only after actually running that command.
- Build the smallest thing that works end to end first. Must features before Should; Stretch only after 04:00 on 29 Nov.

## Commits

- Conventional Commits: `<type>(<scope>): <description>`, in the imperative, lowercase, with no final period and at most 72 characters. Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
- No AI co-author trailers and no "Generated with" lines.
