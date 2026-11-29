# Disclosure: external models, APIs, datasets and tools

Updated the moment a new model, API or dataset is used. The README table is the short version of this file.

"Not yet" in *First used* means the source is planned but no code reads it yet. Licence entries marked *to confirm* are checked before that source's first use.

## Data sources and APIs

| Name | Type | Use | Licence / terms | First used |
|---|---|---|---|---|
| NVD CVE JSON 2.0 yearly feeds | Public dataset | CVSS for the CVSS baseline only (never a feature) | US government work; NVD terms of use: "This product uses data from the NVD API but is not endorsed or certified by the NVD" (checked 28 Nov 2026) | 28 Nov 2026 |
| CVE.org `cvelistV5` (`cna` container only) | Public dataset | CNA-provided affected products, CWE, CVSS as published | CVE Program Terms of Use (cve.org/Legal/TermsOfUse, checked 28 Nov 2026): free licence from MITRE; copies must reproduce MITRE's copyright designation and the licence (see `data/snapshot/NOTICE.md`) | 28 Nov 2026 |
| CISA KEV catalog | Public dataset | Label: CVEs confirmed exploited and the date added | CC0 1.0 (cisa.gov/sites/default/files/licenses/kev/license.txt, checked 28 Nov 2026); no CISA logo or DHS seal | 28 Nov 2026 |
| CISA Vulnrichment (SSVC) | Public dataset | Missing-data check only (re-dated share reported in `eval/model_selection.json`); not a model feature, never `exploitation` | CC0 1.0 (github.com/cisagov/vulnrichment, checked 28 Nov 2026) | 28 Nov 2026 |
| FIRST EPSS (daily history) | Public API / dataset | Feature and baseline | Free to use, no named licence; attribution requested (first.org/epss/faq, checked 28 Nov 2026) | 28 Nov 2026 |
| PoC-in-GitHub index | Public dataset | Proof-of-concept metadata only (URL, `created_at`, fork flag); no code, no stars | CC0 1.0 (github.com/nomi-sec/PoC-in-GitHub, checked 28 Nov 2026) | 28 Nov 2026 |
| CERT-FR advisories and alerts (public JSON API) | Public API | Correlation and trend signals: reference, title (French), dates, CVE IDs; no solution text | Licence Ouverte / Etalab 2.0 (cert.cyber.gouv.fr footer, checked 28 Nov 2026) | 28 Nov 2026 |
| ANCS / tunCERT vulnerability bulletins (www.ancs.tn pages; no API) | Public web pages | Local Tunisian signals: reference, title (French), dates, CVE IDs; no solution text | to confirm: the site says "Copyright © ANCS" with no open licence; we keep facts and links only | 28 Nov 2026 |

## Models and external AI services

| Name | Type | Use | Licence / terms | First used |
|---|---|---|---|---|
| scikit-learn | Open-source library | Logistic regression and random forest candidates; preprocessing | BSD-3-Clause (checked 28 Nov 2026) | 28 Nov 2026 |
| LightGBM | Open-source library | Gradient-boosting candidate (monotone constraints) | MIT (checked 28 Nov 2026) | 28 Nov 2026 |
| XGBoost | Open-source library | Gradient-boosting candidate (monotone constraints) | Apache-2.0 (checked 28 Nov 2026) | 28 Nov 2026 |
| SHAP | Open-source library | Top-3 reason codes for each ranked CVE | MIT (checked 28 Nov 2026) | 28 Nov 2026 |
| Azure OpenAI in Azure AI Foundry, model `gpt-5-mini` (any LiteLLM model, set in the git-ignored `config/litellm.yaml` and reached through the local LiteLLM proxy) | External LLM API | Grounded Q&A panel (F10): sees only the ranked list on screen and the evaluation evidence (F18, misses cut at the day). Story briefs (F15), written only when the reader clicks: sees only that story's CVE description and advisory titles dated on or before the day; saved to `data/briefs/`. It never ranks | Microsoft Azure / Azure OpenAI terms of use | 29 Nov 2026 |

## Application libraries

| Name | Use | Licence | First used |
|---|---|---|---|
| FastAPI, pydantic, pydantic-settings, uvicorn, PyYAML, httpx | Backend API, settings, HTTP | MIT / MIT / MIT / BSD-3 / MIT / BSD-3 | 28 Nov 2026 |
| DuckDB, PyArrow | Point-in-time store and Parquet snapshot | MIT / Apache-2.0 | 28 Nov 2026 |
| rapidfuzz | Typo fallback when matching CVE products to the profile's product families (F5) | MIT | 28 Nov 2026 |
| pandas, joblib | Feature frames for the model; saving the fitted model and spreading SHAP across cores (F4) | BSD-3 / BSD-3 | 28 Nov 2026 |
| React, Vite | Frontend | MIT / MIT | 28 Nov 2026 |
| Geist, Geist Mono (Vercel, via @fontsource-variable) | UI typefaces, self-hosted so the offline demo keeps them | SIL OFL 1.1 | 28 Nov 2026 |
| react-force-graph-2d 1.29.2 (vasturiano, with force-graph and d3-force) | Live Threat Map (F9): force layout and canvas drawing | MIT | 28 Nov 2026 |
| LiteLLM, openai (Python SDK), tenacity | Provider-neutral LLM calls for the assistant (F10), retried by LiteLLM through tenacity; offline mode so nothing is fetched at import. The LiteLLM proxy server (`litellm[proxy]`, `proxy` dependency group) runs locally and holds the provider key | MIT (core; `enterprise/` unused). `litellm[proxy]` also installs `litellm-proxy` and `litellm-enterprise` (LiteLLM enterprise licence; its features stay off without a licence key) / Apache-2.0 / Apache-2.0 | 29 Nov 2026 |

## Development tools

| Name | Use | First used |
|---|---|---|
| Claude Code (Anthropic) | AI coding assistant used to write code, tests and docs, reviewed by the team | 28 Nov 2026 |
| ruff, basedpyright, pytest, uv | Lint, type checks, tests, packaging | 28 Nov 2026 |
