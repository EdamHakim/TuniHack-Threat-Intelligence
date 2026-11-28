import json
import zipfile
from datetime import date

from tunihack_ti.ingest import poc
from tunihack_ti.store.schema import PocRecord

REPO = {
    "html_url": "https://github.com/someone/CVE-2024-3400",
    "created_at": "2024-04-13T05:16:21Z",
    "fork": False,
    "stargazers_count": 999,
    "description": "exploit for ...",
}


def archive(tmp_path, files):
    path = tmp_path / "PoC-in-GitHub.zip"
    with zipfile.ZipFile(path, "w") as z:
        for name, repos in files.items():
            z.writestr(name, json.dumps(repos))
    return path


def test_reads_metadata_only(tmp_path):
    files = {"PoC-in-GitHub-master/2024/CVE-2024-3400.json": [REPO, REPO]}
    (r,) = poc.read(archive(tmp_path, files))  # duplicate listing kept once
    assert r == PocRecord(
        cve_id="CVE-2024-3400", first_seen=date(2024, 4, 13), url=REPO["html_url"], fork=False
    )
    # no stars (today's count leaks exploitation news) and no description text
    assert set(PocRecord.model_fields) == {"cve_id", "first_seen", "url", "fork"}


def test_skips_files_that_are_not_cve_entries(tmp_path):
    files = {
        "PoC-in-GitHub-master/README.md": [],
        "PoC-in-GitHub-master/2024/CVE-2024-1.json": [{**REPO, "fork": True}],
    }
    assert [(r.cve_id, r.fork) for r in poc.read(archive(tmp_path, files))] == [
        ("CVE-2024-1", True)
    ]
