"""F5 over HTTP: /rank and /stories/{id} served by the Ranker (small synthetic store)."""

import gzip
from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from tunihack_ti.api import main
from tunihack_ti.api.main import app, get_ranker, reset_ranker
from tunihack_ti.rank import make_ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, EpssFile

D = date(2025, 3, 10)
MATCHED = "CVE-2025-0001"  # Fortinet FortiOS: Fortinet VPN in ecommerce-sme
OTHER = "CVE-2025-0005"  # Acme Widget: in no preset profile


def cve(cve_id: str, vendor: str, product: str, cvss: float) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=D - timedelta(days=5),
        date_updated=None,
        assigner="acme",
        vendors=[vendor],
        products=[product],
        cwes=[],
        cvss_score=cvss,
        cvss_version="3.1",
        description=None,
    )


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    store = Store.open()
    store.replace_cves(
        [cve(MATCHED, "Fortinet", "FortiOS", 9.8), cve(OTHER, "Acme", "Widget", 5.0)]
    )
    path = tmp_path / "epss.csv.gz"
    day = D - timedelta(days=1)
    with gzip.open(path, "wt") as f:
        f.write(f"#m\ncve,epss,percentile\n{MATCHED},0.6,0.5\n{OTHER},0.9,0.9\n")
    store.put_epss(EpssFile(path=str(path), score_date=day, model_version="v", skip_lines=1), 30)
    reset_ranker()  # results are cached per day: start clean
    app.dependency_overrides[get_ranker] = lambda: make_ranker(
        store,
        get_settings().rank.model_copy(
            update={"likelihood": "epss"}
        ),  # synthetic store: its own EPSS
        get_settings().pool_days,
        get_settings().trends,
    )
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        reset_ranker()


def test_rank_profile_returns_matched_stories(client):
    r = client.get("/rank", params={"profile": "ecommerce-sme", "as_of": D.isoformat()}).json()
    assert [s["id"] for s in r["stories"]] == [MATCHED]
    assert [s["id"] for s in r["global_watch"]] == [OTHER]
    assert r["stories"][0]["matched_families"] == ["Fortinet VPN"]


def test_rank_global_returns_cves(client):
    r = client.get("/rank", params={"as_of": D.isoformat()}).json()
    assert [c["cve_id"] for c in r["cves"]] == [OTHER, MATCHED]


def test_cvss_baseline_sorts_the_same_pool_by_cvss(client):
    # EPSS puts OTHER first; the CNA's CVSS (no NVD score in this store) puts MATCHED first
    r = client.get("/rank", params={"as_of": D.isoformat(), "baseline": "cvss"}).json()
    assert [c["cve_id"] for c in r["cves"]] == [MATCHED, OTHER]
    assert [c["reasons"][0]["value"] for c in r["cves"]] == [9.8, 5.0]
    assert {c["reasons"][0]["code"] for c in r["cves"]} == {"cvss"}
    assert r["cves"][1]["score"]["likelihood"] == 0.9  # our own score stays attached


def test_cvss_baseline_keeps_only_the_profile_families(client):
    params = {"as_of": D.isoformat(), "baseline": "cvss", "profile": "ecommerce-sme"}
    r = client.get("/rank", params=params).json()
    assert [c["cve_id"] for c in r["cves"]] == [MATCHED]


def test_rank_k_limits_the_list(client):
    r = client.get("/rank", params={"as_of": D.isoformat(), "k": 1}).json()
    assert (r["k"], len(r["cves"])) == (1, 1)


def test_story_detail(client):
    r = client.get(f"/stories/{MATCHED}", params={"as_of": D.isoformat()})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == MATCHED and body["title"] == "Fortinet FortiOS"
    days = [m["first_seen"] for m in body["members"]]
    assert days == sorted(days)


def test_unknown_story_404(client):
    r = client.get("/stories/CVE-1999-0001", params={"as_of": D.isoformat()})
    assert r.status_code == 404
    assert r.json()["detail"] == "unknown story: CVE-1999-0001"


def test_ranker_loads_at_startup_not_on_first_request(monkeypatch):
    # the snapshot takes ~30 s to load: a lazy first /rank would time out in the browser
    reset_ranker()
    monkeypatch.setattr(Store, "from_snapshot", lambda _: Store.open())
    with TestClient(app):
        assert main._ranker is not None  # pyright: ignore[reportPrivateUsage]
    assert main._ranker is None  # pyright: ignore[reportPrivateUsage]
