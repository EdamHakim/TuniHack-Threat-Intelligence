# Disclosure: external models, APIs, datasets and tools

Updated the moment a new model, API or dataset is used. The README table is the short version of this file.

"Not yet" in *First used* means the source is planned but no code reads it yet. Licence entries marked *to confirm* are checked before that source's first use.

## Data sources and APIs

| Name | Type | Use | Licence / terms | First used |
|---|---|---|---|---|
| NVD CVE API 2.0 | Public API / dataset | CVE descriptions, references, CVSS (baseline only) | US government work; NVD terms of use | Not yet |
| CVE.org `cvelistV5` (`cna` container only) | Public dataset | CNA-provided affected products, CWE, CVSS as published | CVE Program terms of use | Not yet |
| CISA KEV catalog | Public dataset | Label: CVEs confirmed exploited and the date added | US government work; to confirm | Not yet |
| CISA Vulnrichment (SSVC) | Public dataset | `automatable` and `technical impact` features | to confirm | Not yet |
| FIRST EPSS (daily history) | Public API / dataset | Feature and baseline | FIRST EPSS usage terms; to confirm | Not yet |
| PoC-in-GitHub index | Public dataset | Proof-of-concept metadata only (URL, `created_at`, fork flag); no code | to confirm | Not yet |
| CERT-FR advisories | Public feed | Correlation and trend signals (French) | to confirm | Not yet |
| ANCS / tunCERT alerts | Public feed | Local Tunisian signals (French / Arabic) | to confirm | Not yet |

## Models and external AI services

| Name | Type | Use | Licence / terms | First used |
|---|---|---|---|---|
| scikit-learn, LightGBM, XGBoost, SHAP | Open-source libraries | Candidate models (compared on validation) and reason codes | BSD-3 / MIT / Apache-2.0 / MIT | Not yet |
| Claude API (swappable) | External LLM API | Grounded Q&A panel only; it never ranks | Anthropic commercial terms | Not yet |

## Application libraries

| Name | Use | Licence | First used |
|---|---|---|---|
| FastAPI, pydantic, pydantic-settings, uvicorn, PyYAML, httpx | Backend API, settings, HTTP | MIT / MIT / MIT / BSD-3 / MIT / BSD-3 | 28 Nov 2026 |
| React, Vite | Frontend | MIT / MIT | 28 Nov 2026 |

## Development tools

| Name | Use | First used |
|---|---|---|
| Claude Code (Anthropic) | AI coding assistant used to write code, tests and docs, reviewed by the team | 28 Nov 2026 |
| ruff, basedpyright, pytest, uv | Lint, type checks, tests, packaging | 28 Nov 2026 |
