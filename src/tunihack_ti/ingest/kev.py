"""CISA Known Exploited Vulnerabilities. The label only, never a feature (AGENTS.md)."""

import json
from pathlib import Path

import httpx

from tunihack_ti.ingest.client import download
from tunihack_ti.store.schema import KevRecord


def fetch(client: httpx.Client, url: str, raw_dir: Path) -> Path:
    return download(client, url, raw_dir / "known_exploited_vulnerabilities.json")


def read(path: Path) -> list[KevRecord]:
    doc = json.loads(path.read_text("utf-8"))
    return [
        KevRecord(
            cve_id=v["cveID"],
            first_seen=v["dateAdded"],
            vendor=v["vendorProject"],
            product=v["product"],
            ransomware=v.get("knownRansomwareCampaignUse", "Unknown"),
        )
        for v in doc["vulnerabilities"]
    ]
