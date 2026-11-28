# TuniHack Threat Intelligence prototype — Features

What the prototype will offer, grouped by priority. The key decisions behind them are in the [design doc](DESIGN.md).

- **Must:** needed for the submission (repo, 3-minute video, report).
- **Should:** makes the demo strong; built once the Musts work.
- **Stretch:** only if time remains after 04:00 on 29 Nov.

Status: ⬜ not started · 🟨 in progress · ✅ done · ❌ dropped

Area (the `[PREFIX]` in each GitHub issue title): AI · DATA · BACKEND · FRONTEND · DOCS · RESEARCH

## Overview

| ID | Feature | Area | Priority | Owner | Track verb | Status |
|---|---|---|---|---|---|---|
| F1 | Company profile (product families + presets) | BACKEND | Must | Backend | Prioritise | 🟨 |
| F2 | Collect public feeds into a point-in-time store | DATA | Must | Backend | Collect | ⬜ |
| F3 | Threat stories (cross-source correlation) | DATA | Must | ML 2 | Correlate | ⬜ |
| F4 | Exploitation-likelihood model with reason codes | AI | Must | ML 1 | Prioritise | ⬜ |
| F5 | Ranking for a profile | BACKEND | Must | Backend + ML 1 | Prioritise | ⬜ |
| F6 | Explanation panel | FRONTEND | Must | Frontend | Prioritise | ⬜ |
| F7 | Emerging-trend alarms | AI | Must | ML 2 | Trends | ⬜ |
| F8 | Time Machine replay | FRONTEND | Must | Frontend + Backend | All four | ⬜ |
| E1 | Evidence pack (`make evidence`) and misses list | AI | Must | ML 2 | — | ⬜ |
| E2 | Four fixed acceptance cases (tests + demo) | AI | Must | ML 1 + Backend | Prioritise | ⬜ |
| R1 | 15-minute interview with a real IT lead | RESEARCH | Must | Any member | — | ⬜ |
| F9 | Live Threat Map | FRONTEND | Should | Frontend | Correlate | ⬜ |
| F10 | Ask the assistant (grounded Q&A) | AI | Should | Backend + Frontend | — | ⬜ |
| F10b | Bilingual UI (English / French) | FRONTEND | Should | Frontend | — | 🟨 |
| F11 | AI-stack view | FRONTEND | Should | Frontend + ML 1 | Prioritise / Trends | ⬜ |
| F12 | What-if profile edit | FRONTEND | Stretch | Frontend | Prioritise | ⬜ |
| F13 | Tunisian scam-trend panel | DATA | Stretch | ML 2 + Backend | Trends | ⬜ |
| S1 | Meaning-based links (multilingual embeddings) | AI | Stretch | ML 2 | Correlate | ⬜ |
| S2 | MITRE ATT&CK techniques per story | DATA | Stretch | ML 2 + Backend | Correlate | ⬜ |
| F14 | Mascot (pixel watchman) | FRONTEND | Stretch | Frontend | — | ⬜ |

## Must

### F1. Company profile
- Tick the **product families** you use (e.g. WordPress, Fortinet VPN, Ollama, LangChain, Odoo) and mark each as internet-facing, internal or dev-only.
- Three presets: *Tunisian e-commerce SME*, *AI startup*, *Accounting office*. Frozen before evaluation.
- No file upload, no versions, no configs. The list says "threats to products like yours", never "you are vulnerable".

### F2. Collect
- Sources: NVD, CVE.org, CISA KEV, CISA Vulnrichment (SSVC), FIRST EPSS history, PoC-in-GitHub (metadata only), CERT-FR, ANCS/tunCERT.
- Every row stores the date it was first seen, so any past day can be rebuilt exactly.
- A frozen snapshot lets the demo and evaluation run offline.

### F3. Threat stories
- Links items that share a CVE ID (CVE ↔ advisory ↔ proof-of-concept ↔ KEV). Grouping by product family is decided while building.
- Each story shows its sources and a timeline: "first seen in CERT-FR, 4 days before NVD".

### F4. Exploitation-likelihood model
- Predicts: will this CVE be added to CISA KEV within 90 days?
- Uses only what was known that day: EPSS and its trend, SSVC automatable / technical impact, deduplicated proof-of-concept count, advisories, vendor's past KEV count, CWE, AI-stack flag.
- Several models compared (at least logistic regression, LightGBM, XGBoost, random forest); the winner is picked on the validation window only.
- Monotone constraints where the model supports them: obvious signals (more exploit code, higher EPSS) can only raise the score.
- **Top 3 reason codes** per CVE, from the model itself.
- **Contested flag** when CVSS, EPSS and the prototype strongly disagree.

### F5. Ranking
- Score = exploitation likelihood × relevance to the profile × trend bonus.
- Top 20 stories in the main list; non-matching threats go to a "global watch" tab.
- A critical CVE in software the user doesn't run is visibly ranked low, with the reason.

