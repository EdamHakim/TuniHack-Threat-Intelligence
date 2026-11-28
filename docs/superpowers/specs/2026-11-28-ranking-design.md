# F5 ranking for a profile: design

Issue #6 · 28 Nov 2026 · status: draft for approval

## Intent

F5 turns the point-in-time store into the list the reader sees. For a day D and an optional profile, it returns the threats to watch first, each with a score breakdown and reasons. The ranking without a profile is the headline evaluation number. The ranking with a profile is the demo: "threats to products like yours".

## Goals

- **Score:** `likelihood × relevance × momentum`, as in FEATURES.md F5.
- **Profile view:** `GET /rank?profile=&as_of=&k=` fills `RankResponse`. `stories` holds the top K matched stories by score. `global_watch` holds the top K non-matching stories by likelihood, each with the reason code `not_in_your_products`.
- **Global view:** with no profile, `GET /rank` fills `GlobalRankResponse` with the top K pool CVEs by likelihood alone.
- **Story detail:** `GET /stories/{id}?as_of=` fills `StoryDetail` from F3's `build_story` plus the story's global score.
- **Acceptance:** the four acceptance cases (FEATURES.md E2) can be written against this code. Case 2 needs the `not_in_your_products` reason, and case 3 needs CVSS to play no part in the score.

## Non-goals

- **The model:** F4 (#5, EdamHakim) builds it. F5 must not wait for it or build on its unmerged code.
- **Trend bonus:** that's F7. Momentum is a fixed 1.0 until then.
- **Precomputing every test day:** that's F8. It calls the same ranking function once per day.
- **Contract changes:** none. The shapes in `api/schemas.py` stay as they are, because the frontend (PR #40) already uses them.

## Anti-goals

- **No audit:** matching only reads CNA `vendors` and `products` strings from the CVE record. It never asks the reader for versions and never says "you are vulnerable".
- **No leakage:** nothing reads rows with `first_seen > D`. KEV only removes CVEs from the pool and is never a feature. NVD CVSS is never used.
- **No tuning on the test window:** the alias file is written now, from family and project names plus training-window CVEs, and frozen like `profiles.yaml`.

## Constraints

- **Storage:** all reads go through `Store`, because nothing else may touch DuckDB. New queries become new `Store` methods.
- **Frozen values:** K = 20 (`settings.k`), pool = CVEs published in the 30 days up to D (`settings.pool_days`), not in KEV on D.
- **Settings:** come from `config/settings.yaml` through `get_settings()`. The criticality weights already live in `profiles.WEIGHTS`.
- **Output:** the backend sends reason codes and values only. The frontend writes the sentences, in English and French.

## Approaches

- **A) Rank on request (chosen).** A `rank` module reads the pool and EPSS for D through the store, matches families in Python, then scores. The API calls it, with a cache for each `(as_of, profile)`. F8 calls the same function once per day to precompute. It's the least code, it's easy to test, and F4 drops in without anything being rebuilt.
- **B) Precompute every test day now.** Replay is fast from day one, but every change to the model or the aliases means rebuilding 365 days. That work belongs to F8.
- **C) Do everything in SQL.** The alias rules become `ILIKE` clauses. It's fast, but rapidfuzz can't run in SQL, and per-family reasons are harder to test.

## Decisions

### Likelihood plug-in point

- **Interface:** an `ABC` `LikelihoodSource` with one method, which takes D and the pool CVE IDs and returns, for each CVE, a likelihood (or `None` when unknown) plus its reason codes. A registry and a factory live in their own module.
- **Now:** one implementation, `epss`, which uses the latest EPSS row with `first_seen ≤ D`. Its reason code is `epss` with the value, the source `FIRST` and the score date.
- **Later:** F4 registers its model under a new name, and the source to use is chosen in settings.

### Family matching

