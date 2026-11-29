# RASSAD — AI-powered threat intelligence that warns you before CISA does

**TuniHack 12.0 · Threat Intelligence track** · Theme: *Smart Threats, Smarter Defense*

> **Status (29 Nov 2026): working prototype.** On the held-out test window (Jul 2025 → Jun 2026) it beats sorting by CVSS and by EPSS on precision@20 and catches 60 of 134 later-exploited CVEs; see [Results](#results-on-unseen-data). The data store, ranking, threat stories, trend alarms, Time Machine, Threat Map and bilingual UI run offline from the committed snapshot. The ranking uses the exploitation model (F4) as its likelihood (`rank.likelihood: model`). On a machine without `data/model/scores.parquet` (it is not committed: ~4 h to compute with `make model`), it falls back to EPSS as of each day. The assistant (F10) runs once the local LiteLLM proxy and `LLM_API_KEY` are set up (see [How to run](#how-to-run)). See [What works and what does not](#what-works-and-what-does-not).

## The problem

Every day, 100+ new vulnerabilities (CVEs), advisories and exploit releases are published. Only a few will be exploited in the coming weeks, and more and more of them hit AI tooling (LLM servers, agent frameworks, model hubs). The IT lead of a Tunisian SME has no security team and no budget for commercial tools. Sorting by severity (CVSS) gives them dozens of "critical" items and no way to choose.

**Smart threats.** The hackathon theme is attacks that grow faster and more automated, and AI systems becoming targets themselves. Both show up in this flood. Exploitation is getting faster: some CVEs are confirmed exploited within days of disclosure, and these are exactly the ones our model misses ([docs/EVIDENCE.md](docs/EVIDENCE.md#false-negatives-exploited-cves-we-missed)). AI tooling is a growing share of new CVEs, so the AI-stack view (F11) lets a reader watch only those. Our answer is a trained model that ranks the whole flood every day and explains each rank. We do not claim that the attacks behind these CVEs were AI-generated; the data cannot show that.

**Why Tunisia.** Tunisian SMEs run the same software as everyone else (WordPress, Fortinet VPNs, Odoo) but rarely have a security team. The prototype reads the Tunisian national CERT's bulletins (ANCS/tunCERT) next to the global feeds, ships presets for typical Tunisian organisations, and runs in French and English.

## What the prototype does

The prototype turns the daily flood into a **short, ranked, explained list of what to address first**:

1. **Collect** public feeds: NVD, CVE.org, CISA KEV, CISA Vulnrichment, FIRST EPSS, public proof-of-concept metadata, CERT-FR and ANCS/tunCERT advisories.
2. **Correlate** related items into *threat stories* (one story per CVE, linking its advisories, proofs of concept and KEV entry).
3. **Prioritise** with a machine-learning model (F4; EPSS as of the day stands in until the model's scores are computed) that predicts which CVEs will be confirmed exploited (added to CISA KEV) within 90 days, weighted by the product families the user cares about. Every rank shows its top 3 reasons.
4. **Spot emerging trends** with burst detection per product family (CUSUM / EWMA).

**The Time Machine.** Drag a date slider into the past: the prototype rebuilds the world using only data that existed that day, ranks it, then plays forward to the day CISA confirmed exploitation. The counter shows how many days ahead we flagged it. The demo is our held-out evaluation, made visible.

New to the project? Start with [docs/EXPLAINED.md](docs/EXPLAINED.md), a plain-language walkthrough of everything. Full design: [docs/DESIGN.md](docs/DESIGN.md). Written report: [docs/report/report.pdf](docs/report/report.pdf) (LaTeX source alongside).

## Who it is for

The IT lead of a Tunisian SME (one person, no SOC) who must decide what to patch this week. Secondary: a CERT analyst watching a sector.

## Architecture

> Read it top to bottom: public feeds become rows stamped with the day they became public, every part of the engine answers *as of day D*, and the API serves the result to the web app. **Red** = the label we predict, never an input. **Dashed** = not built yet. The **likelihood** box is the F4 model, or EPSS as of D where its scores are not on the machine. Details: [docs/EXPLAINED.md](docs/EXPLAINED.md#how-it-works-in-detail).

```mermaid
flowchart TB
  subgraph SRC["① public feeds · frozen offline snapshot"]
    CVE["<b>CVE.org</b><br/>CNA record"]
    EPSS["<b>FIRST EPSS</b><br/>daily history"]
    POC["<b>PoC-in-GitHub</b><br/>links only"]
    ADV["<b>CERT-FR</b><br/><b>ANCS</b>"]
    VR["<b>CISA</b><br/>SSVC"]
    KEV["<b>CISA KEV</b><br/>label only"]
    NVD["<b>NVD</b><br/>baseline only"]
  end

  ING["<b>② ingest</b><br/><i>first_seen</i> on each row<br/>refreshed every 3 h"]
  STORE[("<b>③ store</b><br/>DuckDB + Parquet<br/>reads <i>as of day D</i>")]

  subgraph ENG["④ engine · everything as of day D"]
    COR["<b>correlate</b><br/>threat stories"]
    LIK["<b>likelihood</b><br/>EPSS as of D<br/><i>or the F4 model</i>"]
    TR["<b>trends</b><br/>EWMA + CUSUM bursts"]
    RK["<b>rank → top 20</b><br/>likelihood × relevance<br/>× momentum<br/>+ reason codes"]
    PROF[/"profile<br/>product families"/]
    LIK --> RK
    TR -- momentum --> RK
    PROF -- relevance --> RK
  end

  EV[["<b>evaluate</b><br/>graded against KEV<br/>evidence → eval/"]]
  API["<b>⑤ FastAPI</b><br/>/rank · /stories<br/>/trends · /graph<br/>/replay · /evaluation"]

  subgraph WEB["⑥ web · React + Vite · English / French"]
    LIST["Ranked list<br/>+ explanation"]
    TM["Time Machine"]
    MAP["Threat Map"]
    AI["AI-stack · What-if"]
  end

  LLM["assistant<br/>external LLM<br/><i>F10</i>"]

  CVE & EPSS & POC & ADV & VR & KEV & NVD --> ING --> STORE
  STORE --> COR & LIK & TR
  RK --> EV
  COR --> API
  RK --> API
  EV --> API
  API --> LIST & TM & MAP & AI
  API -. "ranked list only" .-> LLM

  classDef feed fill:#e6f4f4,stroke:#0f766e,color:#0b2530
  classDef label fill:#fde8e8,stroke:#b91c1c,color:#3b0a0a
  classDef core fill:#0b2540,stroke:#14b8a6,color:#f0fdfa,stroke-width:2px
  classDef step fill:#ffffff,stroke:#0b2540,color:#0b2540
  classDef todo fill:#f8fafc,stroke:#94a3b8,color:#475569,stroke-dasharray:5 4
  class CVE,EPSS,POC,ADV,VR,NVD feed
  class KEV label
  class ING,STORE,API core
  class COR,TR,RK,LIK,PROF,LIST,TM,MAP,AI,EV step
  class LLM step
  style SRC fill:transparent,stroke:#0f766e
  style ENG fill:transparent,stroke:#14b8a6,stroke-width:2px
  style WEB fill:transparent,stroke:#0f766e
```

| Layer | Technology |
|---|---|
| **Data** | DuckDB (analytics) and a Parquet snapshot, behind one `store` module; Postgres later for user data |
| **Engine** | Python 3.12, uv, rapidfuzz, httpx; scikit-learn, LightGBM, XGBoost, SHAP for F4 |
| **API** | FastAPI + pydantic, settings from `config/settings.yaml` |
| **Web** | React + Vite + TypeScript, Tailwind CSS v4, react-force-graph, English / French |
| **AI** | Exploitation model trained by us (F4); an external LLM only for the grounded assistant and story briefs (F10, F15, F16, F18), never for ranking |
| **Checks** | ruff, basedpyright, pytest (leakage tests and acceptance cases) |

<details>
<summary><b>Daily ranking: from 100+ new CVEs to the 20 to watch</b></summary>

```mermaid
flowchart LR
  P["Pool<br/>CVEs published in the last 30 days,<br/>not in KEV on D"] --> F[Features as of D]
  F --> M["Chosen model<br/>P(KEV within 90 days)"]
  M --> R[Top 3 SHAP reasons]
  M --> X["× profile relevance<br/>× trend bonus"]
  X --> T["Top 20 stories"]
  X --> G[Global watch]
  R --> T
```

| Stage | What happens | Why it matters |
|---|---|---|
| **Pool** | CVEs published in the last 30 days and not yet in KEV on D | the same pool for us and both baselines (CVSS, EPSS) |
| **Features** | only rows with `first_seen ≤ D` | one leak destroys the evidence |
| **Model** | several models compared; the winner is picked on the validation window by precision@20, with monotone constraints where supported | no single bet; more exploit code can only raise a score |
| **Reasons** | top 3 SHAP factors, returned as codes and values; the UI renders them in English or French | reasons come from the model, never invented |
| **Relevance** | matches the profile's product families (internet-facing, internal, dev-only) on the CNA `affected` data, with a fuzzy fallback | "threats to products like yours", never an audit |
| **Trend bonus** | product families and CWEs with a burst alarm | emerging trends move up |
| **Output** | top 20 stories, a global-watch tab, and a contested flag when CVSS, EPSS and our score disagree (F4 model only) | a CVSS 9.8 in software you don't run is visibly ranked low, with its reason |

</details>

<details>
<summary><b>Time Machine: replaying a past day</b></summary>

```mermaid
sequenceDiagram
  actor U as IT lead
  participant W as Web
  participant A as FastAPI
  participant S as store (snapshot, as of D)

  U->>W: drag the slider to day D, press play
  W->>A: GET /rank?as_of=D&k=20
  A->>S: read the ranking for D
  S-->>A: top 20 + reasons, built from data up to D
  A-->>W: ranked list
  W->>A: GET /replay/events (whole test window, once per profile)
  A-->>W: KEV additions and earlier top-20 flags
  Note over W: a CVE from an earlier top 20 enters KEV
  W-->>U: banner "We flagged this N days before CISA"
```

Rankings are computed on demand from the snapshot for the requested day and cached per API worker; the KEV events the Time Machine plays are precomputed by `evaluate.replay` into `eval/`, so playback runs offline.

</details>

<details>
<summary><b>Assistant: grounded or silent</b></summary>

```mermaid
flowchart LR
  Q[Question, EN or FR] --> L["External LLM<br/>input: current ranked-list JSON only"]
  L --> C{"Cites story IDs<br/>that exist in the list?"}
  C -- yes --> A[Answer with citations]
  C -- no --> FB["Fallback:<br/>I don't know from the available data"]
  K{LLM key set?} -- no --> H[Panel hidden, rest of the app unchanged]
```

</details>

## Our objective (pre-registered)

Fixed and committed before anyone sees test results (the commit timestamp is the proof):

- **Time split:** train up to 2024-12-31, validate 2025-01-01 → 2025-06-30, test 2025-07-01 → 2026-06-30.
- **Label:** a CVE is positive on day D when it enters KEV within the 90 days after D.
- **Daily ranking:** CVEs published in the last 30 days, not yet in KEV, global (no profile). This is the headline number.
- **K = 20** everywhere.
- **Metrics:** precision@20, recall@20, median lead time before KEV, AUC-PR, plus false positives and false negatives with at least two misses explained.
- **Baselines:** sort by CVSS; sort by EPSS as of D.
- **Model selection:** on validation only, by precision@20.
- **Success bar:** beat both baselines on precision@20, confirmed by the team on 28 Nov. We report the real numbers, whatever they are.
- **Evidence:** `make evidence` regenerates every number from code. Nothing is typed by hand.
- **Acceptance cases:** four fixed real-CVE cases run as tests (`tests/acceptance/test_acceptance_cases.py`). They add to the held-out evaluation, never replace it.

The median lead time is N days, where N is the unknown the evaluation will measure. The preset profiles are frozen in `config/profiles.yaml` in the same commit.

## Results on unseen data

Test window 2025-07-01 → 2026-06-30, scored once with the F4 model. From `eval/evidence-test.md`, written by `make evidence`:

| Ranking | precision@20 [95% CI] | recall@20 [95% CI] | AUC-PR | median lead (days) | positives flagged |
|---|---|---|---|---|---|
| **prototype (F4 model)** | **0.039** [0.031, 0.049] | **0.183** [0.141, 0.233] | **0.015** | 8.0 | **60 / 134** |
| sort by EPSS | 0.029 [0.020, 0.041] | 0.141 [0.095, 0.190] | 0.012 | 13.0 | 21 / 134 |
| sort by CVSS | 0.024 [0.013, 0.036] | 0.070 [0.043, 0.101] | 0.007 | 21.0 | 10 / 134 |
| oracle ceiling | 0.245 | 1.000 | 1.000 | — | — |

The success bar is met. The weak points: absolute precision is low (fewer than one real hit per top 20 on an average day), the CI overlaps EPSS, and our median lead time is the shortest of the three. [docs/EVIDENCE.md](docs/EVIDENCE.md) explains the method, the false positives, and four exploited CVEs the model missed, with the reasons.

## Track boundary

The prototype stays inside Threat Intelligence. It does **not** decide whether a message, URL or file is malicious (Detection), inspect anyone's code, files or configs (Smart Auditing), block anything (Protection), or triage incidents (Response). It never downloads or shows exploit code: proof-of-concept data is metadata only. It uses public data only and no personal data.

## How to run

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 20+. `make` is optional: every target has its `uv run` form below. On Windows, run the `&&` chains in Git Bash or PowerShell 7.

> **On a fresh clone the ranking uses EPSS, not the model.** The model's scores (`data/model/scores.parquet`, 142 MB) are over GitHub's file limit, so they are not committed. Without them the app runs and ranks by EPSS as of each day, with EPSS-based reasons. The demo video uses the model's scores; `make model` rebuilds them in ~4 h.

A fresh clone already contains the frozen public data in `data/snapshot/` (about 47 MB), so the demo and the evaluation run with no data download (`uv sync` and `npm install` still fetch packages). We checked every command below from a fresh clone on 28 Nov 2026, apart from the two `ingest` commands, which need the network, and the model and final evidence runs, which ran on 29 Nov.

```bash
# backend
uv sync
uv run uvicorn tunihack_ti.api.main:app --reload      # API on http://localhost:8000 (docs at /docs); loads the snapshot first, ready in ~10-30 s

# frontend (second terminal; proxies /api to port 8000)
cd web && npm install && npm run dev                  # UI on http://localhost:5173

# checks (same as `make check`)
uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest

# evidence: precision@20, recall@20, lead time, AUC-PR vs CVSS/EPSS, misses → eval/
uv run python -m tunihack_ti.evaluate --window validate   # validation window, ~1.5 min (same as `make evidence-validate`); fills /evaluation
uv run python -m tunihack_ti.evaluate.replay          # Time Machine events → eval/replay-test.json, ~20 min (same as `make replay`); fills /replay/events
make evidence                                         # final run, done on 29 Nov: scored the test window once with the F4 model;
                                                      # now refused while eval/evidence-test.json exists
                                                      # = uv run python -m tunihack_ti.evaluate.replay && uv run python -m tunihack_ti.evaluate --window validate --window test

# exploitation model (F4)
uv run python -m tunihack_ti.model                    # fit, select on validation, refit, write data/model/scores.parquet; ~4 h on the full snapshot (same as `make model`)
uv run python -m tunihack_ti.model score              # score only the days added since the last run
uv run python -m tunihack_ti.model select             # re-run only the validation comparison; keeps the model and scores (same as `make select`)

# rebuild or refresh the data (network; not needed for the demo)
uv run python -m tunihack_ti.ingest                  # rebuild data/snapshot/ from CVE.org, KEV, EPSS, PoC-in-GitHub, Vulnrichment, NVD CVSS, CERT-FR, ANCS; ~3 GB download, resumable (same as `make ingest`)
uv run python -m tunihack_ti.ingest --update         # add new rows on top of the snapshot (same as `make update`)
```

The assistant (F10) talks to a local [LiteLLM](https://docs.litellm.ai/) proxy, so you pick the provider and type its key in one git-ignored file:

1. `cp config/litellm.example.yaml config/litellm.yaml`, then set `model` (default `azure/gpt-5-mini`, an Azure AI Foundry deployment; or `openai/...`, `anthropic/...`, `gemini/...`), the provider's `api_key` (plus `api_base` and `api_version` for Azure), and a `master_key` of your choice.
2. Put that same master key in `.env` as `LLM_API_KEY`.
3. Start the proxy with `make llm-proxy` (or `uv run --group proxy litellm --config config/litellm.yaml --host 127.0.0.1 --port 4000`; on Windows set `PYTHONUTF8=1` first), then restart the API. `GET /ask/status` should report it enabled.

To call a provider directly instead, delete `api_base` in `config/settings.yaml` and set `model` to the provider's model string, with the provider key as `LLM_API_KEY`. Without a key, `GET /ask/status` reports it disabled, the panel is hidden and `POST /ask` answers 503; nothing else depends on it. Answers that cite no story, or a story outside the list on screen, come back with `grounded: false` and the panel shows "I don't know from the available data".

### Fresh data

A GitHub Actions job runs `ingest --update` every 3 hours. It only adds rows, so every row keeps the version first seen, and it force-pushes the result to the `data/daily-snapshot` branch. Each run's summary is in the Actions tab and in `data/snapshot/RUN.md` on that branch. To use the freshest snapshot locally:

```bash
git fetch origin data/daily-snapshot
git checkout origin/data/daily-snapshot -- data/snapshot
git restore --source=HEAD --staged --worktree data/snapshot   # back to the committed snapshot
```

Every endpoint in the DESIGN §5 contract serves real data from the snapshot: `/profiles`, `/families`, `/rank` (global, per profile, or `baseline=cvss`), `/stories/{id}`, `/trends` and `/graph`; the last four require `as_of`. Profiles added with `POST /profiles` live in memory and are lost on restart. `/evaluation` and `/replay/events` read the files that the evidence and replay commands write to `eval/`, and stay empty until those commands have run (never synthetic). `/ask` answers from the ranked list for the given profile and day (F10). The demo runs offline from the snapshot, so no live API calls are needed.

## What works and what does not

Status as of 29 Nov 2026.

**Works:** company profiles and presets, with a first-visit setup kept in the browser (F1); the point-in-time data store and 3-hourly refresh (F2); emerging-trend alarms with a backtest (F7); the four acceptance cases as tests (E2); the Live Threat Map (F9); English / French UI (F10b); the AI-stack view (F11); What-if profile edits (F12); the mascot (F14).

**Partly works:**
- **Threat stories (F3):** one story per CVE, with its CERT-FR, ANCS, PoC and KEV timeline. Stories are not grouped by product family.
- **Ranking (F5)** and **explanation panel (F6):** real CVEs, relevance and trend bonus, with source and date on every fact. With the model's scores present, the reasons are the model's SHAP factors and the contested flag is set; on the EPSS fallback they are EPSS as of the day, the matched product families (or "not in your products") and the AI-stack tag.
- **Time Machine (F8):** slider, CVSS side-by-side, KEV banner and misses list (CVE and KEV date; the "why" is not shown yet). Before `evaluate.replay` has run, the misses list reads "No misses so far". It replays the model's ranking. Its events need `evaluate.replay` to have run.
- **Assistant (F10):** grounded Q&A over the ranked list on screen, in English or French, with citation checks; it also answers accuracy/misses questions from the evaluation evidence (F18), quoting only numbers it was shown; run against the live Azure OpenAI API, and covered by tests with a stubbed LLM.
- **Story brief (F15):** a "Write AI summary" button in the story panel; 2–3 sentences from that story's CVE description and advisory titles dated on or before the day, each citing its source and date, saved to `data/briefs/` so a written brief is served offline. Run against the live Azure OpenAI API, and covered by tests with a stubbed LLM.
- **Evidence (E1):** the validation-window evidence and burst backtest regenerate from code; the test window was scored once, on 29 Nov 2026, with the F4 model (`eval/evidence-test.md`; a rerun is refused while `eval/evidence-test.json` exists, so `make evidence` now refuses by design and validation numbers regenerate with `make evidence-validate`).

**Exploitation model (F4):** random forest, validation precision@20 0.052 against EPSS 0.039 (`eval/model_selection.json`). It needs `data/model/scores.parquet` from `make model`; without it the ranking falls back to EPSS.

**Does not work yet:** the morning briefing (F17) and profile from a sentence (F19); the Tunisian scam-trend panel (F13); meaning-based links (S1); ATT&CK mapping (S2); reading advisories without a CVE ID (F20).

## Repository layout

```
src/tunihack_ti/  settings, profiles; ingest, correlate, model, rank, trends, evaluate, api, store
                  (store is the only module that touches the database)
config/           settings.yaml, profiles.yaml (frozen presets)
data/snapshot/    frozen public data used by the demo and evaluation
eval/             generated evidence (written by tunihack_ti.evaluate)
web/              React + Vite frontend (English / French)
tests/            tests per area
docs/             design, features, disclosure, plans
```

## External models, APIs and datasets

Kept up to date from hour one, as the rules require. Full list, with licences and first-use dates, in [docs/DISCLOSURE.md](docs/DISCLOSURE.md).

| Name | Type | Use |
|---|---|---|
| NVD CVE JSON 2.0 yearly feeds | Public dataset | CVSS for the CVSS baseline only |
| CVE.org `cvelistV5` | Public dataset | CNA-provided affected products, CWE, CVSS as published |
| CISA KEV catalog | Public dataset | Label: CVEs confirmed exploited and the date added |
| CISA Vulnrichment (SSVC) | Public dataset | Missing-data check only; not a model feature (its dates leak the label) |
| FIRST EPSS (daily history) | Public API / dataset | Model feature and baseline; also the default likelihood |
| PoC-in-GitHub index | Public dataset | Proof-of-concept metadata only (no code) |
| CERT-FR advisories and alerts | Public API | Correlation and trend signals (French) |
| ANCS / tunCERT vulnerability bulletins | Public web pages | Local Tunisian signals (French / Arabic) |
| scikit-learn, LightGBM, XGBoost, SHAP | Open-source libraries | Candidate models and reason codes (F4) |
| Azure OpenAI (Azure AI Foundry) via a local LiteLLM proxy (swappable) | External LLM API | Grounded assistant and story briefs only; it never ranks |
| Claude Code (Anthropic) | Development tool (AI coding assistant) | Helped write code, tests and docs, all reviewed by the team |

## What we built vs reused

- **Reused:** public datasets above, open-source ML libraries, an external LLM for the assistant and story briefs.
- **Built by us:** the point-in-time data store, the exploitation model and its features (F4), correlation into threat stories, burst detection, the ranking and reason codes, the Time Machine, the Live Threat Map, the bilingual UI, and the evaluation pipeline.

## Limitations and responsible AI

**Limitations and failure cases**
- A low rank is not "safe". The model misses CVEs that are exploited at or right after disclosure, before public signals build up; [docs/EVIDENCE.md](docs/EVIDENCE.md#false-negatives-exploited-cves-we-missed) walks through four of them. The prototype supports a human decision and lists its own misses.
- Precision is low in absolute terms, and the model flags exploited CVEs later than EPSS does (median 8 days before KEV, against 13).
- CISA KEV is US-centric and incomplete; some real threats never reach it, so some of our "false positives" may be real.
- The newest CVEs are "not yet" exploited rather than "never" (right-censoring).
- CNA records can be edited after publication, and we use the record in the snapshot, not the one on day D. We report how many were edited (`eval/evidence-test.md`) but did not measure the effect.
- The model's scores (`data/model/scores.parquet`, 142 MB) are too large for GitHub. Without them the ranking falls back to EPSS as of each day until `make model` rebuilds them.

**Privacy**
- Public data only, no personal data. The reader's profile is a ticked list of product families, kept in their browser; there is no login or account.
- The LLM only sees public data: the ranked list on screen, the evaluation evidence, or one story's CVE description and advisory titles. It never receives anything about the reader beyond their question.

**Fairness**
- KEV records what CISA confirms, mostly for widely used Western products. The model learns from it, and one feature counts a vendor's earlier KEV entries, so vendors with past KEV entries can rank higher. Local or niche vendors, including Tunisian ones, are likely under-ranked; we have not measured by how much. The ANCS/tunCERT feed adds local signal but does not fix the label.
- Missing data (no EPSS yet, no CWE) is shown as "unknown", never filled in.
- The UI is in French and English only. There is no Arabic or Tunisian-dialect interface yet; ANCS bulletins in Arabic are read as they are.

**Risk of false accusations**
- Matching is by product family, so the prototype says "threats to products like yours", never "you are vulnerable", and "priority", never "threat detected".
- Every rank shows its top 3 reasons, each with its source and date. A rank is a prediction about a CVE, not a claim about a vendor or an organisation.
- The LLM never ranks. Its answers must cite story IDs from the list on screen; uncited answers are replaced by "I don't know from the available data".

## Path to real-world use

The prototype already runs like a small service: a GitHub Actions job refreshes the public feeds every 3 hours, and the app runs offline from the resulting snapshot. To put it in front of real users:

- **Who hosts it.** A national or sector CERT (for example tunCERT/ANCS) runs one instance and offers the ranked list to the SMEs it serves; a larger company can run its own.
- **Packaging.** Containers with multi-stage builds, the LLM key as a mounted secret, and the model retrained on a schedule as KEV grows.
- **Many users.** Profiles move from the browser to Postgres behind the existing `store` module, with login. Today a profile is a list of product families kept in the reader's browser, so nothing personal is stored on our side.
- **Cost.** All data sources are public and free. The only paid part is the optional LLM, and the app works without it.

## Future work

- **Lead time:** flag exploited CVEs earlier; today the model's median lead before KEV (8 days) is shorter than EPSS's (13).
- **Faster signals** for CVEs exploited at disclosure: vendor "exploited in the wild" notes and advisories without a CVE ID (F20).
- **CNA record history,** so features use the record as it was on day D, and a measure of how much the current approach leaks.
- **Fairness check:** measure how vendors without past KEV entries are ranked, and add local exploitation signals beyond KEV.
- **Arabic and Tunisian-dialect UI,** a Tunisian scam-trend panel (F13) and a daily briefing (F17).
- **Meaning-based links between stories** (S1) and MITRE ATT&CK techniques per story (S2).

## Team Overclock

-   **Edam Hakim**
-   **Yessine Hakim**
-   **Moez Touil**
-   **Hamza Zighni**
