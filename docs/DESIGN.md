# TuniHack Threat Intelligence prototype — warns you before CISA does

Design doc · TuniHack 12.0, Threat Intelligence track · 28 Nov 2026
Status: draft for team approval

> **Name:** not chosen yet; the team will pick it. Until then this doc says "the prototype".

---

## 1. Intent and the why

**The threat.** Every day 100+ new vulnerabilities (CVEs), advisories, exploit releases and alerts are published. A few of them will be actively exploited within weeks; most never will. More and more of them hit AI tooling (LLM servers, agent frameworks, model hubs), which attackers now target directly.

**The user.** The IT lead of a Tunisian SME: one person, no security team, no budget for Tenable / Recorded Future. They cannot read the flood, and sorting by severity (CVSS) gives them dozens of "critical" items with no way to choose.

**The promise.** The prototype collects the daily flood, **correlates** it into threat stories, **ranks** the stories by how likely they are to be exploited *and* how much they touch *this* company's software, **spots emerging trends**, and **explains every rank**. The user gets a short list: "patch these first, here is why".

**Why it wins (the wow).** The **Time Machine**: drag a date slider into the past, and the prototype rebuilds the world using only data that existed that day, ranks it, then fast-forwards to show the day CISA confirmed exploitation. The counter reads **"flagged N days before CISA"**. The demo *is* the held-out evaluation, so the wow and the evidence are the same thing.

**Verifiable objective (the number we promise).**
On CVEs published in a test window the model never saw, the prototype's **global, CVE-level** daily ranking (no profile filter) puts more CVEs that later enter **CISA KEV** into its top 20 than sorting by CVSS or by EPSS alone (precision@20, recall@20), and gives a median lead time of N days before the KEV `dateAdded`. Profile rankings (stories, filtered to a company's software) are shown as illustrations and in the Time Machine, not as the headline number, because each profile only meets a handful of KEV CVEs per year. We report the real numbers, whatever they are, plus concrete misses.

## 2. Goals, non-goals, anti-goals

**Goals**
- All four track verbs, each done by real code: collect, correlate, prioritise, identify trends.
- AI does substantive work: a monotone exploitation-likelihood model with reason codes, cross-source correlation, burst-based trend detection, and a grounded bilingual assistant.
- Every rank has a human-readable reason (sources, linked items, matched assets, top model factors).
- A held-out, time-split evaluation with baselines, false positives and false negatives.
- A demo that runs offline from a data snapshot (the venue network may fail).

**Non-goals (out of scope, mentioned in the report as future work)**
- Lookalike / phishing domain monitoring.
- Real-time streaming; daily batches are enough.
- Asset discovery or scanning: the user *declares* their software.
- Reading the user's own files (`requirements.txt`, `package.json`, SBOM, configs). Inspecting a team's own dependencies is the **Smart Auditing** track; we only take a ticked list of product families as reader context.
- Remediation steps ("do this on Monday"). Proposing fixes belongs to Smart Auditing / Response; our output stops at "address this first, and here is why".
- Multi-tenant accounts, auth beyond a single demo user.

**Anti-goals (would make this a failure even if it "works")**
- An LLM that just summarises CVEs (the brief calls this a superficial add-on).
- Any data leakage in the Time Machine: using information from after the as-of date. One leak destroys the evidence and our credibility.
- Downloading, storing or showing exploit code. We use PoC *metadata* only (repo exists, created date, stars). Defensive purpose only.
- Cherry-picked demo cases presented as typical. We show at least one miss on screen.
- Personal data anywhere in the pipeline.
- Wording that claims the user *is* vulnerable. We say "threats to products like yours", because we never inspect versions or configs.
- Detection-style wording such as "threat detected". We say "priority" or "threat to watch".
- An LLM that writes "what happens if I don't patch" scenarios. They can't be checked, and the brief asks for verifiable results.
- Any claim without its source and date. If the system doesn't know something, it says so instead of filling the gap.

**Track boundary (applies to every feature):** Detection decides whether one message, URL or file is malicious; Smart Auditing inspects a system or its code; Protection blocks; Response triages incidents. We do none of these. We collect outside signals, link them, rank which threats to address first, and spot trends before they become incidents.

