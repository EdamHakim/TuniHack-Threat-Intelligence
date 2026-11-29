# RASSAD — warns you before CISA does

Design doc · TuniHack 12.0, Threat Intelligence track · 28 Nov 2026
Status: in force. Decisions changed while building are marked **Decided (date)** in place.

This doc keeps only the decisions that shape the project. Details (weights, thresholds, feature lists, exact linking rules) are worked out while building and recorded in the code, tests and `AGENTS.md`. The earlier, longer version is in git history.

## 1. Problem and promise

- **Threat:** 100+ new CVEs, advisories and exploit releases a day. Only a few will be exploited in the coming weeks, and more and more hit AI tooling.
- **User:** the IT lead of a Tunisian SME: one person, no security team, no budget for commercial tools. Sorting by CVSS gives them dozens of "critical" items and no way to choose.
- **Promise:** a short, ranked, explained list of the threats to address first, for the products they use, plus emerging trends.

## 2. Scope

- **Track boundary (hard rule):** we collect outside signals, link them, rank them and spot trends. We never judge whether one message, URL or file is malicious (Detection), inspect anyone's code, configs or versions (Smart Auditing), block anything (Protection), triage incidents (Response), or give remediation steps.
- **Out of scope:** lookalike-domain monitoring, real-time streaming, asset discovery, multi-user accounts.
- **Never:** exploit code (PoC repos are metadata only), personal data, "you are vulnerable" or "threat detected" wording, "what if I don't patch" scenarios, a claim without its source and date.

## 3. Key decisions

1. **What we rank:** new CVEs, by how likely they are to be added to CISA KEV within 90 days, weighted by the product families the reader picks. Every rank shows its top 3 reasons.
2. **Profile:** a ticked list of product families with a criticality tag (internet-facing, internal, dev-only). It filters and re-weights the ranking, nothing more. Three frozen presets ship with the demo, in `config/profiles.yaml`:
   - *Tunisian e-commerce SME:* WordPress, WooCommerce, PHP, MySQL, Nginx, Fortinet VPN, Windows Server.
   - *AI startup:* Ollama, vLLM, LangChain, Langflow, ComfyUI.
   - *Accounting office:* Microsoft Exchange Server, Windows Server, Progress MOVEit Transfer, Citrix NetScaler ADC, Palo Alto PAN-OS.
   They are frozen before anyone looks at test-window KEV entries.
3. **Data:** public sources only: NVD, CVE.org `cvelistV5`, CISA KEV, CISA Vulnrichment, FIRST EPSS history, PoC-in-GitHub (metadata only), CERT-FR, ANCS/tunCERT. Pulled early into a snapshot, so the demo and evaluation run offline.
4. **Point-in-time rule:** every query takes a date D and uses only data that existed on D. One leak destroys the evidence. The rules that follow from it (KEV never a feature, no NVD enrichment, `cna` container only, no PoC stars, EPSS as of D…) are listed in `AGENTS.md` and each gets a leakage test.
5. **Model:** compare several models instead of betting on one: at least logistic regression, LightGBM, XGBoost and a random forest. Pick the winner on the validation window only; the test window is used once, by the chosen model. Reasons come from SHAP on the chosen model, so they come from the model itself, never invented. Monotone constraints where a model supports them.
6. **Threat stories:** items that share a CVE ID (CVE, advisory, PoC, KEV) are linked into one story with a source timeline. **Decided (28 Nov):** one story per CVE (story ID = CVE ID); no product-family grouping. Chaining CVEs through shared advisories was rejected: CERT-FR bulletins list about 45 CVEs on average, so stories merged into unstable blobs.
7. **Trends:** burst detection (CUSUM / EWMA) on daily counts per product family and CWE, backtested against KEV.
8. **Time Machine (the wow):** a date slider over the test window replays each day from the data of that day, and a banner shows "flagged N days before CISA". The Live Threat Map is the second view of the same data.
9. **Assistant:** the LLM never ranks. It sees only the ranked list, must cite story IDs, says "I don't know from the available data" otherwise, and is hidden when no key is set.
10. **Languages:** the UI is English and French with a toggle; pitch, video and report in English. Source texts stay in their own language.
11. **Stack:** Python 3.12 with uv, FastAPI, DuckDB (an embedded SQL database stored in one file, good at fast queries over big tables) plus a Parquet snapshot; React with Vite, styled with Tailwind CSS v4. Vite, not Next.js: the app is one interactive page with no need for server rendering, FastAPI is already the backend, and Vite builds static files that scale on any host.
12. **Scalability:** **Decided (28 Nov):** the API computes each day's ranking from the snapshot and caches it (the first plan precomputed every day), so repeat requests are cheap reads, and FastAPI can run many workers. DuckDB handles the analytical load well (hundreds of millions of EPSS history rows on one machine) and allows many read-only processes at once, but only one writer. So all storage access goes through one data-access module in `src/tunihack_ti/`. **Decided (28 Nov):** DuckDB stays for the analytics. When the app gets multiple users, their data (accounts, saved profiles) moves to Postgres. Both changes stay inside that module, not the rest of the code. ClickHouse is the option if the analytics outgrow one machine.

