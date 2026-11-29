# RASSAD — Features

What the prototype will offer, grouped by priority. The key decisions behind them are in the [design doc](DESIGN.md).

- **Must:** needed for the submission (repo, 3-minute video, report).
- **Should:** makes the demo strong; built once the Musts work.
- **Stretch:** only if time remains after 04:00 on 29 Nov.

Status: ⬜ not started · 🟨 in progress · ✅ done · ❌ dropped

Area (the `[PREFIX]` in each GitHub issue title, plus an `area:` label; priority is only a `priority:` label): AI · DATA · BACKEND · FRONTEND · DOCS · RESEARCH

## Overview

| ID | Feature | Area | Priority | Track verb | Status |
|---|---|---|---|---|---|
| F1 | Company profile (product families + presets) | BACKEND | Must | Prioritise | ✅ |
| F2 | Collect public feeds into a point-in-time store | DATA | Must | Collect | ✅ |
| F3 | Threat stories (cross-source correlation) | DATA | Must | Correlate | 🟨 |
| F4 | Exploitation-likelihood model with reason codes | AI | Must | Prioritise | ✅ |
| F5 | Ranking for a profile | BACKEND | Must | Prioritise | 🟨 |
| F6 | Explanation panel | FRONTEND | Must | Prioritise | 🟨 |
| F7 | Emerging-trend alarms | AI | Must | Trends | ✅ |
| F8 | Time Machine replay | FRONTEND | Must | All four | 🟨 |
| E1 | Evidence pack (`make evidence`) and misses list | AI | Must | — | ✅ |
| E2 | Four fixed acceptance cases (tests + demo) | AI | Must | Prioritise | ✅ |
| F9 | Live Threat Map | FRONTEND | Should | Correlate | ✅ |
| F10 | Ask the assistant (grounded Q&A) | AI | Should | — | 🟨 |
| F10b | Bilingual UI (English / French) | FRONTEND | Should | — | ✅ |
| F11 | AI-stack view | FRONTEND | Should | Prioritise / Trends | ✅ |
| F12 | What-if profile edit | FRONTEND | Stretch | Prioritise | ✅ |
| F13 | Tunisian scam-trend panel | DATA | Stretch | Trends | ⬜ |
| S1 | Meaning-based links (multilingual embeddings) | AI | Stretch | Correlate | ⬜ |
| S2 | MITRE ATT&CK techniques per story | DATA | Stretch | Correlate | ⬜ |
| F14 | Mascot (pixel watchman) | FRONTEND | Stretch | — | ✅ |
| F15 | Plain-language story brief (LLM) | AI | Should | Correlate | ✅ |
| F16 | Assistant compares two threats | AI | Should | Prioritise | ✅ |
| F17 | Morning briefing (daily digest) | AI | Should | Trends | ⬜ |
| F18 | Assistant answers from the evidence | AI | Should | — | ✅ |
| F19 | Profile from a sentence | AI | Stretch | Prioritise | ⬜ |
| F20 | Read advisories without a CVE ID (LLM) | DATA | Stretch | Correlate | ⬜ |

## Must