- **Alias file:** `config/families.yaml` has one entry per family that appears in any preset profile (16 distinct families; Windows Server is in two presets). It's frozen once committed, with the same header as `profiles.yaml`.
- **Unknown families:** a profile family with no entry in `families.yaml` matches nothing. Rejecting such families on `POST /profiles` is #25, a separate ticket.
- **Records edited after D:** the `cve` table keeps only the latest CNA edit, so its `vendors`/`products` may be newer than D. AGENTS.md covers this case: when no history exists, use the record and report how many changed. So matching uses the stored record, and the ranking counts the pool records with `date_updated > D` so that E1 can report the number.
- **Rules:** each entry has `core` rules and optional `plugin` rules. A rule is a case-insensitive "contains" test on vendor and/or product, for example Windows Server = vendor contains `microsoft` and product contains `windows server`.
- **A CVE matches a family** when any of its vendor strings and any of its product strings satisfy a rule. rapidfuzz is a fallback for typos (e.g. the CNA string "NetSclaer") above a fixed score threshold.
- **Plugins** are third-party products for WordPress or WooCommerce, i.e. the product name contains `wordpress` or `woocommerce` and the vendor isn't WordPress or WooCommerce itself. They count for that family at **×0.5** relevance. Plugin threats still appear in the main list, but a core CVE with the same likelihood ranks above them.
- **Family calls:**
  - "Fortinet VPN" = Fortinet FortiOS + FortiProxy, since the SSL VPN is part of FortiOS.
  - "PHP" = vendor `PHP Group` only, not apps written in PHP.
  - AI families (Ollama, vLLM, LangChain, Langflow, ComfyUI) use the projects' own vendor and org names, because none has CVEs before 2025.

### Relevance and score

- **Relevance:** the highest of `WEIGHTS[criticality] × (0.5 if plugin else 1.0)` across the profile's matched assets. With no match, relevance = 0.
- **Score:** `likelihood × relevance × momentum`, with momentum = 1.0. The `ScoreBreakdown` carries all four numbers.
- **Pool:** only CVEs with a CVE.org record (`cve` table), as the frozen pool definition says. IDs seen only in advisories or PoCs are not in the pool, but `/stories/{id}` still serves them.
- **Unknown likelihood** (EPSS not published yet for a brand-new CVE) is never filled in. Those CVEs stay in the pool and rank after every known one. The reason is `epss` with the value `None`, which the UI shows as "unknown". The contract has `likelihood` and `score` as plain floats, so those two carry `0.0` as a sort key. The reason code, not that number, is what the UI displays. (My call; changing them to `float | None` would change the contract.)
- **Ties** are broken by CVE ID, so a day's ranking is always the same.

### Output fields

- **Reasons:** the likelihood source's reasons, plus `matched_family` (value = family name, or `family (plugin)`) or `not_in_your_products`. Until F4 lands, that means at most 2 reasons.
- **Flags:** `contested = False` and `emerging = False` until F4 and F7 provide them.
- **`matched_families`:** the names of the matched profile families.
- **Title:** the CVE record's first vendor and product ("Fortinet FortiOS"). When there's no CVE record yet, it's the first advisory's title in its original language, and failing that the CVE ID.
- **`/stories/{id}` with no profile parameter:** this returns the story with its *global* score (relevance 1.0, no matched families). Adding a profile parameter would change the contract, so it isn't done here. For a CVE outside the 30-day window, the likelihood is its latest EPSS row on or before D, and the reason carries that row's date, so a stale score is visibly dated. When there's no row at all, the reason shows "unknown". (My call.)

### Caching

- **On request:** results are cached in memory per `(as_of, profile_id)` with a bounded LRU. This is a shortcut with a known limit: it's per worker and lost on restart, and F8 replaces it with precomputed days.

## Left to the builder

- **Module layout** inside `src/tunihack_ti/rank/` (`schema.py`, `families.py`, `likelihood.py`, `ranking.py`, or similar, following the one-file-per-concern rule).
- **The rapidfuzz scorer and threshold**, with a test showing that "NetSclaer" matches and a near-miss does not.
- **The exact `Store` methods** for the pool and EPSS as of D, each with a leakage test.
- **How the API loads the store** (once, from the snapshot) and how tests inject a small in-memory store.
