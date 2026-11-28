"""The SYNTHETIC stub fixture: labelled, point-in-time safe, and shaped like the contract."""

from datetime import date

from fastapi.testclient import TestClient

from tunihack_ti.api.main import app

c = TestClient(app)
D = "2025-08-01"


def test_every_id_is_marked_synthetic():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    stories = r["stories"] + r["global_watch"]
    assert stories and all(s["id"].startswith("SYN-") for s in stories)


def test_profile_split_and_order():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    assert all(s["matched_families"] for s in r["stories"])
    assert all(not s["matched_families"] for s in r["global_watch"])
    scores = [s["score"]["score"] for s in r["stories"]]
    assert scores == sorted(scores, reverse=True)


def test_outside_profile_says_not_in_your_products():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    assert all(s["reasons"][0]["code"] == "not_in_profile" for s in r["global_watch"])


def test_story_timeline_never_after_as_of():
    s = c.get("/stories/SYN-0001", params={"as_of": D}).json()
    days = [m["first_seen"] for m in s["members"]]
    assert days == sorted(days) and max(days) <= D
    assert all(r["seen_on"] is None or r["seen_on"] <= D for r in s["reasons"])
    assert date.fromisoformat(days[0]) < date.fromisoformat(D)


def test_unknown_story_404():
    assert c.get("/stories/SYN-9999", params={"as_of": D}).status_code == 404
