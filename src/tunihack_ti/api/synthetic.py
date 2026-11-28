"""SYNTHETIC stories so the UI can be built before F3/F5 land. Not real data.

shortcut: fixture only, delete this module when /rank and /stories read the real ranking.
"""

import json
from datetime import date, timedelta
from functools import cache
from typing import Any

from tunihack_ti.api.schemas import (
    GlobalRankResponse,
    RankedCve,
    RankResponse,
    ReasonCode,
    ScoreBreakdown,
    StoryDetail,
    StoryItem,
    StorySummary,
)
from tunihack_ti.profiles import WEIGHTS, Profile
from tunihack_ti.settings import REPO_ROOT

FIXTURE = REPO_ROOT / "data" / "fixtures" / "stories.synthetic.json"
OUTSIDE_RELEVANCE = 0.1  # shortcut: placeholder weight for families outside the profile, until F5


@cache
def _raw() -> dict[str, dict[str, Any]]:
    return {s["id"]: s for s in json.loads(FIXTURE.read_text("utf-8"))["stories"]}


def _ago(as_of: date, days: int | None) -> date | None:
    return None if days is None else as_of - timedelta(days=days)


def _detail(s: dict[str, Any], as_of: date, profile: Profile | None) -> StoryDetail:
    weights = {a.family: WEIGHTS[a.criticality] for a in profile.assets} if profile else {}
    matched = [f for f in s["families"] if f in weights]
    relevance = max((weights[f] for f in matched), default=OUTSIDE_RELEVANCE) if profile else 1.0
    reasons = [
        ReasonCode(code=c, value=v, source=src, seen_on=_ago(as_of, d))
        for c, v, src, d in s["reasons"]
    ]
    if profile and not matched:
        reasons = [
            ReasonCode(code="not_in_profile", value=None, source="profile", seen_on=None),
            *reasons[:2],
        ]
    n = s["id"].removeprefix("SYN-")
    members = sorted(
        (
            StoryItem(
                id=f"SYN-{kind.upper()}-{n}-{i}",
                kind=kind,
                source=src,
                first_seen=as_of - timedelta(days=d),
                url=f"https://example.org/synthetic/{s['id']}/{kind}-{i}",
            )
            for i, (kind, src, d) in enumerate(s["members"])
        ),
        key=lambda m: m.first_seen,
    )
    return StoryDetail(
        id=s["id"],
        title=s["title"],
        score=ScoreBreakdown(
            likelihood=s["likelihood"],
            relevance=relevance,
            momentum=s["momentum"],
            score=round(s["likelihood"] * relevance * s["momentum"], 4),
        ),
        reasons=reasons,
        matched_families=matched,
        contested=s["contested"],
        emerging=s["emerging"],
        members=members,
    )


def story(story_id: str, as_of: date) -> StoryDetail | None:
    # /stories has no profile in the contract: the UI takes score and matches from /rank
    s = _raw().get(story_id)
    return None if s is None else _detail(s, as_of, None)


def rank(as_of: date, k: int, profile: Profile | None) -> RankResponse | GlobalRankResponse:
    ranked = sorted(
        (_detail(s, as_of, profile) for s in _raw().values()), key=lambda d: -d.score.score
    )
    if profile is None:
        cves = [
            RankedCve(
                cve_id=next(m.id for m in d.members if m.kind == "cve"),
                score=d.score,
                reasons=d.reasons,
                contested=d.contested,
            )
            for d in ranked[:k]
        ]
        return GlobalRankResponse(as_of=as_of, k=k, cves=cves)

    def summary(d: StoryDetail) -> StorySummary:
        return StorySummary.model_validate(d.model_dump(exclude={"members"}))

    return RankResponse(
        profile=profile.id,
        as_of=as_of,
        k=k,
        stories=[summary(d) for d in ranked if d.matched_families][:k],
        global_watch=[summary(d) for d in ranked if not d.matched_families],
    )