## 3. Constraints (from the brief)

| Constraint | Consequence |
|---|---|
| Deadline 29 Nov 10:00 for repo + video (≤ 3:00) + report | Feature freeze 29 Nov 06:00; video recorded by 08:00 |
| Defensive only, no third-party testing | No scanning, no exploit download, metadata only |
| Public / synthetic data only | NVD, CVE.org, CISA KEV, CISA Vulnrichment, FIRST EPSS, public PoC index, CERT-FR and ANCS/tunCERT advisories |
| Verifiable evidence on unseen cases + FP/FN | Strict time split; evaluation notebook/script in the repo |
| Disclose all external models, APIs, datasets | `docs/DISCLOSURE.md` kept from hour one |
| Pre-trained models allowed, contribution must be clear | Report states built vs reused |
| One project | Time Machine and Live Threat Map are views of one system |
| Pitch 6 min, French or English | **Decided:** pitch, demo video and report in English; rehearse twice |
| Local relevance | **Decided:** the UI is bilingual, English and French, with a language toggle (default English for the video) |

## 4. Approaches considered

| Route | What | Trade-off | Decision |
|---|---|---|---|
| **A. One CVE/advisory pipeline, SME-stack aware, AI-stack focus, French Q&A** | Ideas 1+2+3+5 merged | Firmly in track, one data type, one clean metric; local angle is lighter | **Chosen** |
| B. A + lookalike domains as a second signal | Adds idea 4 | Strongest local story, but two pipelines, two evaluations, drifts toward the Detection track | Rejected (time, track risk) |
| C. Lookalike domains only | Idea 4 alone | Most original, but weak correlation/trend story and little ground truth | Rejected |

**Second input:** a separate ideation report (28 Nov, 6 ranked ideas, 25 rejected) was reviewed against this design. Adopted from it: the stricter track boundary (no file parsing), SSVC features, monotone model with reason codes, the "contested" flag, the CVSS side-by-side toggle, `make evidence` and pre-registration, CUSUM/EWMA burst detection, PoC deduplication, the right-censoring limitation, ID-only linking as the core, and ANCS/tunCERT as a source. Its Tunisian scam-trend layer is kept as a stretch add-on only (F13).

**Third input:** a French discussion paper (TuniHack.pdf, provisional name "ThreatRadar") describing the same problem. Adopted from it: the source-and-date rule on every claim, MITRE ATT&CK as a stretch source, four fixed acceptance cases, and a short interview with a real IT lead. Not adopted, to stay in the track: asking for software versions and internet-exposed systems (p. 2, 7, 9: Smart Auditing), "what to do" remediation steps (p. 2, 3, 8, 9: Smart Auditing / Response), an LLM "What If?" scenario simulator (p. 9: not verifiable), and "Menace détectée" wording (p. 3: sounds like Detection).

**Wow options:** Time Machine (headline, it is the evidence), Live Threat Map (secondary view, animated by the Time Machine so it shows correlation happening), What-if stack edit (15-second bonus). The team chose Time Machine + Live Threat Map; What-if stays as a cheap bonus if time allows.

## 5. Solution overview

```
           ┌──────────── COLLECT (backend) ────────────┐
 NVD API ──┤                                           │
 CISA KEV ─┤  ingest → normalise → store with          │
 EPSS hist ┤  "first_seen" timestamps (DuckDB)         │
 PoC index ┤                                           │
 CERT-FR ──┘                                           │
                         │
                         ▼   as_of = D  (every query is point-in-time)
           ┌──────── point-in-time view: only rows with first_seen ≤ D ───────┐
           │                                                                  │
           ▼                         ▼                          ▼
   CORRELATE (ML 2)          PRIORITISE (ML 1)            TRENDS (ML 2)
   CVE-ID + product links    monotone exploitation        CUSUM/EWMA bursts per
   (embeddings: stretch)     model P(KEV ≤ 90d)           product family / CWE,
   → threat stories          × asset relevance            backtested lead time
           │                         │                          │
           └──────────────┬──────────┴──────────────────────────┘
                          ▼
                RANKED, EXPLAINED STORY LIST  (FastAPI)
                          │
     ┌──────────┬─────────┴────────┬──────────────┬───────────────┐
     ▼          ▼                  ▼              ▼               ▼
  Ranked     Explanation      Time Machine    Live Threat     Ask the assistant
  list       panel (SHAP,     slider + days-  Map (graph of   (French, grounded,
             sources, assets) ahead counter   stories↔assets) cites story IDs)
```

