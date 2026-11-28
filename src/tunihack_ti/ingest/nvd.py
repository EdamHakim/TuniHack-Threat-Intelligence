"""NVD CVSS, for the CVSS baseline only (AGENTS.md): today's score, added weeks after publication.

Read from NVD's yearly JSON 2.0 feeds: about ten files instead of a hundred rate-limited API pages.
"""

import gzip
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import httpx

from tunihack_ti.ingest.client import download_all
from tunihack_ti.store.schema import NvdCvssRecord

# NVD's own (Primary) score first, newest CVSS version first
METRIC_KEYS = ("cvssMetricV31", "cvssMetricV30", "cvssMetricV40", "cvssMetricV2")


def fetch(
    client: httpx.Client, url_template: str, raw_dir: Path, years: Iterable[int], workers: int
) -> list[Path]:
    # shortcut: a year's feed is kept once downloaded; delete data/raw/nvd to refresh the scores
    jobs = {raw_dir / f"nvdcve-2.0-{y}.json.gz": url_template.format(year=y) for y in years}
    return download_all(client, jobs, workers)


def read(paths: Iterable[Path], wanted: set[str]) -> list[NvdCvssRecord]:
    """Scores for the CVE IDs in `wanted` (the ones in our cve table)."""
    rows: list[NvdCvssRecord] = []
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            feed = json.load(f)
        for item in feed["vulnerabilities"]:
            cve = item["cve"]
            if cve["id"] in wanted and (row := parse_cve(cve)):
                rows.append(row)
    return rows


def parse_cve(cve: dict[str, Any]) -> NvdCvssRecord | None:
    metrics = cve.get("metrics", {})
    for key in METRIC_KEYS:
        entries = metrics.get(key, [])
        if not entries:
            continue
        best = next((m for m in entries if m.get("type") == "Primary"), entries[0])
        data = best["cvssData"]
        return NvdCvssRecord(
            cve_id=cve["id"],
            first_seen=cve["published"][:10],
            cvss_score=data["baseScore"],
            cvss_version=data["version"],
        )
    return None
