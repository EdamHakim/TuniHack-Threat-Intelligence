"""E2: the four fixed acceptance cases, on real CVEs from the committed snapshot.

Days are in the validation window (2025-01-01 → 2025-06-30), so picking them never looked at
test-window KEV entries. They add to the held-out evaluation; they never replace it.
"""

from datetime import date, timedelta

import pytest

from tunihack_ti.api.schemas import RankResponse, StorySummary
from tunihack_ti.profiles import load_profiles
from tunihack_ti.rank import make_ranker
from tunihack_ti.rank.ranking import Ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store

AI_DAY = date(2025, 4, 15)  # ai-startup: cases 1-3
OFFICE_DAY = date(2025, 3, 31)  # accounting-office: case 4

EXPLOITED_LANGFLOW = "CVE-2025-3248"  # Langflow RCE, KEV 2025-05-05
NEXTJS_NOT_USED = "CVE-2025-29927"  # Next.js auth bypass, high EPSS, not in the profile
SEVERE_QUIET_VLLM = "CVE-2024-11041"  # vLLM, CVSS 9.8, no exploitation signal
MODERATE_NTLM = "CVE-2025-24054"  # Windows NTLM, CVSS 6.5, KEV 2025-04-17


@pytest.fixture(scope="module")
def store() -> Store:
    return Store.from_snapshot(get_settings().snapshot_dir)  # ~30 s, once per module


@pytest.fixture(scope="module")
def ranker(store: Store) -> Ranker:
    s = get_settings()
    return make_ranker(store, s.rank, s.pool_days, s.trends)


@pytest.fixture(scope="module")
def ai_ranking(ranker: Ranker) -> RankResponse:
    return ranker.rank_profile(load_profiles()["ai-startup"], AI_DAY, get_settings().k)


@pytest.fixture(scope="module")
def office_ranking(ranker: Ranker) -> RankResponse:
    return ranker.rank_profile(load_profiles()["accounting-office"], OFFICE_DAY, get_settings().k)


def ids(items: list[StorySummary]) -> list[str]:
    return [s.id for s in items]


def item(items: list[StorySummary], cve_id: str) -> StorySummary:
    return next(s for s in items if s.id == cve_id)


def is_positive(store: Store, cve_id: str, day: date) -> bool:
    """The frozen label: not in KEV on D, added to KEV within D+90."""
    label_days = get_settings().label_days
    added = store.as_of_for_cve("kev", cve_id, day + timedelta(days=label_days)).num_rows
    return added > 0 and store.as_of_for_cve("kev", cve_id, day).num_rows == 0


def cvss(store: Store, cve_id: str, day: date) -> float:
    return store.as_of_for_cve("cve", cve_id, day).to_pylist()[0]["cvss_score"]


def test_case_1_exploited_cve_in_used_product_is_in_top_20(
    store: Store, ai_ranking: RankResponse
) -> None:
    assert is_positive(store, EXPLOITED_LANGFLOW, AI_DAY)
    assert EXPLOITED_LANGFLOW in ids(ai_ranking.stories)
    assert item(ai_ranking.stories, EXPLOITED_LANGFLOW).matched_families == ["Langflow"]


def test_case_2_cve_in_unused_product_ranks_low_with_reason(ai_ranking: RankResponse) -> None:
    assert NEXTJS_NOT_USED not in ids(ai_ranking.stories)
    watched = item(ai_ranking.global_watch, NEXTJS_NOT_USED)
    assert watched.score.score == 0.0
    assert "not_in_your_products" in [r.code for r in watched.reasons]


def test_case_3_severe_cve_without_signal_ranks_below_case_1(
    store: Store, ai_ranking: RankResponse
) -> None:
    assert cvss(store, SEVERE_QUIET_VLLM, AI_DAY) >= 9.0
    assert not is_positive(store, SEVERE_QUIET_VLLM, AI_DAY)
    ranked = ids(ai_ranking.stories)
    assert ranked.index(SEVERE_QUIET_VLLM) > ranked.index(EXPLOITED_LANGFLOW)
    # any likelihood source: every reason names its source and none is dated after D
    reasons = item(ai_ranking.stories, SEVERE_QUIET_VLLM).reasons
    assert reasons and all(r.source and (r.seen_on is None or r.seen_on <= AI_DAY) for r in reasons)


def test_case_4_moderate_cvss_exploited_cve_is_in_top_20_with_reasons(
    store: Store, office_ranking: RankResponse
) -> None:
    assert cvss(store, MODERATE_NTLM, OFFICE_DAY) < 7.0
    assert is_positive(store, MODERATE_NTLM, OFFICE_DAY)
    assert MODERATE_NTLM in ids(office_ranking.stories)
    reasons = item(office_ranking.stories, MODERATE_NTLM).reasons
    assert {"epss", "matched_family"} <= {r.code for r in reasons}
    assert all(r.source and r.seen_on is not None and r.seen_on <= OFFICE_DAY for r in reasons)
