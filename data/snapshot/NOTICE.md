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