## 4. Evaluation (pre-registered)

These are fixed and committed before anyone sees test results:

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

## 5. Architecture and API

```
 public feeds ──► ingest (first_seen per row) ──► DuckDB / Parquet snapshot
                                                     │  as_of = D
                       ┌─────────────────────────────┼──────────────────┐
                       ▼                             ▼                  ▼
                  threat stories               exploitation model     trend alarms
                       └──────────────┬──────────────┴──────────────────┘
                                      ▼
                  ranked, explained list (FastAPI) ──► React UI
```

API (backend ↔ frontend contract; changes are agreed with the frontend owner):

- `GET /profiles`, `POST /profiles`, `GET /families`
- `GET /rank?profile=&as_of=&k=20&baseline=`: stories for a profile, or the global CVE ranking without one; `baseline=cvss` returns the CVSS baseline
- `GET /stories/{id}?as_of=`
- `GET /trends?profile=&as_of=`
- `GET /graph?profile=&as_of=`
- `GET /replay/events?profile=&from=&to=`
- `GET /evaluation`
- `POST /ask`, `GET /ask/status` (whether an LLM key is set, so the UI can hide the assistant)

**Decided (28 Nov):** rankings are computed on demand (the first plan precomputed them) from the snapshot for the requested day and cached per API worker; the KEV events the Time Machine plays are precomputed by `evaluate.replay` into `eval/`, so playback runs offline.

## 6. Team and timeline

| Who | Owns |
|---|---|
| ML 1 | model comparison, features, reasons, leakage tests |
| ML 2 | stories, trends, evaluation, `make evidence` |
| Backend | ingestion, snapshot, profiles, ranking, API, assistant endpoint |
| Frontend | ranked list, explanation panel, Time Machine, map, chat UI |

| Time (28→29 Nov) | Milestone |
|---|---|
| 13:00 | Design approved, repo skeleton, presets frozen, pre-registration committed |
| 17:00 | Snapshot ingested; frontend runs on the stub API |
| 21:00 | Baselines and first models; real `/rank` |
| 01:00 | Evaluation numbers; Time Machine on real data |
| 04:00 | Map, trends and assistant wired; `make evidence` clean. Stretch features only after this |
| 06:00 | **Feature freeze** |
| 08:00 | Video recorded (≤ 3:00) |
| 09:30 | Report submitted; deadline 10:00 |

## 7. Demo video (≤ 3:00)

The flood of CVEs → the ranked list for the *AI startup* profile → a CVSS 9.8 in software they don't use, ranked low with its reason → the Time Machine and the KEV banner → the explanation panel and the French assistant → the metrics against the baselines, with one miss explained.

## 8. Limitations and risks

- A low rank is not "safe"; the UI says so and lists the misses.
- KEV is US-centric and incomplete, so some "false positives" may be real threats.
- The newest CVEs are "not yet" exploited rather than "never".
- Product-family matching can only say "threats to products like yours".
- If the network fails, everything runs from the snapshot. If the model loses to EPSS, we report it and show what relevance and lead time add. If a leak is found, the feature is dropped and the evaluation rerun. If the LLM is unavailable, the assistant is hidden.
