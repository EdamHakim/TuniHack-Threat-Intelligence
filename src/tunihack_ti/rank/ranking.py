"""F5 ranking: score = likelihood × relevance to the profile × momentum, as of day D.

Momentum is 1.0 until F7 (trend alarms) exists; contested and emerging wait on F4 and F7.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from tunihack_ti.api.schemas import (
    GlobalRankResponse,
    RankedCve,
    RankResponse,
    ReasonCode,
    ScoreBreakdown,
    StoryDetail,
    StorySummary,
)
from tunihack_ti.correlate import build_story
from tunihack_ti.profiles import WEIGHTS, Profile
from tunihack_ti.rank.families import FamilyMatcher
from tunihack_ti.rank.likelihood import LikelihoodSource
from tunihack_ti.rank.schema import Likelihood, Match
from tunihack_ti.store import Store

MOMENTUM = 1.0  # shortcut: no trend bonus until F7 lands


@dataclass(frozen=True, slots=True)
class RankConfig:
    pool_days: int
    plugin_weight: float


@dataclass(frozen=True, slots=True)
class Scored:
    """One pool CVE, scored for a reader (relevance 1.0 when there is no profile)."""

    cve_id: str
    title: str
    first_seen: date
    likelihood: Likelihood
    matches: list[Match]
    relevance: float

    @property
    def score(self) -> float:
        return (self.likelihood.value or 0.0) * self.relevance * MOMENTUM


class Ranker:
    def __init__(
        self,
        store: Store,
        likelihood: LikelihoodSource,
        matcher: FamilyMatcher,
        config: RankConfig,
    ) -> None:
        self._store = store
        self._likelihood = likelihood
        self._matcher = matcher
        self._config = config

    def rank_global(self, as_of: date, k: int) -> GlobalRankResponse:
        rows = sorted(self._score_pool(as_of, None), key=by_likelihood)[:k]
        cves = [
            RankedCve(
                cve_id=r.cve_id, score=breakdown(r), reasons=r.likelihood.reasons, contested=False
            )
            for r in rows
        ]
        return GlobalRankResponse(as_of=as_of, k=k, cves=cves)

    def rank_profile(self, profile: Profile, as_of: date, k: int) -> RankResponse:
        rows = self._score_pool(as_of, profile)
        matched = sorted((r for r in rows if r.matches), key=by_score)[:k]
        others = sorted((r for r in rows if not r.matches), key=by_likelihood)[:k]
        return RankResponse(
            profile=profile.id,
            as_of=as_of,
            k=k,
            stories=[summary(r) for r in matched],
            global_watch=[summary(r) for r in others],
        )

    def story(self, story_id: str, as_of: date) -> StoryDetail:
        """Raises `StoryNotFoundError` when nothing mentions the CVE by `as_of`."""
        story = build_story(self._store, story_id, as_of)
        records = self._store.as_of_for_cve("cve", story_id, as_of).to_pylist()
        row = Scored(
            cve_id=story_id,
            title=self._title(story_id, records, as_of),
            first_seen=story.members[0].first_seen,
            likelihood=self._likelihood.score([story_id], as_of)[story_id],
            matches=[],
            relevance=1.0,
        )
        return StoryDetail(**summary(row).model_dump(), members=story.members)

    def edited_after_count(self, as_of: date) -> int:
        """Pool records whose CNA edit is later than `as_of`: their matching may use post-D
        product names (no history kept), so E1 reports the count (AGENTS.md)."""
        updated = self._store.pool(as_of, self._config.pool_days).column("date_updated")
        return sum(1 for d in updated.to_pylist() if d is not None and d > as_of)

    def _score_pool(self, as_of: date, profile: Profile | None) -> list[Scored]:
        rows = self._store.pool(as_of, self._config.pool_days).to_pylist()
        likelihoods = self._likelihood.score([r["cve_id"] for r in rows], as_of)
        return [self._score(r, likelihoods[r["cve_id"]], profile) for r in rows]

    def _score(
        self, row: dict[str, Any], likelihood: Likelihood, profile: Profile | None
    ) -> Scored:
        matches: list[Match] = []
        relevance = 1.0
        if profile is not None:
            wanted = [a.family for a in profile.assets]
            matches = self._matcher.match(row["vendors"], row["products"], wanted)
            relevance = self._relevance(profile, matches)
        return Scored(
            cve_id=row["cve_id"],
            title=record_title(row) or row["cve_id"],
            first_seen=row["first_seen"],
            likelihood=likelihood,
            matches=matches,
            relevance=relevance,
        )

    def _relevance(self, profile: Profile, matches: Sequence[Match]) -> float:
        weights = [
            WEIGHTS[a.criticality] * (self._config.plugin_weight if m.plugin else 1.0)
            for m in matches
            for a in profile.assets
            if a.family == m.family
        ]
        return max(weights, default=0.0)

    def _title(self, cve_id: str, records: list[dict[str, Any]], as_of: date) -> str:
        if records and (title := record_title(records[0])):
            return title
        advisories = self._store.as_of_for_cve("advisory", cve_id, as_of).to_pylist()
        # advisory titles stay in their original language (AGENTS.md)
        return advisories[0]["title"] if advisories else cve_id


def record_title(row: dict[str, Any]) -> str:
    """ "Vendor Product" from the CNA record, or "" when it names neither."""
    parts = [
        row["vendors"][0] if row["vendors"] else "",
        row["products"][0] if row["products"] else "",
    ]
    return " ".join(p for p in parts if p)


def by_score(r: Scored) -> tuple[bool, float, str]:
    return (r.likelihood.value is None, -r.score, r.cve_id)  # unknown likelihood last


def by_likelihood(r: Scored) -> tuple[bool, float, str]:
    return (r.likelihood.value is None, -(r.likelihood.value or 0.0), r.cve_id)


def breakdown(r: Scored) -> ScoreBreakdown:
    # unknown likelihood travels as 0.0 (contract floats); the epss reason says "unknown"
    return ScoreBreakdown(
        likelihood=r.likelihood.value or 0.0,
        relevance=r.relevance,
        momentum=MOMENTUM,
        score=r.score,
    )


def reasons(r: Scored) -> list[ReasonCode]:
    if not r.matches and r.relevance == 0.0:
        family = [
            ReasonCode(
                code="not_in_your_products", value=None, source="CVE.org", seen_on=r.first_seen
            )
        ]
    else:
        family = [
            ReasonCode(
                code="matched_family",
                value=f"{m.family} (plugin)" if m.plugin else m.family,
                source="CVE.org",
                seen_on=r.first_seen,
            )
            for m in r.matches
        ]
    return [*r.likelihood.reasons, *family]


def summary(r: Scored) -> StorySummary:
    return StorySummary(
        id=r.cve_id,
        title=r.title,
        score=breakdown(r),
        reasons=reasons(r),
        matched_families=[m.family for m in r.matches],
        contested=False,
        emerging=False,
    )
