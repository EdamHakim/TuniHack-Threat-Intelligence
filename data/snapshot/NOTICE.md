# Data notice

The Parquet files in this folder are built by `uv run python -m tunihack_ti.ingest` from public data. No personal data.

| File | Source | Terms |
|---|---|---|
| `cve.parquet` | CVE.org `cvelistV5`, `cna` container only | CVE® data, Copyright © The MITRE Corporation. Copied under the CVE Program Terms of Use: https://www.cve.org/Legal/TermsOfUse |
| `kev.parquet` | CISA Known Exploited Vulnerabilities catalog | CC0 1.0: https://www.cisa.gov/sites/default/files/licenses/kev/license.txt |
| `epss.parquet` | FIRST Exploit Prediction Scoring System (EPSS) daily history | Free to use. Attribution: EPSS scores by FIRST, https://www.first.org/epss/ |
| `poc.parquet` | PoC-in-GitHub index (nomi-sec), metadata only: repo URL, creation date, fork flag | CC0 1.0: https://github.com/nomi-sec/PoC-in-GitHub |

The EPSS file keeps a CVE's daily scores only during its first 30 days after publication (the ranking pool).
