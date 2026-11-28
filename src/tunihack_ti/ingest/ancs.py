"""ANCS / tunCERT vulnerability bulletins (www.ancs.tn). No API or feed, so we read its HTML.

shortcut: regexes over the site's Drupal markup; switch to an HTML parser if the layout changes.
Keeps the reference, title (in French), dates and CVE IDs; never the solution text (AGENTS.md).
"""

import html
import logging
import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import httpx

from tunihack_ti.ingest.client import download_all, get_text
from tunihack_ti.store.schema import AdvisoryRecord

log = logging.getLogger(__name__)
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
DATE = re.compile(r'datetime="(\d{4}-\d{2}-\d{2})')
# one row reads "tunCERT/Vuln. 2026-738"; the space is dropped
REF = re.compile(r"tunCERT/Vuln\.\s*[\w-]+")
# some rows link through "/index.php/fr/...", others straight to "/fr/..."
LINK = re.compile(r'<a href="((?:/index\.php)?/fr/vulnerabilites/[^"]+)"[^>]*>([^<]+)</a>')
CVE = re.compile(r"CVE-\d{4}-\d{4,}")
MAIN = re.compile(r"<main.*?</main>", re.S)


@dataclass(frozen=True, slots=True)
class Bulletin:
    """One row of the bulletin list, before its page is read."""

    ref: str
    published: date
    path: str
    title: str


SOURCE = "ANCS/tunCERT"


def parse_list(page: str) -> list[Bulletin]:
    out: list[Bulletin] = []
    for row in ROW.findall(page):
        day, ref, link = DATE.search(row), REF.search(row), LINK.search(row)
        if day and ref and link:
            published = date.fromisoformat(day.group(1))
            ref_id = "".join(ref.group().split())
            title = html.unescape(link.group(2)).strip()
            out.append(Bulletin(ref_id, published, link.group(1), title))
        elif day:  # a dated row we could not read: the markup changed, say so instead of dropping
            log.warning("ANCS row not understood, skipped: %s", " ".join(row.split())[:200])
    return out


def list_bulletins(client: httpx.Client, base_url: str, start: date) -> list[Bulletin]:
    """Walk the list pages, newest first, until a page holds nothing published from `start` on."""
    found: list[Bulletin] = []
    page = 0
    # stop on a page with no table rows (past the end), not on one whose rows we failed to read
    while ROW.search(text := get_text(client, f"{base_url}/fr/vulnerabilites?page={page}")):
        rows = parse_list(text)
        found += [b for b in rows if b.published >= start]
        if rows and min(b.published for b in rows) < start:
            break
        page += 1
    return unique(found)


def unique(bulletins: list[Bulletin]) -> list[Bulletin]:
    """Drop a bulletin listed twice (the list shifts while we page); when ANCS gave two different
    bulletins one reference (it did: tunCERT/Vuln.2025-085), tell them apart by page name."""
    distinct = list(dict.fromkeys(bulletins))
    counts = Counter(b.ref for b in distinct)
    return [
        replace(b, ref=f"{b.ref} ({b.path.rsplit('/', 1)[-1]})") if counts[b.ref] > 1 else b
        for b in distinct
    ]


def fetch(
    client: httpx.Client, base_url: str, raw_dir: Path, start: date, workers: int
) -> dict[Path, Bulletin]:
    bulletins = list_bulletins(client, base_url, start)
    # the file name carries the reference, so a reused page slug cannot serve an old bulletin
    jobs = {raw_dir / f"{b.ref.replace('/', '_')}.html": base_url + b.path for b in bulletins}
    by_dest = dict(zip(jobs, bulletins, strict=True))
    return {p: by_dest[p] for p in download_all(client, jobs, workers)}


def read(pages: dict[Path, Bulletin], base_url: str) -> list[AdvisoryRecord]:
    return [parse_bulletin(p.read_text("utf-8"), b, base_url) for p, b in pages.items()]


def parse_bulletin(page: str, b: Bulletin, base_url: str) -> AdvisoryRecord:
    main = MAIN.search(page)
    body = main.group() if main else page
    # the latest date on the page (a new version), since its CVE list may have grown
    days = [date.fromisoformat(d) for d in DATE.findall(body)] + [b.published]
    return AdvisoryRecord(
        advisory_id=b.ref,
        first_seen=max(days),
        published=b.published,
        source=SOURCE,
        title=b.title,
        url=base_url + b.path,
        cve_ids=sorted(set(CVE.findall(body))),
    )