### F1. Company profile ✅
- Tick the **product families** you use (e.g. WordPress, Fortinet VPN, Ollama, LangChain, Odoo) and mark each as internet-facing, internal or dev-only.
- Three presets: *Tunisian e-commerce SME*, *AI startup*, *Accounting office*. Frozen before evaluation.
- No file upload, no versions, no configs. The list says "threats to products like yours", never "you are vulnerable".
- A first-visit setup (organisation type, then families) saves the ticked families in the browser and re-creates the profile on every load; no login, no personal data (#78).
- `GET /families` lists the frozen vocabulary; `POST /profiles` rejects unknown family names (#25).

### F2. Collect
- Sources: NVD, CVE.org, CISA KEV, CISA Vulnrichment (SSVC), FIRST EPSS history, PoC-in-GitHub (metadata only), CERT-FR, ANCS/tunCERT.
- Every row stores the date it was first seen, so any past day can be rebuilt exactly.
- A frozen snapshot lets the demo and evaluation run offline.

### F3. Threat stories
- Links items that share a CVE ID (CVE ↔ advisory ↔ proof-of-concept ↔ KEV). No product-family grouping (decided 28 Nov, DESIGN §3.6).
- Each story shows its sources and a timeline: "first seen in CERT-FR, 4 days before NVD".
- **Status:** one story per CVE with its CERT-FR, ANCS, PoC and KEV timeline (`GET /stories/{id}`). No product-family grouping (DESIGN §3.6).

### F4. Exploitation-likelihood model
- Predicts: will this CVE be added to CISA KEV within 90 days?
- Uses only what was known that day: EPSS and its trend, deduplicated proof-of-concept count, advisories, vendor's past KEV count, CNA CVSS, CWE, AI-stack flag. SSVC is left out: its stored date moves to the KEV day, so its absence would leak the label (AGENTS.md).
- Several models compared (at least logistic regression, LightGBM, XGBoost, random forest); the winner is picked on the validation window only.
- Monotone constraints where the model supports them: obvious signals (more exploit code, higher EPSS) can only raise the score.
- **Top 3 reason codes** per CVE, from the model itself.
- **Contested flag** when CVSS, EPSS and the prototype strongly disagree.
- Result (validation window, `eval/model_selection.json`): random forest wins with precision@20 0.052 [0.034, 0.070] against EPSS 0.039 [0.027, 0.051] and CVSS 0.014; eight candidates compared, including unweighted and per-day ranking LightGBM/XGBoost. Limits: the random forest has no monotone constraint, and only 298 training positives exist. `make select` re-runs the comparison without touching the saved model or scores.

### F5. Ranking
- Score = exploitation likelihood × relevance to the profile × trend bonus.
- Top 20 stories in the main list; non-matching threats go to a "global watch" tab.
- A critical CVE in software the user doesn't run is visibly ranked low, with the reason.
- **Status:** live on `GET /rank` with relevance and trend bonus. The likelihood is the F4 model (`rank.likelihood: model`), or EPSS as of D on a machine without `data/model/scores.parquet`.

### F6. Explanation panel
- Score breakdown, top 3 reasons, matched product families, contested flag, source timeline and links to the public pages.
- **Every fact shows its source and date** ("EPSS 0.42 · FIRST · 12 Mar 2025"). Missing data shows as "unknown", never filled in.
- **Status:** live, with source and date on every fact. With the model's scores, the reasons are the model's SHAP factors and the contested flag is set; on the EPSS fallback they are EPSS as of the day, the matched product families (or "not in your products") and the AI-stack tag.

### F7. Emerging-trend alarms ✅
- Daily counts per product family and per CWE, watched with CUSUM / EWMA burst detection.
- "Emerging" badges and a trend strip ("AI tooling vulnerabilities ×3 this month").
- Backtested: how early the alarm fired before the related KEV addition, and how many alarms were noise.
- Live on `GET /trends`; ranking applies `emerging` + momentum from active alarms (`tunihack_ti.trends`).

### F8. Time Machine
- Date slider and play button over the held-out test window.
- Each day is rebuilt from data that existed that day only.
- Banner when CISA confirms exploitation: **"we flagged this N days ago"**, plus a days-ahead counter.
- **CVSS side-by-side toggle**: the plain CVSS list next to ours for the same day.
- **Misses toggle**: confirmed-exploited CVEs we never ranked in the top 20, and why.
- Two modes: Global (the evaluated ranking) and Profile (stories for a preset).
- **Status:** slider, CVSS side-by-side, KEV banner and misses list (CVE and KEV date; the "why" is not shown yet) work; it replays the model's ranking, and its events need `uv run python -m tunihack_ti.evaluate.replay`. A "Replay a real case" button plays CVE-2025-68613 (n8n) in global mode with the CVSS comparison, from its first day in the top 20 to its KEV date, 82 days later; playback waits for each day's lists to load.

### E1. Evidence pack
- `make evidence` regenerates all metrics from code: precision@20, recall@20, lead times, false positives, false negatives, burst-alarm backtest, and the list of external tools.
- Test window and success bar committed to git before results were seen.
- **Status:** validation-window evidence and the burst backtest regenerate from code (`evaluate --window validate`); the test window was scored once, on 29 Nov 2026, with the F4 model (`eval/evidence-test.md`; a rerun is refused while `eval/evidence-test.json` exists).

### E2. Fixed acceptance cases
Four real CVEs checked against a preset profile, as automated tests and as demo moments. They add to the held-out evaluation; they don't replace it.
1. Exploited CVE in a product the profile uses → in the top 20.
2. CVE in a product the profile doesn't use → ranked low, reason "not in your products".
3. Severe CVE (CVSS ≥ 9) with no exploitation signal → ranked below case 1, reason shown.
4. Important CVE with a moderate CVSS → still in the top 20, with its reasons.

Chosen from the validation window, in `tests/acceptance/` (demo: replay these days in the Time Machine):
cases 1–3 on `ai-startup`, 15 Apr 2025: CVE-2025-3248 (Langflow), CVE-2025-29927 (Next.js), CVE-2024-11041 (vLLM, CVSS 9.8);
case 4 on `accounting-office`, 31 Mar 2025: CVE-2025-24054 (Windows NTLM, CVSS 6.5).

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

### F15. Plain-language story brief
- Two or three sentences per story, in English or French, saying what the threat is and which product families it touches.
- Written only from texts that existed on D (CVE description, CERT-FR / tunCERT advisory); each sentence cites its source and date.
- Precomputed over the snapshot and stored, so the demo runs offline; labelled "AI-written summary". Never feeds the score.
- No remediation steps, no "what if I don't patch". Shared building block for F16 and F17.

### F16. Assistant compares two threats
- Extends F10: answers "Why is Langflow above Next.js?" / « Pourquoi Langflow avant Next.js ? ».
- Uses only the two stories' scores and model reason codes (SHAP from F4) in the ranked-list JSON; cites both story IDs.
- Until F4 lands, built against the reason-code shape with the placeholder reasons.

### F17. Morning briefing
- A short daily digest for the profile: new entries in the top 20, items that climbed, burst alarms that fired, and KEV confirmations of items we flagged.
- Built from the diff between D-1 and D (`/rank`, `/trends`, `/replay/events`); every line cites story IDs, source and date.
- Plays in the Time Machine, one briefing per replayed day. Precomputed for the demo days; hidden when no LLM key is set.

### F18. Assistant answers from the evidence
- Extends F10: "How often are you right?", "What did you miss?" answered from `/evaluation` (metrics, baselines, misses list).
- Quotes only numbers from the evidence JSON, never computes new ones; says "I don't know from the available data" otherwise.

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

### F19. Profile from a sentence
- The user types "we run a WooCommerce shop and a FortiGate"; the LLM suggests product families from the existing vocabulary, and the user confirms the ticks.
- Family names only: never versions, configs or exposed systems (that would be Smart Auditing). Unknown products are shown as "not matched", never guessed.

### F20. Read advisories without a CVE ID
- An LLM extracts product family and any CVE IDs from CERT-FR / tunCERT advisories (French or Arabic) that F3 cannot link by ID, so they join stories.
- Point-in-time: only the advisory text as first seen; gets its own leakage test.
- Checked on a small hand-labelled sample, with precision reported, because LLM extraction is unreliable.

## Never in scope

- Reading users' files, code or configs, or asking for software versions or internet-exposed systems (Smart Auditing track).
- An LLM writing "what happens if I don't patch" scenarios: they can't be verified.
- "Threat detected" wording (sounds like Detection); we say "priority" or "threat to watch".
- Judging whether a single message, URL or file is malicious (Detection track).
- Blocking, remediation steps or incident triage (Protection, Response tracks).
- Downloading or showing exploit code; personal data of any kind.
