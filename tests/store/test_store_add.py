"""Update mode adds rows without overwriting the version first seen (point-in-time history)."""

from datetime import date

import pytest
from test_store import advisory, cve, kev, poc

from tunihack_ti.store import Store
from tunihack_ti.store.schema import AddResult

DAY1 = date(2026, 11, 1)
DAY2 = date(2026, 11, 2)


@pytest.fixture
def store():
    s = Store.open()
    yield s
    s.close()


def test_add_inserts_only_new_keys(store):
    store.replace_cves([cve("CVE-A", DAY1)])
    assert store.add_cves([cve("CVE-A", DAY1), cve("CVE-B", DAY2)]) == AddResult(added=1, changed=0)
    assert store.count("cve") == 2


def test_add_keeps_first_seen_version(store):
    store.replace_cves([cve("CVE-A", DAY1).model_copy(update={"description": "old"})])
    edited = cve("CVE-A", DAY1).model_copy(update={"description": "new"})
    assert store.add_cves([edited]) == AddResult(added=0, changed=1)
    (row,) = store.as_of("cve", DAY2).to_pylist()
    assert row["description"] == "old"


def test_add_poc_uses_cve_and_url(store):
    a = poc("CVE-A", DAY1)
    b = a.model_copy(update={"url": "https://github.com/y/other"})
    assert store.add_pocs([a, b]).added == 2
    assert store.add_pocs([a]) == AddResult(added=0, changed=0)


def test_add_duplicate_key_in_batch(store):
    assert store.add_kev([kev("CVE-X", DAY1), kev("CVE-X", DAY2)]).added == 1
    (row,) = store.as_of("kev", DAY2).to_pylist()
    assert row["first_seen"] == DAY1


def test_add_empty_batch(store):
    assert store.add_ssvc([]) == AddResult(added=0, changed=0)


def test_latest_advisory_published_per_source(store):
    assert store.latest_advisory_published("CERT-FR") is None
    tn = advisory("T-1", DAY1, DAY1).model_copy(update={"source": "ANCS/tunCERT"})
    store.add_advisories([tn, advisory("A-2", DAY2, DAY2)])
    # one source's newer advisories must not move another source's look-back
    assert store.latest_advisory_published("CERT-FR") == DAY2
    assert store.latest_advisory_published("ANCS/tunCERT") == DAY1
