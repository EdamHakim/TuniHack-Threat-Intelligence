"""CISA Vulnrichment (CC0): SSVC `Automatable` and `Technical Impact` per CVE.

Reads only the CISA-ADP SSVC block, and from it never `Exploitation`: that one is partly derived
from KEV, our label (AGENTS.md). The KEV block next to it is skipped too.
"""

import json
import re
import zipfile
from pathlib import Path
from typing import Any

import httpx

from tunihack_ti.ingest.client import download
from tunihack_ti.store.schema import SsvcRecord

# "<root>/2024/3xxx/CVE-2024-3400.json" inside the branch archive
ENTRY = re.compile(r"/\d{4}/\w+/CVE-\d{4}-\d+\.json$")
KEPT = {"Automatable": "automatable", "Technical Impact": "technical_impact"}


def fetch(client: httpx.Client, url: str, raw_dir: Path) -> Path:
    # shortcut: kept once downloaded; delete data/raw/vulnrichment to refresh
    return download(client, url, raw_dir / "vulnrichment.zip")


def read(archive: Path) -> list[SsvcRecord]:
    rows: list[SsvcRecord] = []
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if ENTRY.search(name) and (row := parse_record(json.loads(z.read(name)))):
                rows.append(row)
    return rows


def parse_record(doc: dict[str, Any]) -> SsvcRecord | None:
    """The SSVC decision points CISA gave this CVE, or None when it has no SSVC assessment."""
    for adp in doc.get("containers", {}).get("adp", []):
        if adp.get("providerMetadata", {}).get("shortName") != "CISA-ADP":
            continue
        for metric in adp.get("metrics", []):
            other = metric.get("other", {})
            if other.get("type") != "ssvc":
                continue
            content = other["content"]
            # options is a list of one-key dicts: [{"Exploitation": ...}, {"Automatable": ...}]
            values = {KEPT[k]: v for o in content["options"] for k, v in o.items() if k in KEPT}
            return SsvcRecord(
                cve_id=doc["cveMetadata"]["cveId"],
                first_seen=content["timestamp"][:10],
                automatable=values.get("automatable"),
                technical_impact=values.get("technical_impact"),
            )
    return None
