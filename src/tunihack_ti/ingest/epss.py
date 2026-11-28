"""FIRST EPSS daily history: the score as published on each day, never today's score."""

import gzip
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import httpx

from tunihack_ti.ingest.client import download
from tunihack_ti.ingest.exceptions import NotPublishedError
from tunihack_ti.store.schema import EpssFile

log = logging.getLogger(__name__)
# the EPSS bucket answers 403, not 404, for a day it never published (e.g. 2024-12-01)
MISSING = frozenset({403, 404})
MODEL_RE = re.compile(r"model_version:([^,\s]+)")


def days(start: date, end: date) -> list[date]:
    return [start + timedelta(n) for n in range((end - start).days + 1)]


def fetch(
    client: httpx.Client, url_template: str, raw_dir: Path, wanted: list[date], workers: int
) -> list[Path]:
    """Download the daily files; days FIRST never published are logged and skipped."""
    with ThreadPoolExecutor(workers) as pool:
        futures = {
            d: pool.submit(
                download,
                client,
                url_template.format(day=d),
                raw_dir / f"epss_{d}.csv.gz",
                missing=MISSING,
            )
            for d in wanted
        }
    paths: list[Path] = []
    missing: list[date] = []
    for d, fut in futures.items():
        try:
            paths.append(fut.result())
        except NotPublishedError:
            missing.append(d)
    if missing:
        log.warning("EPSS has no file for %d days, first %s", len(missing), missing[:5])
    return paths


def describe(path: Path) -> EpssFile:
    """Score date from the file name; model version from the "#model_version:..." first line."""
    score_date = date.fromisoformat(path.name.removeprefix("epss_").removesuffix(".csv.gz"))
    with gzip.open(path, "rt", encoding="utf-8") as f:
        first = f.readline()
    match = MODEL_RE.search(first) if first.startswith("#") else None
    return EpssFile(
        path=str(path),
        score_date=score_date,
        model_version=match.group(1) if match else None,
        skip_lines=1 if first.startswith("#") else 0,
    )
