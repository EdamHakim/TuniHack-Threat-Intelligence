"""F2 orchestrator: download the feeds, load them into DuckDB, export the Parquet snapshot."""

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from tunihack_ti.ingest import ancs, certfr, cvelist, epss, kev, nvd, poc, vulnrichment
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
    cfg = job.config
    raw = cfg.raw_dir
    with make_client() as client, Store.open(raw / "ti.duckdb") as store:
        bulk = cvelist.fetch(client, cfg.cvelist_release_url, raw / "cvelist")
        cves = list(cvelist.read_bulk(bulk, cfg.start))
        log.info("cve: %d records", store.replace_cves(cves))

        kev_file = kev.fetch(client, cfg.kev_url, raw / "kev")
        log.info("kev: %d entries", store.replace_kev(kev.read(kev_file)))

        poc_file = poc.fetch(client, cfg.poc_url, raw / "poc")
        log.info("poc: %d repos", store.replace_pocs(poc.read(poc_file)))

        ssvc_file = vulnrichment.fetch(client, cfg.vulnrichment_url, raw / "vulnrichment")
        log.info("ssvc: %d assessments", store.replace_ssvc(vulnrichment.read(ssvc_file)))

        # CVE IDs keep the year they were reserved, so recent CVEs can sit in older yearly feeds
        ids = {c.cve_id for c in cves}
        years = sorted({int(i[4:8]) for i in ids})
        feeds = nvd.fetch(client, cfg.nvd_url, raw / "nvd", years, cfg.workers)
        log.info("nvd cvss: %d scores", store.replace_nvd_cvss(nvd.read(feeds, ids)))

        # small public sites: few parallel requests
        certfr_files = certfr.fetch(client, cfg.certfr_url, raw / "certfr", cfg.start, 4)
        ancs_pages = ancs.fetch(client, cfg.ancs_url, raw / "ancs", cfg.start, 2)
        advisories = certfr.read(certfr_files, cfg.certfr_url, cfg.start)
        advisories += ancs.read(ancs_pages, cfg.ancs_url)
        log.info("advisories: %d", store.replace_advisories(advisories))

        loaded = store.epss_days()
        wanted = [d for d in epss.days(cfg.start, job.end) if d not in loaded]
        paths = epss.fetch(client, cfg.epss_url, raw / "epss", wanted, cfg.workers)
        for path in sorted(paths):
            store.put_epss(epss.describe(path), job.pool_days)
        log.info("epss: %d rows over %d days", store.count("epss"), len(store.epss_days()))

        store.export_snapshot(job.snapshot_dir)
        log.info("snapshot written to %s", job.snapshot_dir)