**The one rule that holds the whole thing together:** every query takes an `as_of` date, and every feature, link, trend and EPSS value is computed only from data that existed on or before that date. "Today" is just `as_of = today`. The Time Machine is not a separate feature; it is the same pipeline with an older date.

## 6. Features

### F1. Company profile
- The user **ticks the product families they use** from a searchable list (e.g. "WordPress", "Fortinet VPN", "Ollama", "LangChain", "Odoo"), or picks a preset. No file upload, no versions, no configs: the profile is context about the reader, not an inspection of their system (see the track boundary in §2).
- The profile only filters and re-weights the ranked threat list. The UI wording is "threats to products like yours".
- Each asset has a criticality tag: `internet-facing`, `internal`, `dev-only` (weights 1.0 / 0.6 / 0.3; our call, tunable).
- **Three preset profiles** ship with the demo:
  1. *Tunisian e-commerce SME*: WordPress + WooCommerce, PHP, MySQL, Nginx, Fortinet VPN, Windows Server.
  2. *AI startup*: Ollama, vLLM, LangChain, Langflow, ComfyUI, Python stack, Docker.
  3. *Accounting office*: Microsoft Exchange Server, Windows Server, Progress MOVEit Transfer, Citrix NetScaler ADC, Palo Alto PAN-OS (GlobalProtect VPN).
- **Freeze rule (decided):** the presets and their criticality tags are frozen by 13:00 on 28 Nov, written into `config/profiles.yaml`, and never edited after anyone looks at test-window KEV entries. The presets name popular products the team already knew from general news; the report states this as a possible hindsight bias.
- Matching: product family ↔ the CNA-provided `affected` vendor/product of each CVE (see F2), with fuzzy name matching (rapidfuzz) as fallback, shown as "probable match" in the UI.

### F2. Collect (ingestion)
| Source | What we take | Timestamp used for point-in-time |
|---|---|---|
| NVD CVE API 2.0 | ID, description, references; current CVSS only for the CVSS baseline | `published` |
| CVE.org `cvelistV5` | CNA-provided `affected` vendor/product, CWE, CVSS (as published) | record publication date |
| CISA KEV JSON | CVE ID, `dateAdded` | **label only**, never a feature |
| FIRST EPSS (historical, `?date=`) | daily EPSS score and percentile | the EPSS file date |
| CISA Vulnrichment (SSVC) | `automatable`, `technical impact` only. **Never the `exploitation` field**: it is partly derived from KEV and would leak the label | date the SSVC entry was added (git history of the repo) |
| Public PoC index (e.g. nomi-sec PoC-in-GitHub) | repo URL, `created_at`, stars, fork flag, **metadata only**; forks and duplicate copies removed | repo `created_at` |
| CERT-FR advisories (RSS/JSON, French) | title, summary, CVE IDs mentioned, date | advisory date |
| ANCS / tunCERT alerts (Tunisia, French/Arabic) | title, date, CVE IDs and products mentioned | alert date |
| MITRE ATT&CK + public CVE→technique mappings (**stretch**) | attacker techniques linked to a CVE, to show *how* a story could be used | mapping publication date; coverage to be checked before use |

- Stored in DuckDB with a `first_seen` column per row.
- A **frozen snapshot** (`data/snapshot/`) is committed or downloadable so the demo and evaluation run offline and reproducibly.
- **NVD backlog leakage (decided, our call):** in 2024–25 NVD often added CPE and CVSS data weeks after `published`, so current NVD values leak the future. Therefore:
  - The **model never uses NVD-enriched CPE or CVSS** as features. It uses what exists at publication: the description text, the CNA-provided CWE and CVSS where present in the CVE record (CVE.org `cvelistV5`), EPSS as of D, PoC and advisory metadata.
  - **Asset matching** uses the CNA-provided `affected` vendor/product from the CVE record (present at publication), with fuzzy matching on the description as fallback, not NVD CPEs.
  - The **CVSS baseline** uses current NVD scores, which flatters the baseline; we state this in the report.
  - The NVD Change History API is a stretch goal, not on the critical path.