### F6. Explanation panel
- Score breakdown, top 3 reasons, matched product families, contested flag, source timeline and links to the public pages.
- **Every fact shows its source and date** ("EPSS 0.42 · FIRST · 12 Mar 2025"). Missing data shows as "unknown", never filled in.

### F7. Emerging-trend alarms
- Daily counts per product family and per CWE, watched with CUSUM / EWMA burst detection.
- "Emerging" badges and a trend strip ("AI tooling vulnerabilities ×3 this month").
- Backtested: how early the alarm fired before the related KEV addition, and how many alarms were noise.

### F8. Time Machine
- Date slider and play button over the held-out test window.
- Each day is rebuilt from data that existed that day only.
- Banner when CISA confirms exploitation: **"we flagged this N days ago"**, plus a days-ahead counter.
- **CVSS side-by-side toggle**: the plain CVSS list next to ours for the same day.
- **Misses toggle**: confirmed-exploited CVEs we never ranked in the top 20, and why.
- Two modes: Global (the evaluated ranking) and Profile (stories for a preset).

### E1. Evidence pack
- `make evidence` regenerates all metrics from code: precision@20, recall@20, lead times, false positives, false negatives, burst-alarm backtest, and the list of external tools.
- Test window and success bar committed to git before results were seen.

### E2. Fixed acceptance cases
Four real CVEs checked against a preset profile, as automated tests and as demo moments. They add to the held-out evaluation; they don't replace it.
1. Exploited CVE in a product the profile uses → in the top 20.
2. CVE in a product the profile doesn't use → ranked low, reason "not in your products".
3. Severe CVE (CVSS ≥ 9) with no exploitation signal → ranked below case 1, reason shown.
4. Important CVE with a moderate CVSS → still in the top 20, with its reasons.

### R1. User interview
- One member talks to a real sysadmin or IT lead for 15 minutes: how they choose what to patch today, and what's missing.
- One quote for the pitch and the report. Only their role is recorded, no personal data.

## Should

### F9. Live Threat Map
- Graph of the user's product families and the threat stories around them. Node size shows the score, colour shows the likelihood.
- Animated by the Time Machine: new items snap into stories, stories drift toward the products they hit, CISA confirmation turns a node red.

### F10. Ask the assistant
- Questions like "What should I patch this week?" or « Pourquoi Langflow est en premier ? ».
- Answers only from the current ranked list and always cite story IDs; uncited answers are blocked.
- Says "I don't know from the available data" when the answer isn't in the list.
- Optional: the rest of the app works without it.

### F10b. Bilingual UI
- English / French toggle; all UI text in translation files; reason codes rendered in both languages.
- Source texts (CVE descriptions, advisories) stay in their original language.

### F11. AI-stack view
- Filter and trend strip for AI and LLM tooling (Ollama, vLLM, LangChain, Langflow, ComfyUI, MLflow, Gradio, MCP servers…).
- Results for this subgroup are reported as plain counts, because there are few cases.

## Stretch

### F12. What-if
- Tick or untick a product family and watch the ranking re-score instantly.

### F13. Tunisian scam-trend panel
- Only uses threats already reported and confirmed (ANCS/tunCERT alerts, URLhaus/OpenPhish entries targeting Tunisian brands).
- Shows which institutions and lure types are trending. Never judges a new message, URL or file (that is the Detection track).

### S1. Meaning-based links
- Multilingual embeddings to link French/Arabic advisories with English CVEs when they share no ID.

### S2. MITRE ATT&CK techniques
- Shows the attacker techniques linked to a story's CVEs, using public CVE→technique mappings, to explain *how* the threat could be used.
- Check how many CVEs the mappings cover before building it.

### F14. Mascot
- A small pixel-art character (name TBD) that walks along the bottom of the page and comments on the current day. It is drawn in code from parts (eyes, mouth, arms, legs), with no sprite sheet. Idea taken from the "Gus" mascot in [R4M-0/astro](https://github.com/R4M-0/astro).
- Minimum version: 4 poses (idle, talk, celebrate, sleep) and one speech bubble.
- It reacts to existing data only: celebrates on the Time Machine banner ("We flagged this N days before CISA"), looks surprised on a burst alarm, sleeps when the top 20 has nothing new, and owns up to misses ("I missed this one, here's why").
- Bubbles are fixed templates filled from `/rank`, `/trends` and `/replay/events`, never LLM text. Every bubble shows its source and date, uses "threat to watch" wording, and lives in `en.json` / `fr.json`.
- It can be hidden and stays still when the user prefers reduced motion.

## Never in scope

- Reading users' files, code or configs, or asking for software versions or internet-exposed systems (Smart Auditing track).
- An LLM writing "what happens if I don't patch" scenarios: they can't be verified.
- "Threat detected" wording (sounds like Detection); we say "priority" or "threat to watch".
- Judging whether a single message, URL or file is malicious (Detection track).
- Blocking, remediation steps or incident triage (Protection, Response tracks).
- Downloading or showing exploit code; personal data of any kind.
