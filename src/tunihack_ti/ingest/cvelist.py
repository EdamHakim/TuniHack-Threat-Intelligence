"""CVE.org cvelistV5. Reads the `cna` container only: `adp` carries SSVC and KEV (leakage)."""

import json
import zipfile
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx

from tunihack_ti.ingest.client import download, get_json
from tunihack_ti.ingest.exceptions import IngestError
from tunihack_ti.store.schema import CveRecord

BULK_SUFFIX = "_all_CVEs_at_midnight.zip.zip"
# hourly asset next to the bulk: every record changed since that midnight (update mode)
DELTA_MARK = "_delta_CVEs_at_"
# preferred CVSS when a CNA gives several; v3.1 is what most CNAs and baselines use
CVSS_KEYS = ("cvssV3_1", "cvssV3_0", "cvssV4_0", "cvssV2_0")


def fetch(client: httpx.Client, release_url: str, raw_dir: Path) -> Path:
    """The newest bulk export already on disk, or the latest release asset."""
    local = sorted(raw_dir.glob(f"*{BULK_SUFFIX}"))
    if local:
        return local[-1]
    release = get_json(client, release_url)
    assets = release.get("assets", []) if isinstance(release, dict) else []
    for asset in assets:
        if asset["name"].endswith(BULK_SUFFIX):
            return download(client, asset["browser_download_url"], raw_dir / asset["name"])
    raise IngestError(f"no {BULK_SUFFIX} asset in {release_url}")


def fetch_delta(client: httpx.Client, release_url: str, raw_dir: Path) -> Path | None:
    """The latest release's delta asset (records changed since midnight), or None if absent."""
    release = get_json(client, release_url)
    assets = release.get("assets", []) if isinstance(release, dict) else []
    for asset in assets:
        if DELTA_MARK in asset["name"] and asset["name"].endswith(".zip"):
            return download(client, asset["browser_download_url"], raw_dir / asset["name"])
    return None


def read_bulk(bulk: Path, start: date) -> Iterator[CveRecord]:
    """Records first published on or after `start`, from the bulk zip (a zip holding cves.zip)."""
    inner = bulk.with_name(
        bulk.name.removesuffix(".zip")
    )  # extracted once; seeking a nested zip is slow
    if not inner.exists():
        with zipfile.ZipFile(bulk) as outer:
            names = outer.namelist()
            if len(names) != 1:
                raise IngestError(f"{bulk}: expected one inner zip, got {names[:5]}")
            tmp = inner.with_suffix(".part")
            with outer.open(names[0]) as src, tmp.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            tmp.replace(inner)
    with zipfile.ZipFile(inner) as z:
        yield from _records(z, start)


def read_delta(delta: Path, start: date) -> Iterator[CveRecord]:
    """Records first published on or after `start`, from the flat hourly delta zip."""
    with zipfile.ZipFile(delta) as z:
        yield from _records(z, start)


def _records(z: zipfile.ZipFile, start: date) -> Iterator[CveRecord]:
    for name in z.namelist():
        if not (name.endswith(".json") and "/CVE-" in name):
            continue
        record = parse_record(json.loads(z.read(name)))
        if record is not None and record.first_seen >= start:
            yield record


def parse_record(doc: dict[str, Any]) -> CveRecord | None:
    """None for records that were never published (rejected, reserved, or no publication date)."""
    meta = doc.get("cveMetadata", {})
    published = meta.get("datePublished")
    if meta.get("state") != "PUBLISHED" or not published:
        return None
    cna = doc.get("containers", {}).get("cna", {})  # never "adp" (AGENTS.md)
    affected = cna.get("affected", [])
    score, version = _cvss(cna.get("metrics", []))
    return CveRecord(
        cve_id=meta["cveId"],
        first_seen=_day(published),
        date_updated=_day(meta["dateUpdated"]) if meta.get("dateUpdated") else None,
        assigner=meta.get("assignerShortName"),
        vendors=_unique(a.get("vendor") for a in affected),
        products=_unique(a.get("product") for a in affected),
        cwes=_unique(
            d.get("cweId") for p in cna.get("problemTypes", []) for d in p.get("descriptions", [])
        ),
        cvss_score=score,
        cvss_version=version,
        description=_english(cna.get("descriptions", [])),
    )


def _day(stamp: str) -> date:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).date()


def _unique(values: Iterator[str | None]) -> list[str]:
    # "n/a" is what many CNAs write when they have no vendor/product/CWE
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip().lower() != "n/a"))


def _cvss(metrics: list[dict[str, Any]]) -> tuple[float | None, str | None]:
    for key in CVSS_KEYS:
        for m in metrics:
            if key in m and m[key].get("baseScore") is not None:
                return float(m[key]["baseScore"]), m[key].get("version")
    return None, None


def _english(descriptions: list[dict[str, Any]]) -> str | None:
    for d in descriptions:
        if d.get("lang", "").lower().startswith("en"):
            return d.get("value")
    return descriptions[0].get("value") if descriptions else None