### F3. Correlate → threat stories
- **Core: ID and product links.** Items that mention the same CVE ID (advisory ↔ CVE ↔ PoC ↔ KEV), plus CVEs on the same product family published within 14 days of each other.
- **Stretch: meaning links.** Multilingual sentence embeddings (French/Arabic advisories + English CVEs) above a similarity threshold, same product, 30-day window. Only if the core is done by 21:00.
- Stories = connected components of the link graph as of D.
- Each story has: title (top CVE or advisory title), member items, affected products, first/last seen, source count, and a **source lead-time timeline** ("first seen in CERT-FR, 4 days before NVD").

### F4. Exploitation-likelihood model (the core AI)
- **Target:** CVE enters KEV within 90 days after `as_of`.
- **Training data:** 2–3 years of history, because only about 4–5% of CVEs ever reach KEV.
- **Features (all point-in-time):** EPSS score and its 7-day change, CNA-provided CVSS vector components where present, CWE, SSVC `automatable` and `technical impact`, days since publication, deduplicated PoC count and stars, number of advisories, vendor/product historical KEV count *computed only from KEVs before D*, AI-stack flag. (Text embedding of the description: stretch.)
- **Model:** gradient boosting (LightGBM), class-weighted, with **monotone constraints** on features whose direction is obvious (more PoCs, higher EPSS, automatable = yes can only raise the score). This keeps explanations sane and hard to argue with. Fallback: logistic regression.
- **AI-stack:** too few exploited AI-stack CVEs to train a separate model, so it stays a feature and a subgroup reported with plain counts.
- **Reason codes:** the top 3 SHAP contributions per CVE, turned into short phrases ("public exploit appeared 3 days ago", "EPSS tripled this week", "vendor often exploited"), like the reason codes on a credit decision. The reasons come from the model, so they cannot be invented.
- **Contested flag:** shown when CVSS rank, EPSS rank and our rank strongly disagree (e.g. one puts it in the top 20 and another below 200). It's a prompt to look, and a good demo moment.

### F5. Ranking
- `cve_score = P(KEV ≤ 90d) × asset_relevance`, where asset_relevance = max criticality weight of matched assets (0 if no match).
- `story_score = max(cve_score of members) × (1 + momentum_bonus)`; momentum from F7, capped.
- Default view: top 20 stories for the profile. Unmatched stories appear in a separate "global watch" tab, not in the main list.
- **Legitimate case shown untouched:** a CVSS 9.8 CVE in software the user does not run, and a high-CVSS but low-likelihood CVE, both visibly ranked low with the reason.

### F6. Explanation panel
Clicking a story shows:
- Score breakdown: likelihood × relevance × momentum.
- Top 3 reason codes as plain sentences, and the contested flag with the three ranks (ours, CVSS, EPSS) when it applies.
- Matched assets from the profile.
- Sources timeline: NVD → PoC → CERT-FR → (KEV, only visible in replay after its date).
- Links to the public source pages.
- **Source-and-date rule:** every fact in the panel shows where it came from and when ("EPSS 0.42 · FIRST · 12 Mar 2025"). Missing data is shown as "unknown", never filled in.
- Stretch: the ATT&CK techniques linked to the story, when a mapping exists.

### F7. Emerging trends
- **Burst detection:** count new items per product family and per CWE per day, and run CUSUM / EWMA, the methods disease surveillance uses to spot outbreaks from weak signals. An alarm fires when the statistic crosses its threshold.
- "Emerging" badge on the families and stories with an active alarm.
- Trend strip at the top: "AI tooling vulnerabilities ×3 this month", "Fortinet: burst alarm since 12 Mar".
- **Backtest:** over the test window, how many days before the related KEV addition did the alarm fire, and how many alarms were noise. Daily counts are sparse, so the lead time may come out near zero; we report it honestly if so.

