"""F2 orchestrator: download the feeds, load them into DuckDB, export the Parquet snapshot."""

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from tunihack_ti.ingest import cvelist, epss, kev, poc
from tunihack_ti.ingest.client import make_client
from tunihack_ti.settings import Ingest
from tunihack_ti.store import Store

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IngestJob:
    config: Ingest
    end: date
    pool_days: int
    snapshot_dir: Path


def run(job: IngestJob) -> None:
    raw = job.config.raw_dir
    with make_client() as client, Store.open(raw / "ti.duckdb") as store:
        bulk = cvelist.fetch(client, job.config.cvelist_release_url, raw / "cvelist")
        log.info(
            "cve: %d records", store.replace_cves(list(cvelist.read_bulk(bulk, job.config.start)))
        )

        kev_file = kev.fetch(client, job.config.kev_url, raw / "kev")
        log.info("kev: %d entries", store.replace_kev(kev.read(kev_file)))

        poc_file = poc.fetch(client, job.config.poc_url, raw / "poc")
        log.info("poc: %d repos", store.replace_pocs(poc.read(poc_file)))

        loaded = store.epss_days()
        wanted = [d for d in epss.days(job.config.start, job.end) if d not in loaded]
        paths = epss.fetch(client, job.config.epss_url, raw / "epss", wanted, job.config.workers)
        for path in sorted(paths):
            store.put_epss(epss.describe(path), job.pool_days)
        log.info("epss: %d rows over %d days", store.count("epss"), len(store.epss_days()))

        store.export_snapshot(job.snapshot_dir)
        log.info("snapshot written to %s", job.snapshot_dir)
