"""F5: score = likelihood × relevance × momentum, matched stories plus a global watch."""

from datetime import date, timedelta

import pytest
from rank_world import A, B, C, D, N, P, U, build_ranker

from tunihack_ti.correlate import StoryNotFoundError, build_story
from tunihack_ti.profiles import Asset, Profile, load_profiles
from tunihack_ti.rank.ranking import Ranker, record_title

K = 20


@pytest.fixture
def sme() -> Profile:
    return load_profiles()["ecommerce-sme"]


def breakdown(s) -> tuple[float, float, float, float]:
    return (s.likelihood, s.relevance, s.momentum, round(s.score, 6))


def test_score_is_likelihood_times_criticality(ranker: Ranker, sme):
    stories = {s.id: s for s in ranker.rank_profile(sme, D, K).stories}
    assert breakdown(stories[A].score) == (0.9, 1.0, 1.0, 0.9)  # Fortinet VPN, internet-facing
    assert breakdown(stories[B].score) == (0.9, 0.6, 1.0, 0.54)  # MySQL, internal
    assert stories[A].matched_families == ["Fortinet VPN"]


def test_plugin_counts_at_half_weight(ranker: Ranker, sme):
    stories = ranker.rank_profile(sme, D, K).stories
    ids = [s.id for s in stories]
    plugin = stories[ids.index(P)]
    assert plugin.score.relevance == 0.5
    assert ids.index(P) > ids.index(A)
    assert ("matched_family", "WordPress (plugin)") in [(r.code, r.value) for r in plugin.reasons]


def test_not_in_products_goes_to_global_watch(ranker: Ranker, sme):
    r = ranker.rank_profile(sme, D, K)
    assert N not in [s.id for s in r.stories]
    assert r.global_watch[0].id == N
    assert "not_in_your_products" in [x.code for x in r.global_watch[0].reasons]


def test_unknown_likelihood_ranks_last_and_stays_unknown(ranker: Ranker, sme):
    stories = ranker.rank_profile(sme, D, K).stories
    assert [s.id for s in stories] == [A, B, P, C, U]
    assert stories[-1].score.likelihood == 0.0
    epss = next(x for x in stories[-1].reasons if x.code == "epss")
    assert epss.value is None


def test_global_ranking_uses_full_score(ranker: Ranker):
    # with momentum=1 (test factory default) score == likelihood × relevance
    cves = ranker.rank_global(D, K).cves
    assert [c.cve_id for c in cves] == [N, A, B, P, C, U]
    assert all(c.score.relevance == 1.0 for c in cves)
    assert [c.score.score for c in cves] == sorted((c.score.score for c in cves), reverse=True)


def test_profile_with_no_match_fills_only_global_watch(ranker: Ranker):
    ai = Profile(id="x", name="x", assets=[Asset(family="Ollama", criticality="internet-facing")])
    r = ranker.rank_profile(ai, D, K)
    assert r.stories == []
    assert {s.id for s in r.global_watch} == {A, B, P, C, N, U}


def test_small_and_empty_pool(ranker: Ranker, sme):
    assert len(ranker.rank_global(D, 100).cves) == 6
    assert len(ranker.rank_global(D, 2).cves) == 2
    empty = ranker.rank_profile(sme, date(2020, 1, 1), K)
    assert (empty.stories, empty.global_watch) == ([], [])
    assert ranker.rank_global(date(2020, 1, 1), K).cves == []


def test_story_detail_has_timeline_and_global_score(ranker: Ranker, store):
    detail = ranker.story(A, D)
    assert detail.members == build_story(store, A, D).members
    assert detail.score.relevance == 1.0
    assert detail.title == "Fortinet FortiOS"


def test_unknown_story_raises(ranker: Ranker):
    with pytest.raises(StoryNotFoundError):
        ranker.story("CVE-1999-0001", D)


def test_edited_after_count(ranker: Ranker):
    assert ranker.edited_after_count(D) == 1


def _add_ollama(store) -> str:
    from rank_world import cve

    store.add_cves([cve("CVE-2025-0007", "ollama", "ollama")])
    return "CVE-2025-0007"


def test_ai_tooling_carries_the_ai_stack_reason(store, sme):
    ai = _add_ollama(store)
    ranker = build_ranker(store)
    tagged = {
        c.cve_id
        for c in ranker.rank_global(D, K).cves
        if any(x.code == "ai_stack" for x in c.reasons)
    }
    assert tagged == {ai}
    # tagged even when the reader did not tick it: the AI view shows it in the global watch
    watch = {s.id: s for s in ranker.rank_profile(sme, D, K).global_watch}
    assert any(
        x.code == "ai_stack" and x.seen_on is not None and x.seen_on <= D for x in watch[ai].reasons
    )


def test_graph_links_stories_to_families_and_items(ranker: Ranker, sme):
    g = ranker.graph(D, K, sme)
    ids = {n.id for n in g.nodes}
    assert all(e.source in ids and e.target in ids for e in g.edges)
    assert {n.id for n in g.nodes if n.kind == "story"} == {A, B, P, C, U}
    assert ("CVE-2025-0001", "asset:Fortinet VPN") in {(e.source, e.target) for e in g.edges}


def test_graph_keeps_recent_confirmations_and_never_looks_ahead(store, sme):
    from tunihack_ti.store.schema import KevRecord

    kev = KevRecord(cve_id=A, first_seen=D, vendor="Fortinet", product="FortiOS", ransomware="")
    store.add_kev([kev])
    ranker = build_ranker(store)
    g = ranker.graph(D, K, sme)
    assert A in {n.id for n in g.nodes}  # left the pool, kept on the map
    assert any(n.label.startswith("kev:") for n in g.nodes)
    before = ranker.graph(D - timedelta(days=1), K, sme)
    assert not any(n.label.startswith("kev:") for n in before.nodes)


def test_title_counts_the_products_it_leaves_out():
    row = {"vendors": ["Microsoft"], "products": ["Windows 10", "Server 2019", "Windows 10"]}
    assert record_title(row) == "Microsoft Windows 10 +1"
    assert record_title({"vendors": [], "products": None}) == ""
