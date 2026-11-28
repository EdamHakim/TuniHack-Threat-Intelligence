"""Parsers for Vulnrichment, NVD, CERT-FR and ANCS, with their leakage guards."""

import gzip
import json
from datetime import date

from tunihack_ti.ingest import ancs, certfr, nvd, vulnrichment
from tunihack_ti.store.schema import SsvcRecord


def ssvc_doc(options, provider="CISA-ADP"):
    metric = {
        "other": {
            "type": "ssvc",
            "content": {"options": options, "timestamp": "2024-04-17T04:00:13Z"},
        }
    }
    kev = {"other": {"type": "kev", "content": {"dateAdded": "2024-04-12"}}}
    adp = {"providerMetadata": {"shortName": provider}, "metrics": [metric, kev]}
    return {"cveMetadata": {"cveId": "CVE-2024-3400"}, "containers": {"adp": [adp]}}


def test_ssvc_never_keeps_exploitation():
    options = [{"Exploitation": "active"}, {"Automatable": "yes"}, {"Technical Impact": "total"}]
    r = vulnrichment.parse_record(ssvc_doc(options))
    assert r == SsvcRecord(
        cve_id="CVE-2024-3400",
        first_seen=date(2024, 4, 17),
        automatable="yes",
        technical_impact="total",
    )
    # Exploitation is partly derived from KEV, our label: no field can hold it
    assert "exploitation" not in SsvcRecord.model_fields


def test_ssvc_ignores_other_providers():
    assert vulnrichment.parse_record(ssvc_doc([{"Automatable": "no"}], provider="CVE")) is None


def nvd_cve(cve_id, metrics):
    return {"id": cve_id, "published": "2025-02-03T10:15:00.000", "metrics": metrics}


def test_nvd_prefers_primary_v31_and_filters_ids(tmp_path):
    v31 = [
        {"type": "Secondary", "cvssData": {"baseScore": 5.0, "version": "3.1"}},
        {"type": "Primary", "cvssData": {"baseScore": 9.8, "version": "3.1"}},
    ]
    v2 = [{"type": "Primary", "cvssData": {"baseScore": 7.5, "version": "2.0"}}]
    feed = {
        "vulnerabilities": [
            {"cve": nvd_cve("CVE-2025-1", {"cvssMetricV31": v31, "cvssMetricV2": v2})},
            {"cve": nvd_cve("CVE-2025-2", {})},  # not scored yet
            {"cve": nvd_cve("CVE-2025-3", {"cvssMetricV2": v2})},  # not in our cve table
        ]
    }
    path = tmp_path / "nvdcve-2.0-2025.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(feed, f)
    (r,) = nvd.read([path], {"CVE-2025-1", "CVE-2025-2"})
    assert (r.cve_id, r.cvss_score, r.cvss_version) == ("CVE-2025-1", 9.8, "3.1")
    assert r.first_seen == date(2025, 2, 3)


def test_certfr_dates_and_cves():
    doc = {
        "reference": "CERTFR-2025-AVI-0001",
        "title": "Multiples vulnérabilités dans les produits Moxa",
        "revisions": [
            {"revision_date": "2025-01-10T00:00:00.000000"},
            {"revision_date": "2025-01-03T00:00:00.000000"},
        ],
        "cves": [{"name": "CVE-2024-9140"}, {"name": "CVE-2024-9138"}],
        "content": "Solution: mettre à jour",
    }
    r = certfr.parse_advisory(doc, "https://cert.example")
    # first_seen is the last revision: the CVE list may have grown after the first version
    assert (r.published, r.first_seen) == (date(2025, 1, 3), date(2025, 1, 10))
    assert r.cve_ids == ["CVE-2024-9138", "CVE-2024-9140"]
    assert r.url == "https://cert.example/avis/CERTFR-2025-AVI-0001/"
    assert "Solution" not in r.model_dump_json()  # no remediation text is stored


ROW = """<tr><td><time datetime="{day}T12:00:00Z" class="datetime">{day}</time></td>
<td>tunCERT/Vuln.{ref}   </td>
<td><div class="item-title">
<a href="/fr/vulnerabilites/{slug}" hreflang="fr">{title}</a></div></td></tr>"""


def test_ancs_list_and_bulletin():
    page = "<table><tbody>"
    page += ROW.format(day="2026-11-27", ref="2026-777", slug="postfix-4", title="Postfix")
    page += ROW.format(day="2026-11-26", ref="2026-776", slug="x", title="Mozilla &amp; Co")
    page += "</tbody></table>"
    first, second = ancs.parse_list(page)
    assert (first.ref, first.published, first.path) == (
        "tunCERT/Vuln.2026-777",
        date(2026, 11, 27),
        "/fr/vulnerabilites/postfix-4",
    )
    assert second.title == "Mozilla & Co"

    body = (
        '<aside>CVE-2020-0001</aside><main><time datetime="2026-11-29T12:00:00Z">v2</time>'
        "Identificants CVE-2026-1234 CVE-2026-1234 CVE-2025-99999</main>"
    )
    r = ancs.parse_bulletin(body, first, "https://ancs.example")
    assert r.cve_ids == ["CVE-2025-99999", "CVE-2026-1234"]  # only from the main block
    assert (r.published, r.first_seen) == (date(2026, 11, 27), date(2026, 11, 29))
    assert (
        r.source == "ANCS/tunCERT" and r.url == "https://ancs.example/fr/vulnerabilites/postfix-4"
    )


def test_ancs_list_reads_index_php_links():
    page = ROW.format(day="2026-11-17", ref="2026-737", slug="gitlab-44", title="GitLab")
    page = page.replace('href="/fr/', 'href="/index.php/fr/')
    (b,) = ancs.parse_list(page)
    assert b.path == "/index.php/fr/vulnerabilites/gitlab-44"


def test_ancs_walks_past_pages_it_cannot_read(monkeypatch):
    good = ROW.format(day="2026-11-27", ref="2026-777", slug="a", title="A")
    unreadable = good.replace("<a href", "<span data-href")
    old = ROW.format(day="2022-01-01", ref="2022-1", slug="b", title="B")
    pages = {0: good, 1: unreadable, 2: old + good}
    monkeypatch.setattr(ancs, "get_text", lambda _c, url: pages.get(int(url[-1]), ""))
    found = ancs.list_bulletins(None, "https://ancs.example", date(2023, 3, 7))  # pyright: ignore[reportArgumentType]
    assert [b.ref for b in found] == ["tunCERT/Vuln.2026-777"]  # listed twice, kept once


def test_ancs_reference_quirks():
    spaced = ROW.format(day="2026-11-17", ref=" 2026-738", slug="linux-3", title="Linux	")
    (b,) = ancs.parse_list(spaced)
    assert (b.ref, b.title) == ("tunCERT/Vuln.2026-738", "Linux")
    # two different bulletins under one reference stay apart
    a = ancs.Bulletin("tunCERT/Vuln.2025-085", date(2025, 2, 14), "/fr/vulnerabilites/linux", "L")
    c = ancs.Bulletin(
        "tunCERT/Vuln.2025-085", date(2025, 2, 13), "/fr/vulnerabilites/chrome-4", "C"
    )
    assert [x.ref for x in ancs.unique([a, c, a])] == [
        "tunCERT/Vuln.2025-085 (linux)",
        "tunCERT/Vuln.2025-085 (chrome-4)",
    ]