### F8. Time Machine (headline wow)
- Date slider + play button. Play advances `as_of` one day at a time (about 0.5 s per day).
- At each step: ranking, map and trends update from the point-in-time view.
- Two modes: **Global** (CVE-level, the evaluated ranking) and **Profile** (stories for a preset). The days-ahead counter in Global mode is the headline number; Profile mode is the story-telling view.
- When a CVE that is currently in our top 20 receives its KEV `dateAdded`, a banner fires: **"CISA confirms exploitation: we flagged this N days ago"**.
- **Days-ahead counter:** for each KEV CVE, lead time = KEV `dateAdded` − first day it entered our top 20 for that profile. Shown per CVE and as the median over the test window.
- **CVSS side-by-side toggle:** shows the plain CVSS-sorted list next to ours for the same day, with each item's eventual KEV marker, so the jury sees the difference instead of being told.
- **Honesty mode:** a "Misses" toggle lists KEV CVEs that never entered our top 20, with the reason (no matched asset, no signal before KEV, etc.).
- The slider is limited to the **test window** so that every replayed day is unseen data.

### F9. Live Threat Map (second view)
- Force-directed graph: the company's assets as fixed icons, threat stories as nodes (size = score, colour = likelihood), edges = story ↔ asset and item ↔ item links.
- Animated by the Time Machine: new items appear and snap into stories, stories grow and drift toward the assets they hit, KEV confirmation turns a node red.
- Click a node → same explanation panel as F6.
- Purpose: makes correlation visible. It is a view of the same data, not a separate feature.

### F10. Ask the assistant (French Q&A)
- Questions like « Qu'est-ce que je dois patcher cette semaine ? » or « Pourquoi Langflow est en premier ? ».
- Grounded: the LLM receives only the current ranked list JSON for the profile and `as_of`. Every answer must cite story IDs; answers without citations are rejected and replaced by a fallback message.
- When the ranked list doesn't contain the answer, it says "I don't know from the available data" instead of guessing.
- Language: answers in the UI's current language (English or French). (Derja understanding is a stretch goal.)
- If no LLM key is available, the panel is hidden; nothing else depends on it.

### F10b. Bilingual UI (English / French)
- A language toggle in the header; all UI text lives in two translation files (`web/src/i18n/en.json`, `fr.json`), so no string is hard-coded.
- The explanation sentences built from SHAP factors (F4/F6) come from templates in both languages, so the backend returns factor codes and values, and the frontend renders them in the chosen language.
- Source content (CVE descriptions, CERT-FR advisories) is shown in its original language; it is not translated.

### F11. AI-stack view
- Filter: stories whose products are tagged AI/ML tooling (curated list: Ollama, vLLM, LangChain, Langflow, ComfyUI, Hugging Face libraries, MLflow, Ray, Gradio, MCP servers, etc.).
- Trend strip for AI tooling only. This is our link to the theme "attacks on AI models themselves".

### F12. What-if (bonus, only if time allows)
- Tick or untick a product family in the profile; the ranking re-scores instantly (no retraining, only relevance changes).

### F13. Tunisian scam-trend panel (stretch add-on, only after 04:00)
- Works only on threats **already reported and confirmed**: ANCS/tunCERT alerts (French/Arabic) and URLhaus/OpenPhish entries already marked malicious that target `.tn` domains or Tunisian brands.
- An LLM extracts structured fields from those published reports (lure type, impersonated institution, channel); we group them into campaigns and show which institutions and lure types are trending.
- It never judges whether a new message, URL or file is a scam: that is the Detection track.
- No shared label with the main model, so no headline metric; count the available alerts before committing to it, and claim modestly.

## 7. Evaluation (the Evidence section)

