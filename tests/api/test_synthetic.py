"""The SYNTHETIC generator: labelled, point-in-time safe, and shaped like the contract."""

from datetime import date

from fastapi.testclient import TestClient

from tunihack_ti.api import synthetic
from tunihack_ti.api.main import PROFILES, app

c = TestClient(app)
D = "2025-08-01"


def _rank(profile: str | None = None):
    # /rank serves the real ranker now (F5): call the generator the CVSS baseline still uses
    p = PROFILES[profile] if profile else None
    return synthetic.rank(date.fromisoformat(D), 20, p).model_dump(mode="json")


def test_every_id_is_marked_synthetic():
    r = _rank(profile="ai-startup")
    stories = r["stories"] + r["global_watch"]
    assert stories and all(s["id"].startswith("SYN-") for s in stories)


def test_profile_split_and_order():
    r = _rank(profile="ai-startup")
    assert all(s["matched_families"] for s in r["stories"])
    assert all(not s["matched_families"] for s in r["global_watch"])
    scores = [s["score"]["score"] for s in r["stories"]]
    assert scores == sorted(scores, reverse=True)


def test_outside_profile_says_not_in_your_products():
    r = _rank(profile="ai-startup")
    assert all(s["reasons"][0]["code"] == "not_in_profile" for s in r["global_watch"])


def test_pool_is_point_in_time():
    day = date.fromisoformat(D)
    for s in synthetic.rank(day, 100, None).cves:  # pyright: ignore[reportAttributeAccessIssue]
        syn = synthetic.stories()[s.cve_id.replace("SYN-CVE-", "SYN-")]
        assert syn.published <= day
        assert syn.kev is None or syn.kev > day  # already in KEV on D: left out of the pool
        assert all(r.seen_on is None or r.seen_on <= day for r in s.reasons)


def test_story_timeline_never_after_as_of():
    sid = _rank(profile="ai-startup")["stories"][0]["id"]
    s = synthetic.story(sid, date.fromisoformat(D))
    assert s is not None
    days = [m.first_seen.isoformat() for m in s.members]
    assert days == sorted(days) and max(days) <= D


def test_story_404_before_it_was_published():
    syn = max(synthetic.stories().values(), key=lambda s: s.published)
    before = str(date.fromordinal(syn.published.toordinal() - 1))
    assert synthetic.story(syn.id, date.fromisoformat(before)) is None
    assert synthetic.story("SYN-9999", date.fromisoformat(D)) is None


def test_cvss_baseline_is_sorted_by_cvss():
    r = c.get("/rank", params={"as_of": D, "baseline": "cvss"}).json()
    cvss = [x["reasons"][0]["value"] for x in r["cves"]]
    assert cvss and cvss == sorted(cvss, reverse=True)
    assert all(x["reasons"][0]["code"] == "cvss" for x in r["cves"])


def test_replay_lead_days_match_dates():
    r = c.get("/replay/events", params={"from": "2025-07-01", "to": "2025-12-31"}).json()
    assert r["events"]
    for e in r["events"]:
        assert "2025-07-01" <= e["kev_date"] <= "2025-12-31"
        if e["first_top20"] is None:
            assert e["lead_days"] is None
        else:
            lead = date.fromisoformat(e["kev_date"]) - date.fromisoformat(e["first_top20"])
            assert e["lead_days"] == lead.days > 0


def test_trends_and_graph_shapes():
    t = c.get("/trends", params={"as_of": D}).json()
    assert all(a["kind"] in ("family", "cwe") and a["since"] <= D for a in t["alarms"])
    g = c.get("/graph", params={"as_of": D, "profile": "ai-startup"}).json()
    ids = {n["id"] for n in g["nodes"]}
    assert g["nodes"] and all(e["source"] in ids and e["target"] in ids for e in g["edges"])


def test_ai_tooling_always_carries_the_ai_stack_reason():
    r = _rank(profile="ai-startup")
    for row in r["stories"] + r["global_watch"]:
        ai = synthetic.stories()[row["id"]].family in synthetic.AI
        assert ai == any(x["code"] == "ai_stack" for x in row["reasons"])
