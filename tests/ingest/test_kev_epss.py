import gzip
import json
from datetime import date

from tunihack_ti.ingest import epss, kev


def test_kev_first_seen_is_date_added(tmp_path):
    path = tmp_path / "kev.json"
    entry = {
        "cveID": "CVE-2025-0001",
        "vendorProject": "Acme",
        "product": "Widget",
        "dateAdded": "2025-04-02",
        "knownRansomwareCampaignUse": "Known",
    }
    path.write_text(json.dumps({"vulnerabilities": [entry]}))
    (r,) = kev.read(path)
    assert (r.cve_id, r.first_seen, r.ransomware) == ("CVE-2025-0001", date(2025, 4, 2), "Known")


def test_epss_describe_reads_day_and_model(tmp_path):
    path = tmp_path / "epss_2025-03-17.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write("#model_version:v2025.03.14,score_date:2025-03-17T12:55:00Z\n")
        f.write("cve,epss,percentile\n")
    d = epss.describe(path)
    assert (d.score_date, d.model_version, d.skip_lines) == (date(2025, 3, 17), "v2025.03.14", 1)


def test_epss_describe_without_comment(tmp_path):
    path = tmp_path / "epss_2022-01-01.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write("cve,epss,percentile\n")
    d = epss.describe(path)
    assert (d.model_version, d.skip_lines) == (None, 0)
