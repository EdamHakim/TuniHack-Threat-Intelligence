from datetime import date, timedelta

from fastapi.testclient import TestClient

from tunihack_ti.api.main import app
from tunihack_ti.settings import get_settings

c = TestClient(app)
D = "2025-08-01"
PRESETS = {"ecommerce-sme", "ai-startup", "accounting-office"}


def test_profiles_lists_presets():
    assert {p["id"] for p in c.get("/profiles").json()} >= PRESETS


def test_post_duplicate_profile_409():
    r = c.post("/profiles", json={"id": "ai-startup", "name": "Dup", "assets": []})
    assert r.status_code == 409


def test_rank_default_k_follows_settings():
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(update={"k": 7})
    try:
        r = c.get("/rank", params={"as_of": D})
    finally:
        app.dependency_overrides.clear()
    assert r.json()["k"] == 7


def test_rank_shape_default_k():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    assert r == {"profile": "ai-startup", "as_of": D, "k": 20, "stories": [], "global_watch": []}


def test_rank_global_is_cve_level():
    assert c.get("/rank", params={"as_of": D}).json() == {"as_of": D, "k": 20, "cves": []}


def test_future_as_of_rejected():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert c.get("/rank", params={"as_of": tomorrow}).status_code == 422


def test_unknown_profile_404():
    r = c.get("/rank", params={"profile": "nope", "as_of": D})
    assert r.status_code == 404 and "nope" in r.json()["detail"]


def test_k_bounds():
    assert c.get("/rank", params={"as_of": D, "k": 0}).status_code == 422


def test_ask_without_key_503():
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"anthropic_api_key": None}
    )
    try:
        r = c.post("/ask", json={"question": "q", "profile": None, "as_of": D})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 503


def test_other_stubs_respond():
    for path in ["/trends", "/graph"]:
        assert c.get(path, params={"as_of": D}).status_code == 200
    assert c.get("/replay/events", params={"from": "2025-07-01", "to": D}).json() == {"events": []}
    assert c.get("/evaluation").json() == {"metrics": {}, "misses": []}
