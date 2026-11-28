"""CERT-FR advisories (`avis`) and alerts (`alerte`) from its public JSON API (openapi.json).

Keeps the reference, title (in French), dates and CVE IDs; never the solution text (AGENTS.md).
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from tunihack_ti.ingest.client import download_all, get_json
from tunihack_ti.ingest.exceptions import IngestError
from tunihack_ti.store.schema import AdvisoryRecord

KINDS = ("avis", "alerte")
SOURCE = "CERT-FR"


def fetch(
    client: httpx.Client, base_url: str, raw_dir: Path, start: date, workers: int
) -> list[Path]:
    """One JSON file per advisory published from `start`'s year on. A revised advisory has a new
    `last_revision_date`, so it gets a new file name and is downloaded again."""
    jobs: dict[Path, str] = {}
    for kind in KINDS:
        listing = get_json(client, f"{base_url}/{kind}/json/")
        if not isinstance(listing, list):
            raise IngestError(f"CERT-FR {kind} list is not a JSON array")
        for item in listing:
            ref: str = item["reference"]
            if ref.startswith("CERTFR-") and int(ref[7:11]) >= start.year:
                revised = item["last_revision_date"][:10]
                jobs[raw_dir / f"{ref}_{revised}.json"] = base_url + item["json_url"]
    return download_all(client, jobs, workers)


def read(paths: list[Path], base_url: str, start: date) -> list[AdvisoryRecord]:
    rows = [parse_advisory(json.loads(p.read_text("utf-8")), base_url) for p in paths]
    return [r for r in rows if r.published >= start]


def parse_advisory(doc: dict[str, Any], base_url: str) -> AdvisoryRecord:
    ref: str = doc["reference"]
    days = sorted(date.fromisoformat(r["revision_date"][:10]) for r in doc["revisions"])
    kind = "alerte" if "-ALE-" in ref else "avis"
    return AdvisoryRecord(
        advisory_id=ref,
        first_seen=days[-1],
        published=days[0],
        source=SOURCE,
        title=doc["title"],
        url=f"{base_url}/{kind}/{ref}/",
        cve_ids=sorted({c["name"] for c in doc.get("cves") or []}),
    )
