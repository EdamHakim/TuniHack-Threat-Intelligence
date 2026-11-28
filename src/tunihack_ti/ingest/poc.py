"""PoC-in-GitHub index (nomi-sec, CC0): one JSON file per CVE listing public PoC repos.

Metadata only (AGENTS.md): the repo URL, its `created_at` and the fork flag. The index holds no
code, and we never clone or open the repos it lists.
"""

import json
import re
import zipfile
from pathlib import Path

import httpx

from tunihack_ti.ingest.client import download
from tunihack_ti.store.schema import PocRecord

# "<root>/2024/CVE-2024-3400.json" inside the branch archive
ENTRY = re.compile(r"/\d{4}/(CVE-\d{4}-\d+)\.json$")


def fetch(client: httpx.Client, url: str, raw_dir: Path) -> Path:
    return download(client, url, raw_dir / "PoC-in-GitHub.zip")


def read(archive: Path) -> list[PocRecord]:
    # keyed on (cve, url): the same repo can be listed twice in one file
    rows: dict[tuple[str, str], PocRecord] = {}
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            m = ENTRY.search(name)
            if not m:
                continue
            for repo in json.loads(z.read(name)):
                r = PocRecord(
                    cve_id=m.group(1),
                    first_seen=repo["created_at"][:10],
                    url=repo["html_url"],
                    fork=repo["fork"],
                )
                rows[(r.cve_id, r.url)] = r
    return list(rows.values())
