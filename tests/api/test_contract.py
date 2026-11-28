from datetime import date, timedelta

from fastapi.testclient import TestClient

from tunihack_ti.api.main import PROFILES, app
from tunihack_ti.rank import known_family_names
from tunihack_ti.settings import get_settings

c = TestClient(app)
D = "2025-08-01"
PRESETS = {"ecommerce-sme", "ai-startup", "accounting-office"}


def test_profiles_lists_presets():
    assert {p["id"] for p in c.get("/profiles").json()} >= PRESETS


def test_families_lists_frozen_vocab():
    assert c.get("/families").json() == sorted(
        known_family_names(get_settings().rank.families_path)
    )


def test_post_duplicate_profile_409():
    r = c.post("/profiles", json={"id": "ai-startup", "name": "Dup", "assets": []})
    assert r.status_code == 409


def test_post_known_family_ok():
    body = {
        "id": "custom-ollama",
        "name": "Custom",
        "assets": [{"family": "Ollama", "criticality": "internet-facing"}],
    }
    try:
        r = c.post("/profiles", json=body)
        assert r.status_code == 200
        assert r.json() == body
        assert any(p["id"] == "custom-ollama" for p in c.get("/profiles").json())
    finally:
        PROFILES.pop("custom-ollama", None)


def test_post_unknown_family_422():
    r = c.post(
        "/profiles",
        json={
            "id": "bad-family",
            "name": "Bad",
            "assets": [{"family": "NotARealFamily", "criticality": "internal"}],
        },
    )
    assert r.status_code == 422
    assert "NotARealFamily" in r.json()["detail"]
    assert "bad-family" not in PROFILES


def test_post_mixed_families_422():
    r = c.post(
        "/profiles",
        json={
            "id": "mixed-family",
            "name": "Mixed",
            "assets": [
                {"family": "Ollama", "criticality": "dev-only"},
                {"family": "NotARealFamily", "criticality": "internal"},
            ],
        },
    )
    assert r.status_code == 422
    assert "NotARealFamily" in r.json()["detail"]
    assert "mixed-family" not in PROFILES


def test_rank_default_k_follows_settings():
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(update={"k": 7})
    try:
        r = c.get("/rank", params={"as_of": D})
    finally:
        app.dependency_overrides.pop(get_settings)
    assert r.json()["k"] == 7


def test_rank_shape_default_k():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    assert set(r) == {"profile", "as_of", "k", "stories", "global_watch"}
    assert (r["profile"], r["as_of"], r["k"]) == ("ai-startup", D, 20)


def test_rank_global_is_cve_level():
    r = c.get("/rank", params={"as_of": D}).json()
    assert set(r) == {"as_of", "k", "cves"} and len(r["cves"]) <= 20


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
        app.dependency_overrides.pop(get_settings)
    assert r.status_code == 503


def test_other_stubs_respond():
    for path in ["/trends", "/graph"]:
        assert c.get(path, params={"as_of": D}).status_code == 200
    assert set(c.get("/replay/events", params={"from": "2025-07-01", "to": D}).json()) == {"events"}


TOMORROW = (date.today() + timedelta(days=1)).isoformat()


def test_replay_rejects_future_and_reversed_dates():
    for params in ({"from": D, "to": TOMORROW}, {"from": TOMORROW, "to": TOMORROW}):
        assert c.get("/replay/events", params=params).status_code == 422
    r = c.get("/replay/events", params={"from": D, "to": "2025-07-01"})
    assert r.status_code == 422
    assert "after" in r.json()["detail"]


def test_replay_unknown_profile_404():
    params = {"profile": "nope", "from": "2025-07-01", "to": D}
    assert c.get("/replay/events", params=params).status_code == 404


def test_ask_validates_as_of_and_profile():
    future = c.post("/ask", json={"question": "q", "profile": None, "as_of": TOMORROW})
    assert future.status_code == 422
    unknown = c.post("/ask", json={"question": "q", "profile": "nope", "as_of": D})
    assert unknown.status_code == 404