- **Pre-registration:** by 13:00 on 28 Nov, commit to git a short paragraph in the README with the test window, K, the metrics and the success bar ("beat CVSS and EPSS on precision@20"). The commit timestamp proves we fixed them before seeing results. Spend no more than 30 minutes on it.
- **`make evidence`:** one command regenerates the evaluation page from code: metrics tables, coverage/efficiency curves, top-k tables, false-positive and false-negative lists, burst-alarm backtest, and the list of external models, APIs and datasets. No number is copied by hand.
- **Time split:** train on CVEs published up to 2024-12-31; validate on 2025-01-01 → 2025-06-30; **test on 2025-07-01 → 2026-06-30** (labels need 90 days after, so the window ends well before today). Exact dates are tunable but fixed before looking at test results.
- **Daily ranking simulation:** for each day D in the test window, rank all CVEs published in the last 30 days, using only as-of-D data.
- **Unit of the headline metric (decided):** CVEs, global ranking, no profile. This is the only fair comparison with CVSS and EPSS sorts. One cutoff, **K = 20**, is used everywhere: metrics, lead time, false negatives, and the Time Machine counter.
- **Metrics:** precision@20 and recall@20 averaged over days; median and distribution of lead time (days before KEV); also AUC-PR of the model.
- **Baselines:** sort by CVSS; sort by EPSS (as of D). For the profile illustrations: EPSS × asset relevance (to isolate what our model adds).
- **Profile-level results:** reported per preset as counts and lead times of the KEV CVEs that hit that profile (small numbers, said so plainly), not as precision@20.
- **Definitions for the report:**
  - False positive = a CVE in our top 20 that does not enter KEV within 90 days.
  - False negative = a CVE that enters KEV but was never in our top 20 before its `dateAdded`.
- **Mandatory failure analysis:** at least two concrete false negatives with an explanation (e.g. exploited the same day it was published, so no signal could exist; product family not matched; little-known product with no PoC and low EPSS).
- **Fixed acceptance cases** (tests and demo, *in addition to* the held-out evaluation, never instead of it). For a preset profile, using real CVEs:
  1. an exploited CVE in a product the profile uses → must rank in the top 20;
  2. a CVE in a product the profile does not use → must rank low, with "not in your products" as the reason;
  3. a severe CVE (CVSS ≥ 9) with no exploitation signal → must rank below case 1, with the reason shown;
  4. an important CVE the system must flag even with a moderate CVSS → must appear in the top 20 with its reasons.
  These run as automated tests under `tests/` and appear in the video's "legitimate case untouched" moment.
- **Replay cases for the video:** picked from the test window by rule (largest lead time, plus one AI-stack case, plus one miss), not hand-picked for looks. Candidate to verify against the KEV feed: Langflow CVE-2025-3248.

## 8. Architecture and tech stack (our calls, the builder can change them)

| Layer | Choice | Why |
|---|---|---|
| Language/tooling | Python 3.12, `uv`, ruff, basedpyright, pytest | Team rules |
| Storage | DuckDB file + Parquet snapshot | Fast point-in-time SQL, zero server |
| ML | LightGBM (monotone constraints), shap, scikit-learn; sentence-transformers only for the stretch meaning links | Small, CPU-friendly, explainable |
| Backend | FastAPI + pydantic; settings in a pydantic `BaseSettings` reading `config/settings.yaml` | Team rules |
| HTTP client | httpx with retry/backoff on 429/5xx | Team rules |
| Frontend | React + Vite + TypeScript; react-force-graph for the map; Recharts for trends | Frontend dev's comfort; good animation |
| LLM | Claude API (swappable); disclosed | Grounded French answers |

**API (backend ↔ frontend contract):**
- `GET /profiles`, `POST /profiles`
- `GET /rank?profile=&as_of=&k=20` → ranked stories with score breakdown
- `GET /stories/{id}?as_of=` → members, sources timeline, SHAP reasons, matched assets
- `GET /trends?profile=&as_of=`
- `GET /graph?profile=&as_of=` → nodes/edges for the map
- `GET /replay/events?profile=&from=&to=` → KEV confirmations with lead times (for the banner and counter)
- `GET /evaluation` → precomputed metrics and misses
- `POST /ask` → `{question, profile, as_of}` → grounded answer with story IDs

**Performance:** precompute rankings for every day of the test window per preset profile, so the Time Machine plays smoothly; live computation only for custom profiles and What-if.

