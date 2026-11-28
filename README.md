# TuniHack Threat Intelligence prototype — warns you before CISA does

**TuniHack 12.0 · Threat Intelligence track** · Theme: *Smart Threats, Smarter Defense*

> **Status: in progress (28 Nov 2026).** The design is done; the code is being built. Sections marked *planned* describe what the prototype will do and will be updated as features land. We report what works and what does not.

## The problem

Every day, 100+ new vulnerabilities (CVEs), advisories and exploit releases are published. Only a few will be exploited in the coming weeks, and more and more of them hit AI tooling (LLM servers, agent frameworks, model hubs). The IT lead of a Tunisian SME has no security team and no budget for commercial tools. Sorting by severity (CVSS) gives them dozens of "critical" items and no way to choose.

## What the prototype does

The prototype turns the daily flood into a **short, ranked, explained list of what to address first**:

1. **Collect** public feeds: NVD, CVE.org, CISA KEV, CISA Vulnrichment, FIRST EPSS, public proof-of-concept metadata, CERT-FR and ANCS/tunCERT advisories.
2. **Correlate** related items into *threat stories* (same CVE, same product family).
3. **Prioritise** with a machine-learning model that predicts which CVEs will be confirmed exploited (added to CISA KEV) within 90 days, weighted by the product families the user cares about. Every rank shows its top 3 reasons.
4. **Spot emerging trends** with burst detection per product family (CUSUM / EWMA).

**The Time Machine.** Drag a date slider into the past: the prototype rebuilds the world using only data that existed that day, ranks it, then plays forward to the day CISA confirmed exploitation. The counter shows how many days ahead we flagged it. The demo is our held-out evaluation, made visible.

Full feature list: [docs/FEATURES.md](docs/FEATURES.md). Full design: [docs/DESIGN.md](docs/DESIGN.md).

## Who it is for

The IT lead of a Tunisian SME (one person, no SOC) who must decide what to patch this week. Secondary: a CERT analyst watching a sector.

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
- **Acceptance cases:** four fixed real-CVE cases run as tests (listed in `docs/FEATURES.md` E2). They add to the held-out evaluation, never replace it.

The median lead time is N days, where N is the unknown the evaluation will measure. The preset profiles are frozen in `config/profiles.yaml` in the same commit.

## Track boundary

The prototype stays inside Threat Intelligence. It does **not** decide whether a message, URL or file is malicious (Detection), inspect anyone's code, files or configs (Smart Auditing), block anything (Protection), or triage incidents (Response). It never downloads or shows exploit code: proof-of-concept data is metadata only. It uses public data only and no personal data.

## How to run

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 20+.

```bash
# backend
uv sync
uv run tunihack-ti ingest --snapshot data/snapshot   # planned: load the frozen public-data snapshot
uv run tunihack-ti train                              # planned: train the model on the training window
uv run uvicorn tunihack_ti.api.main:app --reload      # API on http://localhost:8000 (docs at /docs)

# checks (same as `make check`)
uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest

# evidence (metrics, misses, external tools list)
make evidence                                         # planned

# frontend
cd web && npm install && npm run dev                  # UI on http://localhost:5173
```

The API endpoints return empty stubs until the data features land. The demo runs offline from the snapshot, so no live API calls are needed.

## Repository layout

```
src/tunihack_ti/  settings, profiles; ingest, correlate, model, rank, trends, api, store
                  (store is the only module that touches the database)
config/           settings.yaml, profiles.yaml (frozen presets)
data/snapshot/    frozen public data used by the demo and evaluation
eval/             evaluation scripts and generated evidence
web/              React + Vite frontend (English / French)
tests/            tests per area
docs/             design, features, disclosure, plans
```

## External models, APIs and datasets

Kept up to date from hour one, as the rules require. Full list, with licences and first-use dates, in [docs/DISCLOSURE.md](docs/DISCLOSURE.md).

| Name | Type | Use |
|---|---|---|
| NVD CVE API 2.0 | Public API / dataset | CVE descriptions, references, CVSS (baseline only) |
| CVE.org `cvelistV5` | Public dataset | CNA-provided affected products, CWE, CVSS as published |
| CISA KEV catalog | Public dataset | Label: CVEs confirmed exploited and the date added |
| CISA Vulnrichment (SSVC) | Public dataset | `automatable` and `technical impact` features |
| FIRST EPSS (daily history) | Public API / dataset | Feature and baseline |
| PoC-in-GitHub index | Public dataset | Proof-of-concept metadata only (no code) |
| CERT-FR advisories | Public feed | Correlation and trend signals (French) |
| ANCS / tunCERT alerts | Public feed | Local Tunisian signals (French / Arabic) |
| scikit-learn, LightGBM, XGBoost, SHAP | Open-source libraries | Candidate models and reason codes |
| Claude API (swappable) | External LLM API | Grounded Q&A panel only; it never ranks |

## What we built vs reused

- **Reused:** public datasets above, open-source ML libraries, an external LLM for the Q&A panel.
- **Built by us:** the point-in-time data store, the exploitation model and its features, correlation into threat stories, burst detection, the ranking and reason codes, the Time Machine, the Live Threat Map, the bilingual UI, and the evaluation pipeline.

## Limitations (summary)

- A low rank is not "safe": the prototype supports a human decision and lists its own misses.
- CISA KEV is US-centric and incomplete; some real threats never reach it.
- The newest CVEs are "not yet" exploited rather than "never" (right-censoring).
- Matching is by product family, so the prototype says "threats to products like yours", never "you are vulnerable".

## Team

TuniHack 12.0 team, four members (2 ML, 1 backend, 1 frontend).
