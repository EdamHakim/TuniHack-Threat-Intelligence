# Evidence: results on unseen cases, and where we fail

This page explains the numbers. It does not produce them: every number comes from a file written by code.

- `eval/evidence-test.md` and `eval/evidence-test.json`: the test window, scored once on 29 Nov 2026 by `make evidence` with the F4 model.
- `data/model/scores.parquet`: the model's daily rank, likelihood and top 3 reasons per CVE, written by `make model`. The per-case values below are read from it. It is not committed (142 MB, over GitHub's file limit), so `make model` rebuilds it (~4 h).

## How we tested

- **Unseen data.** We fixed the time split before training: train up to 2024-12-31, validate 2025-01-01 → 2025-06-30, test 2025-07-01 → 2026-06-30. The model and its settings were chosen on the validation window only. The test window was scored once, and a rerun is refused while `eval/evidence-test.json` exists.
- **Point in time.** On each day D the model sees only rows that were public on or before D. KEV is the label, never a feature.
- **Daily task.** Every day, rank the CVEs published in the last 30 days that are not in KEV yet. A CVE is positive on D when CISA adds it to KEV within the next 90 days.
- **Metrics at K = 20.** Precision@20 over all 365 days, recall@20 over the 360 days with at least one positive, AUC-PR, median lead time before KEV. Intervals come from a week-block bootstrap.
- **Baselines.** Sort by CVSS; sort by EPSS as of D.

## Results on the test window

| Ranking | precision@20 [95% CI] | recall@20 [95% CI] | AUC-PR | median lead (days) | positives flagged |
|---|---|---|---|---|---|
| **prototype (F4 model)** | **0.039** [0.031, 0.049] | **0.183** [0.141, 0.233] | **0.015** | 8.0 | **60 / 134** |
| sort by EPSS | 0.029 [0.020, 0.041] | 0.141 [0.095, 0.190] | 0.012 | 13.0 | 21 / 134 |
| sort by CVSS | 0.024 [0.013, 0.036] | 0.070 [0.043, 0.101] | 0.007 | 21.0 | 10 / 134 |
| oracle ceiling | 0.245 | 1.000 | 1.000 | — | — |

**What this says:**
- The pre-registered success bar (beat both baselines on precision@20) is met. The model catches 60 of the 134 CVEs that CISA later confirmed exploited, nearly three times as many as EPSS (21).
- **Precision is low in absolute terms.** 0.039 means fewer than one real hit in the top 20 on an average day. Exploited CVEs are rare: even a perfect ranking (the oracle) reaches only 0.245, because on average fewer than 5 of the 20 slots can hold a positive.
- **Our lead time is the shortest of the three.** The model finds more exploited CVEs, but it tends to flag them later: median 8 days before KEV, against 13 for EPSS and 21 for CVSS.
- The intervals of the model and EPSS overlap, so the precision gain over EPSS is not certain.

## False positives: ranked high, never confirmed exploited

The model put 10 CVEs in its top 20 for 26–30 days each without a KEV entry within 90 days (full list in `eval/evidence-test.md`). Two examples:

- **CVE-2025-25256** (CVSS 9.8, CWE-78 OS command injection). Rank 1 on 12 Aug 2025, its first day, and in the top 20 for 30 days. Its reasons were the CVSS, the CWE and "EPSS unknown": a critical command-injection bug with no exploitation evidence yet. EPSS reached 0.248 during the window, so other signals also judged it risky. It never entered KEV.
- **CVE-2025-55184** (CVSS 7.5). Rank 6 on 13 Dec 2025, in the top 20 for 27 days. Its top reason was 5 public proof-of-concept repositories. Public proofs of concept raise the score, but many never lead to confirmed exploitation.

Some of these "false positives" may be real threats. KEV is US-centric and incomplete, and it only lists exploitation that CISA confirmed. We count them as errors anyway, because that is the label we fixed in advance.

## False negatives: exploited CVEs we missed

74 of the 134 positives never reached the top 20. Four cases, with the model's own reasons on its best day:

1. **CVE-2026-49869: missed by a hair, on day 0.** CVSS 10.0. Rank 21 of 7,873 on 26 Jun 2026, the day it was published. Its likelihood was 0.603; rank 20 that day was 0.607. Its reasons: CVSS 10, EPSS still unknown, age 0 days. A brand-new CVE has no EPSS, no proof of concept and no advisories yet, so the model can only lean on severity. The test window ended four days later, so it had little time to climb.
2. **CVE-2025-20352: exploited before the signals arrived.** CVSS 7.7. In the pool for only 5 days (24–28 Sep 2025); CISA added it on 29 Sep. Best rank 25, on 28 Sep. EPSS was 0.002 on that day and one proof of concept appeared on 25 Sep. When a CVE is already exploited at disclosure, the public signals the model learns from (EPSS, proofs of concept, advisories) lag behind CISA's own confirmation. A 3-day lead is not enough to build them.
3. **CVE-2026-33634: same pattern, faster.** CVSS 9.4. Published 23 Mar 2026, in KEV on 26 Mar. Best rank 39 on 25 Mar, with EPSS 0.000 and one proof of concept seen that day. Rank 20 needed a likelihood of 0.641; it had 0.576.
4. **CVE-2026-20230: strong signals, still just short.** CVSS 8.6, EPSS 0.204, 2 proofs of concept, and a vendor with 92 earlier KEV entries. Rank 22 on 23 Jun 2026, two days before CISA added it, with likelihood 0.549 against 0.555 at rank 20. A fixed cut-off of 20 drops borderline cases like this; on busy days the 20 slots fill with other high-signal CVEs.

**The common thread:** the model needs time for public signals to build up. It misses CVEs that are exploited at or right after disclosure, before EPSS, proofs of concept or advisories exist. This also explains the short median lead time. A low rank does not mean safe.

## Known weaknesses of the evaluation

- **CNA records can change after publication.** We use the CVE.org record as it is in the snapshot, not as it was on day D. For 45,228 pool CVEs, the CNA edited the record after a day on which it was scored (count in `eval/evidence-test.md`). An edit can add a CVSS or CWE that did not exist on D. We report the count; we did not measure the effect on the metrics.
- **Right-censoring.** CVEs near the end of the window had less time to enter KEV, so some of them count as negatives too early.
- **One label source.** KEV decides what counts as exploited. Exploitation it never records counts against us as a false positive.