**Repo layout (sketch):** `src/tunihack_ti/{ingest,correlate,model,rank,trends,api}/`, `config/`, `data/snapshot/`, `eval/`, `web/`, `tests/<area>/`, `docs/` (README, DISCLOSURE, report sources).

## 9. Team split and timeline

| Who | Owns |
|---|---|
| ML 1 | F4 model, point-in-time feature builder, reason codes, contested flag, leakage tests |
| ML 2 | F3 correlation, F7 burst detection + backtest, §7 evaluation and `make evidence`, pre-registration, choosing replay cases by rule |
| Backend | F2 ingestion + snapshot, F1 profiles/matching, F5 ranking glue, API, precompute, F10 LLM endpoint |
| Frontend | Ranked list, F6 panel, F8 Time Machine, F9 map, F10 chat UI, F11 filter |

| Time (28→29 Nov) | Milestone |
|---|---|
| 13:00–17:00 | **User interview:** one team member spends 15 minutes with a real sysadmin or IT lead (phone is fine): how they decide what to patch today, what is missing. One quote for the pitch and the report's Relevance section. No personal data recorded beyond their role. |
| 13:00 | Design approved, API contract frozen, repo skeleton, DISCLOSURE.md started, presets frozen, pre-registration committed |
| 17:00 | Snapshot ingested; frontend runs on mocked API JSON |
| 21:00 | Baselines + first model; stories built; real API serving `/rank` |
| 01:00 | Evaluation numbers; Time Machine plays on real data |
| 04:00 | Map, trends, Ask the assistant wired; misses listed; `make evidence` runs clean. F13 only if all of this is done |
| 06:00 | **Feature freeze** |
| 08:00 | Video recorded (≤ 3:00); README done |
| 09:30 | Report on the official template submitted; buffer before 10:00 |
| Before pitch | Deck emailed to ossec@ensi-uma.tn with repo + video links |

## 10. Demo video script (≤ 3:00)

1. **0:00–0:20 The threat:** the raw flood: "1,400 CVEs last month; 120 rated critical. Which ones?"
2. **0:20–0:50 The response:** pick the *AI startup* profile → ranked list of stories, trend strip.
3. **0:50–1:10 Legitimate case untouched:** a CVSS 9.8 in software they don't run sits at the bottom, with the reason.
4. **1:10–2:10 Time Machine:** drag to the replay date, press play, the map animates, the KEV banner fires: "flagged N days before CISA".
5. **2:10–2:35 Rationale:** explanation panel of the top story; flip the language toggle to French once, then Ask the assistant answers in French with story IDs (narration stays in English).
6. **2:35–3:00 Evidence:** metrics vs CVSS/EPSS, plus one miss shown and explained.

## 11. Responsible AI and limitations

- A low rank is not "safe": the UI says so, and the Misses view shows where the model fails. The prototype supports a human decision, it does not replace patching policy.
- KEV is a US-centric, incomplete label; some exploited CVEs never enter it, so our "false positives" may include real threats.
- Right-censoring: the newest CVEs are "not yet" exploited rather than "never". We use a fixed 90-day label and state this instead of building a survival model.
- Product-family matching cannot say a user *is* vulnerable, only that a threat concerns products like theirs.
- NVD retroactive edits can leak future information (§F2); we test for it or state it.
- No personal data; no exploit code is downloaded or shown.
- The LLM can only rephrase the ranked list; uncited answers are blocked.
- Asset matching by name can miss or mismatch products; shown as "probable match".

## 12. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Venue network / API rate limits | Pull the snapshot early; everything runs from it |
| Model doesn't beat EPSS | Report honestly; the value then lies in relevance + correlation + lead time; show EPSS × relevance gain |
| Leakage found late | Drop the leaking feature, rerun eval; never ship a leaking number |
| Map animation too heavy | Static graph per day; keep the Time Machine list and banner |
| LLM unavailable | Hide F10; rest is unaffected |

## 13. Left to the builder

Exact thresholds (CUSUM/EWMA parameters, contested-flag rank gap, similarity for the stretch links, criticality weights), which features get monotone constraints, model hyperparameters, UI styling, the curated AI-tooling product list, the choice of PCA size and embedding model, and the exact test-window dates (fixed before looking at test results).
