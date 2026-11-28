# Data notice

The Parquet files in this folder are built by `uv run python -m tunihack_ti.ingest` from public data. No personal data.

| File | Source | Terms |
|---|---|---|
| `cve.parquet` | CVE.org `cvelistV5`, `cna` container only | CVE® data, Copyright © The MITRE Corporation. Copied under the CVE Program Terms of Use: https://www.cve.org/Legal/TermsOfUse |
| `kev.parquet` | CISA Known Exploited Vulnerabilities catalog | CC0 1.0: https://www.cisa.gov/sites/default/files/licenses/kev/license.txt |
| `epss.parquet` | FIRST Exploit Prediction Scoring System (EPSS) daily history | Free to use. Attribution: EPSS scores by FIRST, https://www.first.org/epss/ |
| `poc.parquet` | PoC-in-GitHub index (nomi-sec), metadata only: repo URL, creation date, fork flag | CC0 1.0: https://github.com/nomi-sec/PoC-in-GitHub |
| `ssvc.parquet` | CISA Vulnrichment, SSVC `Automatable` and `Technical Impact` only | CC0 1.0: https://github.com/cisagov/vulnrichment |
| `nvd_cvss.parquet` | NVD CVE JSON 2.0 feeds, CVSS base score only (CVSS baseline) | This product uses data from the NVD API but is not endorsed or certified by the NVD. |
| `advisory.parquet` | CERT-FR (https://cert.cyber.gouv.fr) and ANCS/tunCERT (https://www.ancs.tn): reference, title, dates, CVE IDs, link | CERT-FR: Licence Ouverte / Etalab 2.0. ANCS: © ANCS, facts and links only |

The EPSS file keeps a CVE's daily scores only during its first 30 days after publication (the ranking pool).

## What each file holds and why we need it

Every file has a `first_seen` date: the day that row became public. A query "as of" a day D only reads rows with `first_seen` on or before D. That is how the Time Machine and the evaluation avoid using information from the future.

| File | One row per | Main columns | Why we need it |
|---|---|---|---|
| `cve.parquet` | CVE | `vendors`, `products`, `cwes`, `cvss_score`, `cvss_version`, `assigner`, `description` | The list of CVEs to rank. It also gives the features that existed on publication day: affected products (to match a reader's product families), weakness type (CWE), the CNA's CVSS score and who published it. We read only the `cna` part of each record, because the `adp` part added by CISA contains KEV and exploitation data, which would leak the answer. |
| `kev.parquet` | CVE added to KEV | `vendor`, `product`, `ransomware` | **The label, never a feature.** A CVE counts as positive on day D if CISA adds it to KEV within the next 90 days. KEV entries added before D are also used to count how often a vendor or product was exploited in the past. |
| `epss.parquet` | CVE and day | `epss`, `percentile`, `model_version` | FIRST's daily estimate of exploitation probability, as it was on each day. It is a model feature and the "sort by EPSS" baseline. `model_version` is kept because EPSS v4 replaced v3 on 17 Mar 2025 and scores are not comparable across versions. |
| `poc.parquet` | public proof-of-concept repo | `url`, `fork` | A strong early signal: a public PoC often comes before exploitation. We keep only the repo link, its creation date and the fork flag, never the code, and never the star count, since stars grow after exploitation news. |
| `ssvc.parquet` | CVE | `automatable`, `technical_impact` | CISA's assessment of whether an attack can be automated and how bad its impact is. Coverage starts around May 2024, so a missing value stays "missing". We skip the SSVC `exploitation` field because it is partly derived from KEV. |
| `nvd_cvss.parquet` | CVE | `cvss_score`, `cvss_version` | Only for the "sort by CVSS" baseline we compare against. NVD adds these scores weeks after publication, so they are never used as features. The 3-hour update does not refresh this file. |
| `advisory.parquet` | security advisory | `source`, `title`, `published`, `url`, `cve_ids` | Bulletins from CERT-FR and ANCS/tunCERT. They link CVEs into threat stories, add a regional (French and Tunisian) signal, and give the reader a trusted link to read. Titles stay in their original language. |

On the `data/daily-snapshot` branch, `RUN.md` sits next to these files. It records, for the latest update run, how many rows each source added or changed, which sources failed, and when it ran.
