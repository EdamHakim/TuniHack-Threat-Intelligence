import json
import zipfile
from datetime import date
from typing import Any

import httpx

from tunihack_ti.ingest.cvelist import fetch_delta, parse_record, read_bulk, read_delta


def record(
    cve_id: str = "CVE-2025-0001", published: str = "2025-03-01T10:00:00.000Z"
) -> dict[str, Any]:
    return {
        "cveMetadata": {
            "cveId": cve_id,
            "state": "PUBLISHED",
            "assignerShortName": "acme",
            "datePublished": published,
            "dateUpdated": "2025-06-01T00:00:00Z",
        },
        "containers": {
            "cna": {
                "affected": [
                    {"vendor": "Acme", "product": "Widget"},
                    {"vendor": "Acme", "product": "n/a"},
                ],
                "problemTypes": [{"descriptions": [{"cweId": "CWE-79", "lang": "en"}]}],
                "metrics": [
                    {"cvssV4_0": {"baseScore": 8.7, "version": "4.0"}},
                    {"cvssV3_1": {"baseScore": 6.1, "version": "3.1"}},
                ],
                "descriptions": [{"lang": "fr", "value": "x"}, {"lang": "en", "value": "XSS"}],
            },
            # CISA-ADP adds SSVC exploitation, KEV and CVSS later: must never be read
            "adp": [
                {
                    "affected": [{"vendor": "Leak", "product": "Leak"}],
                    "metrics": [{"cvssV3_1": {"baseScore": 9.8, "version": "3.1"}}],
                    "problemTypes": [{"descriptions": [{"cweId": "CWE-999"}]}],
                }
            ],
        },
    }


def test_reads_cna_only_never_adp():
    r = parse_record(record())
    assert r is not None
    assert r.vendors == ["Acme"]
    assert r.products == ["Widget"]
    assert r.cwes == ["CWE-79"]
    assert (r.cvss_score, r.cvss_version) == (6.1, "3.1")  # v3.1 preferred over v4.0
    assert r.description == "XSS"
    assert r.first_seen == date(2025, 3, 1)


def test_cna_without_metrics_does_not_fall_back_to_adp():
    doc = record()
    doc["containers"]["cna"].pop("metrics")
    r = parse_record(doc)
    assert r is not None
    assert r.cvss_score is None


def test_unpublished_records_skipped():
    doc = record()
    doc["cveMetadata"]["state"] = "REJECTED"
    assert parse_record(doc) is None


def test_read_bulk_filters_by_publication_day(tmp_path):
    inner = tmp_path / "cves.zip"
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("cves/2025/0xxx/CVE-2025-0001.json", json.dumps(record()))
        old = record("CVE-2020-0001", "2020-01-01T00:00:00Z")
        z.writestr("cves/2020/0xxx/CVE-2020-0001.json", json.dumps(old))
        z.writestr("cves/delta.json", "{}")
    bulk = tmp_path / "2026-11-28_all_CVEs_at_midnight.zip.zip"
    with zipfile.ZipFile(bulk, "w") as z:
        z.write(inner, "cves.zip")
    inner.unlink()
    assert [r.cve_id for r in read_bulk(bulk, date(2023, 3, 7))] == ["CVE-2025-0001"]


def test_read_delta_reads_flat_zip(tmp_path):
    # the hourly delta asset is one flat zip of records changed since midnight
    delta = tmp_path / "2026-11-28_delta_CVEs_at_1600Z.zip"
    with zipfile.ZipFile(delta, "w") as z:
        z.writestr("deltaCves/CVE-2026-0001.json", json.dumps(record("CVE-2026-0001")))
        old = record("CVE-2020-0001", "2020-01-01T00:00:00Z")
        z.writestr("deltaCves/CVE-2020-0001.json", json.dumps(old))
    assert [r.cve_id for r in read_delta(delta, date(2023, 3, 7))] == ["CVE-2026-0001"]


def release_client(assets: list[dict[str, str]]) -> httpx.Client:
    body = {"assets": assets}
    return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=body)))


def test_fetch_delta_none_without_delta_asset(tmp_path):
    bulk = {"name": "x_all_CVEs_at_midnight.zip.zip", "browser_download_url": "https://h/b"}
    with release_client([bulk]) as client:
        assert fetch_delta(client, "https://api/latest", tmp_path) is None
