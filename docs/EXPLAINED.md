# RASSAD explained

A plain-language walkthrough of the whole project for a reader new to it. For how to run it, see the [README](../README.md). For the decisions and why we made them, see [DESIGN.md](DESIGN.md). For the feature list and status, see [FEATURES.md](FEATURES.md). The terms are explained in the [glossary](#glossary) at the end.

## In one paragraph

Every day, over a hundred new software vulnerabilities (CVEs) are published, and only a handful will be used by attackers in the following weeks. RASSAD reads public security feeds and ranks the new CVEs by how likely they are to be **confirmed exploited** (added to the US government's CISA KEV list) within 90 days. It shows a short list of the 20 to watch for the products a reader uses, and every rank carries its reasons, each with a source and a date. Its **Time Machine** can replay any past day using only the data that existed that day. So when it says "we flagged this N days before CISA", that is a measured result, not a claim.

## The problem

- **Too many alerts.** More than 100 CVEs, advisories and exploit releases a day. More and more of them hit AI tooling: LLM servers, agent frameworks and model hubs.
- **Severity is not urgency.** Sorting by severity (CVSS) gives dozens of "critical" items a day. Most of them will never be exploited, and some exploited ones have only moderate severity.
- **No team to sort it out.** The IT lead of a Tunisian SME works alone, with no security team and no budget for commercial threat-intelligence tools.

## Who it is for

- **Main reader:** the IT lead of a small Tunisian company who must decide what to look at first this week.
- **Second reader:** a CERT analyst watching a sector.

The reader describes themselves only by ticking **product families** (for example WordPress, Fortinet VPN or Ollama). Each one is marked *internet-facing*, *internal* or *dev-only*. RASSAD never asks for versions, configurations, code or network details. It says "threats to products like yours", never "you are vulnerable".

Three ready-made profiles ship with the demo (`config/profiles.yaml`, frozen before evaluation):

| Profile | Product families |
|---|---|
| Tunisian e-commerce SME | WordPress, WooCommerce, PHP, MySQL, Nginx, Fortinet VPN, Windows Server |
| AI startup | Ollama, vLLM, LangChain, Langflow, ComfyUI |
| Accounting office | Microsoft Exchange Server, Windows Server, Progress MOVEit Transfer, Citrix NetScaler ADC, Palo Alto PAN-OS |

## What you see on screen

- **Ranked list:** the top 20 threats for the chosen profile. A *global watch* tab holds the threats outside the profile.
- **Explanation panel:** for the selected CVE, the score broken into its parts, the reasons, the matched product families, a timeline of every source that mentioned it (CVE record, CERT-FR or ANCS advisory, public proof of concept, KEV) and links to the public pages. Every fact shows where it came from and when ("EPSS 0.02 · FIRST · 1 Jul 2025").
- **Trend strip:** product families and weakness types (CWEs) with an unusual burst of new CVEs, marked "emerging".
- **Time Machine:** a date slider over the held-out test year (1 Jul 2025 to 30 Jun 2026). Pick a day and the list is rebuilt from that day's data only. Press play to see which flagged CVEs CISA later confirmed, and how many days ahead we were. A toggle shows the plain severity (CVSS) list for the same day next to ours. Another lists our misses.
- **Live Threat Map:** a graph of the profile's product families and the threats around them.
- **AI-stack view, What-if and the mascot:** filter to AI tooling; tick or untick a product family and watch the list re-rank; a small pixel watchman that comments on the day from fixed, translated templates.
- **English and French**, switched with one toggle. Source texts (CVE descriptions, French advisories) stay in their own language.

## How it works, in detail

RASSAD is a pipeline of small parts. Each part answers one question **as of a day D**, and each lives in its own folder under `src/tunihack_ti/`:

```mermaid
flowchart LR
  F["8 public feeds"] --> I["ingest<br/>first_seen on every row"]
  I --> S[("store<br/>snapshot, as of D")]
  S --> C["correlate<br/>threat stories"]
  S --> T["trends<br/>burst alarms"]
  S --> R["rank<br/>likelihood × relevance × momentum"]
  T --> R
  C --> A["api<br/>FastAPI"]
  R --> A
  S --> E["evaluate<br/>evidence + Time Machine events"]
  R --> E
  E --> A
  A --> W["web<br/>React, EN / FR"]
```

The sections below follow that path. A running example, **CVE-2025-3248**, a remote-code-execution flaw in Langflow (an AI-agent builder), shows what each part does. All its values were read from the committed snapshot, and the acceptance tests (`tests/acceptance/`) check the same CVE.

### 1. Collecting the feeds (`ingest`)

`uv run python -m tunihack_ti.ingest` downloads each source, loads it into a DuckDB database, and exports one Parquet file per table to `data/snapshot/`. Downloads run in parallel. They retry with back-off on network errors, rate limits (HTTP 429) and server errors (5xx), and write through a temporary file, so a half-downloaded file is never used. The history starts on **7 Mar 2023**, the day EPSS v3 launched.

The most important decision here is which date becomes each row's `first_seen`: the day that fact became public.

| Source (file) | What we keep | `first_seen` is… | What we deliberately skip |
|---|---|---|---|
| CVE.org `cvelistV5` (`cve.parquet`) | The publishing organisation's (CNA's) record: vendor and product names, CWE, CVSS and its version, publisher, description | The publication date (`datePublished`) | The `adp` part that CISA adds later. It holds exploitation and KEV data, which would leak the answer. Records never published (rejected or reserved) are dropped |
| CISA KEV (`kev.parquet`) | CVE, vendor, product, ransomware flag | The date CISA added it (`dateAdded`) | Nothing, but it is **only the label**: no ranking input ever reads it |
| FIRST EPSS (`epss.parquet`) | The score and percentile as published that day, plus the EPSS model version | The score date | Today's score. Each CVE's daily scores are kept only for its first 30 days, the window in which it can be ranked |
| PoC-in-GitHub (`poc.parquet`) | Repo link, creation date, fork flag | The repo's creation date | The code (we never clone or open the repos) and the star count, which grows after exploitation news |
| CISA Vulnrichment (`ssvc.parquet`) | SSVC "automatable" and "technical impact" | The assessment's timestamp | SSVC "exploitation", which is partly derived from KEV |
| CERT-FR (`advisory.parquet`) | Reference, French title, dates, listed CVE IDs, link | The **latest** revision date, because a revision can add CVEs | Solution text |
| ANCS / tunCERT (`advisory.parquet`) | The same fields, read from the site's HTML (it has no API) | The latest date on the bulletin page | Solution text |
| NVD (`nvd_cvss.parquet`) | Today's CVSS base score and version | The publication date | Product (CPE) data. NVD adds both weeks later, so this file serves **only** the "sort by CVSS" baseline |

**The example.** CVE-2025-3248 was published on **7 Apr 2025** by VulnCheck. Its record names vendor `langflow-ai` and product `langflow`, with weakness CWE-306 (missing authentication) and CVSS 9.8. Two public proof-of-concept repos appeared on 10 Apr. CISA added the CVE to KEV on **5 May 2025**. Its SSVC row is dated 15 Aug 2025, *after* the KEV date, so using it as a signal for April would have leaked the future.

**Keeping it fresh.** `ingest --update` runs every 3 hours in GitHub Actions and adds only new rows. It never overwrites a stored row, so each row keeps the version first seen. Each source is a separate step: one failing source is written to `RUN.md` and the others go on. The result is pushed to the `data/daily-snapshot` branch. Organisations sometimes edit a CVE record after publishing it. We can date those edits only from the first update run (28 Nov 2026) onward, so the evidence file reports how many scored records were edited later.

### 2. Reading the past exactly (`store`)

`store` is the **only** module that talks to the database; nothing else imports DuckDB. The API and the evaluation load the Parquet snapshot into an in-memory DuckDB at start-up, which takes about 10 to 30 seconds. Every read takes a day D and sees only rows with `first_seen` on or before D. Three queries do most of the work:

- **The pool on D:** CVEs first seen in the 30 days ending on D (D−29 to D) and **not** already in KEV on D. A CVE CISA has already confirmed is no longer a forecast, so it leaves the pool.
- **EPSS as of D:** for each pool CVE, the latest EPSS row dated on or before D.
- **CVSS for the baseline:** today's NVD score where NVD has one, otherwise the CNA's own score. This is used only for the CVSS baseline.

**The example on 15 Apr 2025.** The pool holds 4,529 CVEs, and CVE-2025-3248 is one of them (8 days old, not yet in KEV). Its EPSS as of that day is 0.80 (percentile 0.99). Each day it holds the value FIRST published that day: 0.0005 on 8 to 10 Apr, 0.089 on 11 Apr (the day after the first public proofs of concept), 0.69 on 14 Apr and 0.80 on 15 Apr.

Each point-in-time rule has a **leakage test** under `tests/`. They check that a read as of D never returns a row first seen after D.

### 3. Linking sources into threat stories (`correlate`)

A **threat story** gathers everything public by D that mentions one CVE ID:

- the CVE record, linked to cve.org;
- CERT-FR and ANCS advisories that list it;
- each public proof-of-concept repo;
- the KEV entry, once it exists, linked to the CISA catalogue.

The items are sorted by date into a **timeline**. If an advisory or a proof of concept appeared *before* the CVE record itself, the story notes a **lead**: which source saw it first, and by how many days.

The story ID is the CVE ID: one story per CVE. We tried merging CVEs that share an advisory, but a CERT-FR bulletin lists many CVEs at once (on the order of 45 on average), and the stories merged into large, unstable groups.

**The example on 15 Apr.** The story has three items: the CVE record (7 Apr) and two proof-of-concept repos (10 Apr). There is no lead, since the record came first. By 5 May, the KEV entry and a third repo have joined the story.

### 4. Matching products to the reader (`rank`, relevance)

The reader's profile is a list of product families, each tagged internet-facing, internal or dev-only. `config/families.yaml` (frozen) says how to recognise each family in a CVE record. It was written from family names and **training-window CVEs only**. It has two kinds of rule:

- **core** rules for the product itself, for example `{vendor: langflow}` or `{product: langflow}`;
- **plugin** rules for add-ons, for example any product containing `wordpress` that is not WordPress itself.

A rule holds when one of the record's vendor names contains the rule's vendor text and one of its product names contains the rule's product text, ignoring case. Records list vendors and products without pairing them, so any vendor can pair with any product. A rule with only one of the two checks only that one. If nothing matches exactly, a **typo fallback** allows one edit (a swapped pair of letters counts as one), but only for terms of 6 or more characters. So "NetSclaer" still finds NetScaler, while short names such as "php" never match loosely. Matching reads names only, never versions: it is not an audit.

**Relevance** is the highest weight among the matched families:

| Criticality | Weight | As a plugin (×0.5) |
|---|---|---|
| internet-facing | 1.0 | 0.5 |
| internal | 0.6 | 0.3 |
| dev-only | 0.3 | 0.15 |

A CVE that matches none of the ticked families gets relevance 0. It goes to the **global watch** tab with the reason "not in your products". In the global ranking (no profile), relevance is 1 for every CVE. Separately, any CVE that matches an AI-tooling family (Langflow, Ollama, vLLM, LangChain, ComfyUI, MLflow, Gradio) gets the **AI-stack** tag, whatever the reader ticked.

**The example.** The vendor `langflow-ai` contains `langflow`, so the CVE matches the Langflow family. In the *AI startup* profile, Langflow is internet-facing, so the relevance is **1.0**. The CVE also gets the AI-stack tag.

### 5. Spotting bursts (`trends`)

For every product family and every CWE, RASSAD counts the CVEs **published** each day, over the 90 days up to D. It never reads KEV here. On each series:

1. An **EWMA** (exponentially weighted moving average, weight 0.2) tracks the normal daily count. Each day is compared with the baseline *from before* that day, so a spike cannot absorb part of itself into its own baseline.
2. A one-sided **CUSUM** adds up how far each day exceeds that baseline, minus an allowance of 0.5 a day. It falls back to 0 when counts are normal.
3. An **alarm** is active on D when the CUSUM reaches **4.0** and D itself has at least **3** new CVEs. The alarm records when the burst began and its strength: today's count divided by the baseline (at least 0.5).

The settings live in `config/settings.yaml` and are tuned on the validation window only. A CVE is **emerging** on D when one of its matched families, or one of its CWEs, has an active alarm. Its score then gets a **momentum** bonus of **×1.15**; otherwise momentum is 1.

**Backtest.** An alarm counts as a *hit* when a CVE of that family or CWE, published during the burst, enters KEV within 90 days after the alarm. The same test is run on random days to get a base rate. *Lift* = hit rate ÷ base rate, and a lift near 1 means the alarms do no better than chance. The results are in the evidence file.

**The example.** On 15 Apr 2025, neither Langflow nor CWE-306 has an active alarm, so the momentum is **1.0**.

### 6. Scoring and ranking (`rank`)

```
score = likelihood × relevance × momentum
```

**Likelihood** comes from a pluggable *likelihood source*, chosen by `rank.likelihood` in `config/settings.yaml`:

- **The F4 model** (`likelihood: model`, the default; see step 7), read from `data/model/scores.parquet`.
- **EPSS as of D**, on any day with no model scores, for example on a machine without that file.

For a profile, the ranker:

1. scores every CVE in D's pool;
2. puts the CVEs that match at least one ticked family in the main list, sorted by score, and keeps the **top 20**;
3. puts the rest in the **global watch**, sorted by likelihood, also top 20.

Without a profile, the whole pool is sorted by score. That global top 20 is the **headline ranking** we evaluate.

Each ranked CVE carries its **reasons** as codes with a value, a source and a date, never as prose:

| Code | Value | Source |
|---|---|---|
| `epss` | The EPSS score used | FIRST, on the day it was published |
| `matched_family` | The family it matched | CVE.org, the publication date |
| `not_in_your_products` | — | CVE.org |
| `ai_stack` | yes | CVE.org |

The web app turns each code into a sentence in English or French, from templates in `web/src/i18n/`. Rankings are computed when first asked for, then cached in each API worker. With the model, reasons become its top 3 SHAP factors, and a **contested** flag will mark CVEs where CVSS, EPSS and our score strongly disagree. Today that flag is always off.

**The example.** On 9 Apr, CVE-2025-3248 is **#11 of 14** matched CVEs in the AI startup's list, with EPSS 0.0005. On **11 Apr**, when EPSS jumps to 0.089, it is **#1**, and it is still #1 on 15 Apr. On 15 Apr its score is 0.80 × 1.0 × 1.0 = **0.80**, and the next CVE scores 0.007. Its reasons read: EPSS 0.80 · FIRST · 15 Apr 2025; matches Langflow · CVE.org · 7 Apr 2025; AI stack. CISA confirmed it on 5 May, **24 days** after it reached #1.

The same day shows the other acceptance cases:

- **Next.js (CVE-2025-29927).** It has a high EPSS, but the AI startup doesn't run Next.js, so it tops the *global watch* instead, with the reason "not in your products".
- **vLLM (CVE-2024-11041).** It has CVSS 9.8 but no exploitation signal. It sits at #3 with a score of 0.003, far below Langflow.

With EPSS standing in, the example shows the **pipeline**, not the model's skill: here EPSS itself did the early warning. Reproduce it with:

```bash
curl "http://localhost:8000/rank?profile=ai-startup&as_of=2025-04-11"
```

### 7. The exploitation model (F4)

The model is the likelihood source (`rank.likelihood: model`); where its scores (`make model`, ~4 h) are not on the machine, the ranking falls back to EPSS. Its design is in `docs/superpowers/specs/2026-11-28-f4-exploit-model-design.md`, with the boosted-model rerun in `docs/superpowers/specs/2026-11-29-f4-fair-gbm-rerun-design.md`. In short:

- **Inputs, all as of D:**
  - the EPSS percentile, its 7-day change and its maximum so far, plus the EPSS model version;
  - the CNA's CVSS and the CWE (top 12, plus "other" and "missing");
  - the number of non-fork proof-of-concept repos and of advisories;
  - how many KEV entries the vendor had *before* D;
  - the AI-stack flag;
  - the CVE's age in days.
- **Never used as inputs:** KEV, SSVC (the example's SSVC row shows why), NVD enrichment, PoC stars and the description text, because publishers edit descriptions after exploitation.
- **Missing values stay missing:** an explicit "missing" marker, never a filled-in number.
- **Eight models are compared:** logistic regression, random forest, and LightGBM and XGBoost each three ways (rare positives weighted up, unweighted, and ranking within each day). Each is trained on every 5th pool day up to 2 Oct 2024, so that no training label reaches into 2025. The step of 5 days cycles through the weekdays.
- **Monotone constraints:** in LightGBM and XGBoost, monotone constraints make sure that more proofs of concept, more advisories, a higher EPSS or more past vendor KEV entries can only raise the score.
- **The winner** is the model with the best mean daily precision@20 on the validation window. It is refit on data up to 1 Apr 2025, so its 90-day labels are known before the test year starts.
- **Scores are precomputed** for every day. Each day's top-3 **SHAP** factors become the reasons.
- **Result (validation window):** the random forest wins with precision@20 0.052 (95% week-block interval 0.034–0.070), against EPSS 0.039 and CVSS 0.014; the full table is in `eval/model_selection.json`. The random forest has no monotone constraint, so an extra advisory can occasionally lower a score.

### 8. Replaying the past (`evaluate.replay` and the Time Machine)

`uv run python -m tunihack_ti.evaluate.replay` (about 20 minutes) runs the real ranker for four readers: the global ranking and the three presets. It covers every day of the test window, plus the 90 days before it. For each KEV addition in the test window, it asks two questions:

- Was this CVE in the reader's pool during the 90 days before CISA added it? If not, nobody could have been warned, and it does not count.
- If it was: what was the **first day it reached the reader's top 20**? The gap to the KEV date is the **lead time**. A CVE that never reached the top 20 is a **miss**.

The ranker sees only data public on each day; only the KEV dates look ahead, and only to grade. The output is `eval/replay-test.json`, served by `GET /replay/events`. The Time Machine loads the whole test year once per profile. Then, as you drag the slider:

- it asks `/rank` for that day's list;
- it shows the banner "flagged N days before CISA" on the day a flagged CVE enters KEV;
- it keeps a running days-ahead counter;
- it can list the misses.

### 9. Serving it (`api`) and showing it (`web`)

**The API.** The FastAPI server loads the snapshot once at start-up and answers:

| Endpoint | Returns |
|---|---|
| `/profiles` | The preset profiles |
| `/families` | The family vocabulary. `POST /profiles` rejects unknown names; added profiles live in memory only |
| `/rank` | A day's ranking: global, for a profile, or with `baseline=cvss` |
| `/stories/{id}` | One story with its timeline |
| `/trends` | The active alarms |
| `/graph` | The nodes and links of the Threat Map |
| `/replay/events` | The Time Machine events |
| `/evaluation` | The evidence |
| `/ask` | A grounded answer citing stories from the ranked list (503 without an LLM key) |

The ranking, story, trends and graph endpoints require `as_of`. Dates in the future are refused. Every value in a response carries its source and date.

**The web app.** It is a single page in React and Vite. Its state (profile, day, selected story) is kept in the URL, so a view can be shared as a link. All text comes from `en.json` or `fr.json`. Missing data shows as "unknown" and is never filled in.

## How we measure it

The rules were committed to git **before** anyone looked at the test results; the commit timestamp is the proof.

- **Time split:** train up to 31 Dec 2024, validate 1 Jan to 30 Jun 2025, test 1 Jul 2025 to 30 Jun 2026.
- **Label:** a CVE is positive on day D if it enters KEV within the 90 days after D.
- **Headline:** the global ranking (no profile), top **K = 20** each day.
- **Metrics:** precision@20, recall@20, median lead time before KEV and AUC-PR, with confidence intervals (week-block bootstrap), an oracle ceiling, and a list of misses with explanations.
- **Baselines:** sort by CVSS; sort by EPSS as of D.
- **Success bar:** beat both baselines on precision@20. We report the real numbers whatever they are.
- **The test year is scored once**, by the model chosen on validation.
- **Four fixed acceptance cases** on real CVEs run as automated tests (`tests/acceptance/`). For example, on 15 Apr 2025 for the AI startup, an exploited Langflow CVE must reach the top 20. A Next.js CVE, which the profile doesn't use, must rank low with the reason "not in your products". A CVSS 9.8 vLLM CVE with no exploitation signal must rank below the Langflow one.

All numbers come from code. `uv run python -m tunihack_ti.evaluate --window validate` writes `eval/evidence-validate.md`, and the final `make evidence` added the test year on 29 Nov 2026 (`eval/evidence-test.md`). None is typed by hand, in this file or anywhere else. Where the model's scores are missing and EPSS stands in, the prototype's ranking equals the EPSS baseline by construction. The results, the false positives and four explained misses are in [EVIDENCE.md](EVIDENCE.md).

## What works today

See [What works and what does not](../README.md#what-works-and-what-does-not) in the README. In short:

- **Works:** the data store, threat stories, the trained model, ranking, explanation panel, trend alarms, Time Machine, Threat Map, bilingual UI and acceptance tests, all on real data. The assistant and story briefs work when an LLM key is set.
- **On a fresh clone:** the model's scores are not committed (too large), so the ranking uses EPSS until `make model` rebuilds them.

## What RASSAD will never do

The project sits in the **Threat Intelligence** track: it anticipates and prioritises threats from outside signals. So it never:

- decides whether a message, link or file is malicious (Detection track);
- reads anyone's code, configuration or software versions (Smart Auditing track);
- blocks anything (Protection track);
- handles incidents (Response track);
- gives remediation steps or "what if you don't patch" scenarios.

It also never downloads or shows exploit code (proofs of concept are metadata only), never uses personal data, and never says "threat detected" or "you are vulnerable".

## Limits

- **A low rank does not mean safe.** RASSAD supports a human decision and lists its own misses.
- **KEV is US-centric and incomplete.** Some real threats never reach it, so some "false positives" may be real.
- **The newest CVEs are "not yet" exploited, not "never".** Their 90 days are still running.
- **Product-family matching is coarse.** It can say "threats to products like yours", never whether a given machine is affected.
- **Publishers edit their CVE records.** Edits made before the snapshot's history began cannot be dated, and the evidence file reports how many there are.

## Glossary

| Term | Meaning |
|---|---|
| **CVE** | A public ID for one software vulnerability, e.g. CVE-2025-3248 |
| **CNA** | The organisation that publishes a CVE record, often the vendor itself |
| **CVSS** | A 0–10 severity score: how bad it would be, not how likely |
| **EPSS** | FIRST's daily estimate of the probability a CVE is exploited in the next 30 days |
| **KEV** | CISA's Known Exploited Vulnerabilities catalog: CVEs confirmed exploited in the wild, with the date added |
| **SSVC** | CISA's decision labels, e.g. whether an attack can be automated |
| **CWE** | A weakness type, e.g. CWE-78, OS command injection |
| **PoC** | A public proof-of-concept exploit; we keep only its link and date |
| **Point in time / as of D** | Using only data that was public on day D |
| **precision@20** | Of the 20 CVEs shown on a day, the share that entered KEV within 90 days |
| **recall@20** | Of the CVEs that entered KEV, the share that appeared in the top 20 |
| **AUC-PR** | One number for ranking quality across all cut-offs, suited to rare positives |
| **Lead time** | Days between our flag and CISA's confirmation |
| **EWMA / CUSUM** | A smoothed daily baseline, and a running sum of excess over it that triggers an alarm |
| **SHAP** | A method that splits a model's score into each input's contribution; the source of model reasons |
