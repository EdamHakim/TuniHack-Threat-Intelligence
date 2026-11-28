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

## How it works, step by step

### 1. Collect public data

RASSAD pulls eight public sources into a frozen **snapshot** of Parquet files in `data/snapshot/`, committed to the repo. The demo and the evaluation therefore run offline.

| Source | What we take | What it is for |
|---|---|---|
| CVE.org `cvelistV5` | The publishing organisation's own record: affected products, weakness type (CWE), CVSS as published | The CVEs to rank, and product matching |
| CISA KEV | Which CVEs were confirmed exploited, and the date | **The answer we try to predict**, never an input |
| FIRST EPSS | A daily public estimate of exploitation probability, as it was on each day | Likelihood today, and a baseline |
| PoC-in-GitHub | Link, creation date and fork flag of public proof-of-concept repos. **Never the code** | Early signal; story timeline |
| CISA Vulnrichment | SSVC "automatable" and "technical impact" | Candidate signal |
| CERT-FR, ANCS/tunCERT | Advisory reference, title, dates and CVE IDs (French and Tunisian signals) | Story timeline, regional signal |
| NVD | CVSS score | Only for the "sort by CVSS" baseline |

A scheduled job refreshes the snapshot every 3 hours on a separate branch. The full list, with licences, is in [DISCLOSURE.md](DISCLOSURE.md).

### 2. Remember when each fact became public

Every row stores `first_seen`, the day it became public. Every question RASSAD answers is asked **as of a day D**, and it may only read rows with `first_seen` on or before D. This **point-in-time rule** holds the project together: one piece of future information leaking into a past day would make the Time Machine and the evaluation meaningless. These are the leaks we block on purpose, each with its own test:

- KEV is the answer, so it is never an input.
- CVE records are read from the publisher's own part (the `cna` container) only. CISA's added part (`adp`) carries exploitation and KEV data.
- NVD's CVSS and product data arrive weeks after publication, so they serve only the CVSS baseline.
- EPSS is taken as it was on day D, never today's score.
- Proof-of-concept *star counts* are never used, because stars pile up after exploitation news.

### 3. Link the sources into threat stories

Everything that mentions the same CVE ID becomes one **threat story**: the CVE record, CERT-FR and ANCS advisories, public proofs of concept and the KEV entry. Each story has a timeline ("first seen in CERT-FR, 4 days before NVD"). We tried chaining CVEs that share an advisory, but a CERT-FR bulletin often lists dozens of CVEs, so the stories merged into blobs. One story per CVE is the rule.

### 4. Score and rank

Each day's **pool** is the CVEs published in the last 30 days that are not yet in KEV. Each one gets:

```
score = likelihood × relevance × momentum
```

- **Likelihood:** the chance it enters KEV within 90 days. The target is our own model (F4), which compares four model types and picks the winner on a validation period only. Its reasons come from the model itself (SHAP). On `main` today, the model is still on its own branch, so the **EPSS score as of D** stands in.
- **Relevance:** how much the CVE concerns the reader's products. RASSAD matches the CVE's affected vendor and product names against the product families (`config/families.yaml`), with a small typo-tolerant fallback. The weight is 1.0 for internet-facing, 0.6 for internal and 0.3 for dev-only, halved for a plugin (for example a WordPress plugin rather than WordPress itself). The highest matching weight counts. A CVE in no ticked family scores 0 and moves to the global watch, with the reason "not in your products". Without a profile, relevance is 1.
- **Momentum:** ×1.15 when the CVE's product family or weakness type has an active burst alarm (step 5).

The top 20 are shown, each with its reasons as codes and values. The web app turns those into sentences in English or French. Reasons are never invented text.

### 5. Spot emerging trends

For each product family and each weakness type, RASSAD counts new CVEs per day. It compares the count with a smoothed baseline (EWMA), and raises an alarm when the excess keeps building up (CUSUM). A backtest checks how often an alarm came before a related KEV addition, compared with random days. The alarm settings are tuned on the validation period only.

### 6. The assistant (not built yet)

A planned question-and-answer panel would use an external LLM. It sees only the current ranked list, must cite story IDs, and answers "I don't know from the available data" otherwise. **The LLM never ranks.** Without a key, the panel stays hidden and nothing else changes. Today this part does not exist.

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

All numbers come from code. `uv run python -m tunihack_ti.evaluate --window validate` writes `eval/evidence-validate.md`, and the final `make evidence` adds the test year. None is typed by hand, in this file or anywhere else. While EPSS stands in for the model, the prototype's ranking equals the EPSS baseline by construction. The model is what has to beat it.

## What works today

See [What works and what does not](../README.md#what-works-and-what-does-not) in the README. In short:

- **Works:** the data store, threat stories, ranking, explanation panel, trend alarms, Time Machine, Threat Map, bilingual UI and acceptance tests, all on real data.
- **Not on `main` yet:** the trained model (EPSS stands in) and the assistant.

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
