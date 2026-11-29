"""F5 ranking: score = likelihood × relevance to the profile × momentum, as of day D.

Momentum and emerging come from F7 trend alarms; contested comes from F4.
"""

from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from tunihack_ti.api.schemas import (
    GlobalRankResponse,
    GraphEdge,
    GraphNode,
    GraphResponse,
    RankedCve,
    RankResponse,
    ReasonCode,
    ScoreBreakdown,
    StoryDetail,
    StorySummary,
    TrendAlarm,
)
from tunihack_ti.correlate import StoryNotFoundError, build_story
from tunihack_ti.profiles import WEIGHTS, Profile
from tunihack_ti.rank.families import FamilyMatcher
from tunihack_ti.rank.likelihood import LikelihoodSource
from tunihack_ti.rank.schema import Likelihood, Match, Watch
from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.trends import alarms_as_of

# F11's AI and LLM tooling families (FEATURES.md); names not in families.yaml match nothing
AI_FAMILIES = frozenset({"Langflow", "Ollama", "vLLM", "LangChain", "ComfyUI", "MLflow", "Gradio"})
CONFIRMED_DAYS = 14  # the map keeps a CVE CISA confirmed this recently, so its node turns red


@dataclass(frozen=True, slots=True)
class RankConfig:
    pool_days: int
    plugin_weight: float
    trends: Trends
    family_names: tuple[str, ...]
    cache_size: int


@dataclass(frozen=True, slots=True)
class Scored:
    """One pool CVE, scored for a reader (relevance 1.0 when there is no profile)."""

    cve_id: str
    title: str
    first_seen: date
    likelihood: Likelihood
    matches: list[Match]
    relevance: float
    momentum: float
    emerging: bool
    cwes: tuple[str, ...]
    ai: bool = False  # in an F11 AI-tooling family, whatever the reader ticked

    @property
    def score(self) -> float:
        return (self.likelihood.value or 0.0) * self.relevance * self.momentum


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
        self._trends_cache: OrderedDict[tuple[date, str | None], list[TrendAlarm]] = OrderedDict()

    @property
    def store(self) -> Store:
        return self._store

    @property
    def matcher(self) -> FamilyMatcher:
        return self._matcher

    def trends(self, as_of: date, profile: Profile | None) -> list[TrendAlarm]:
        """Active F7 burst alarms on `as_of`, optionally limited to a profile's families."""
        key = (as_of, None if profile is None else profile.id)
        cached = self._trends_cache.get(key)
        if cached is not None:
            self._trends_cache.move_to_end(key)
            return cached
        names = (
            self._config.family_names
            if profile is None
            else tuple(a.family for a in profile.assets)
        )
        alarms = alarms_as_of(self._store, self._matcher, as_of, self._config.trends, names)
        self._trends_cache[key] = alarms
        while len(self._trends_cache) > self._config.cache_size:
            self._trends_cache.popitem(last=False)
        return alarms

    def rank_global(self, as_of: date, k: int) -> GlobalRankResponse:
        # sort by full score (likelihood × relevance × momentum), not likelihood alone
        rows = sorted(self._score_pool(as_of, None), key=by_score)[:k]
        cves = [
            RankedCve(
                cve_id=r.cve_id,
                score=breakdown(r),
                reasons=[*r.likelihood.reasons, *ai_reason(r)],
                contested=r.likelihood.contested,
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

    def rank_by(
        self, source: LikelihoodSource, as_of: date, k: int, profile: Profile | None
    ) -> GlobalRankResponse:
        """The reader's pool sorted by another source (a baseline). Our own score stays
        attached for comparison; the source's reasons replace ours."""
        rows = self._eligible(as_of, profile)
        values = source.score([r.cve_id for r in rows], as_of)
        # lambda: the key needs `values`; same order as evaluate.metrics.order
        top = sorted(
            rows,
            key=lambda r: (
                values[r.cve_id].value is None,
                -(values[r.cve_id].value or 0.0),
                r.cve_id,
            ),
        )[:k]
        cves = [
            RankedCve(
                cve_id=r.cve_id,
                score=breakdown(r),
                reasons=values[r.cve_id].reasons,
                contested=values[r.cve_id].contested,
            )
            for r in top
        ]
        return GlobalRankResponse(as_of=as_of, k=k, cves=cves)

    def graph(self, as_of: date, k: int, profile: Profile | None) -> GraphResponse:
        """F9 map: product families, the reader's top-k stories around them and each story's
        source items; CVEs CISA confirmed in the last CONFIRMED_DAYS stay on so they turn red."""
        names = self._config.family_names if profile is None else [a.family for a in profile.assets]
        top = sorted(self._eligible(as_of, profile), key=by_score)[:k]
        shown = {r.cve_id: r for r in top}
        confirmed = [
            c
            for c, added in self._store.kev_dates().items()
            if 0 <= (as_of - added).days < CONFIRMED_DAYS and c not in shown
        ]
        nodes: dict[str, GraphNode] = {}
        edges: list[GraphEdge] = []
        if profile is not None:
            for a in profile.assets:
                nodes[f"asset:{a.family}"] = GraphNode(
                    id=f"asset:{a.family}", kind="asset", label=a.family, score=None
                )
        stories: list[tuple[str, str, float | None, list[str]]] = [
            (r.cve_id, r.title, r.score, [m.family for m in r.matches])  # matched while ranking
            for r in top
        ]
        for c in confirmed:
            families = [m.family for m in self._families(c, as_of, names)]
            if profile is None or families:  # a confirmed CVE outside the profile stays off its map
                records = self._store.as_of_for_cve("cve", c, as_of).to_pylist()
                stories.append((c, self._title(c, records, as_of), None, families))
        for cve_id, title, score, families in stories:
            try:
                members = build_story(self._store, cve_id, as_of).members
            except StoryNotFoundError:
                continue
            nodes[cve_id] = GraphNode(id=cve_id, kind="story", label=title, score=score)
            for f in families:
                hub = f"asset:{f}"
                nodes.setdefault(hub, GraphNode(id=hub, kind="asset", label=f, score=None))
                edges.append(GraphEdge(source=cve_id, target=hub))
            for m in members:
                if m.kind == "cve":
                    continue
                item = f"{cve_id}|{m.kind}|{m.id}"
                nodes[item] = GraphNode(
                    id=item, kind="item", label=f"{m.kind}:{m.source}", score=None
                )
                edges.append(GraphEdge(source=item, target=cve_id))
        return GraphResponse(nodes=list(nodes.values()), edges=edges)

    def _families(self, cve_id: str, as_of: date, names: Sequence[str]) -> list[Match]:
        records = self._store.as_of_for_cve("cve", cve_id, as_of).to_pylist()
        return (
            self._matcher.match(records[0]["vendors"], records[0]["products"], names)
            if records
            else []
        )

    def watch(self, as_of: date, k: int, profile: Profile | None) -> Watch:
        """The same top k as `rank_global` / `rank_profile` stories, plus the pool behind it."""
        rows = self._eligible(as_of, profile)
        top = sorted(rows, key=by_score)[:k]
        return Watch(pool=frozenset(r.cve_id for r in rows), top=frozenset(r.cve_id for r in top))

    def story(self, story_id: str, as_of: date) -> StoryDetail:
        """Raises `StoryNotFoundError` when nothing mentions the CVE by `as_of`."""
        story = build_story(self._store, story_id, as_of)
        records = self._store.as_of_for_cve("cve", story_id, as_of).to_pylist()
        record = records[0] if records else None
        cwes = tuple(c for c in ((record or {}).get("cwes") or []) if isinstance(c, str))
        matches = (
            self._matcher.match(record["vendors"], record["products"], self._config.family_names)
            if record
            else []
        )
        alarms = self.trends(as_of, None)
        emerging = _is_emerging(matches, cwes, alarms)
        row = Scored(
            cve_id=story_id,
            title=self._title(story_id, records, as_of),
            first_seen=story.members[0].first_seen,
            likelihood=self._likelihood.score([story_id], as_of)[story_id],
            matches=[],
            relevance=1.0,
            momentum=self._config.trends.momentum_bonus if emerging else 1.0,
            emerging=emerging,
            cwes=cwes,
            ai=any(m.family in AI_FAMILIES for m in matches),
        )
        return StoryDetail(**summary(row).model_dump(), members=story.members)

    def edited_after_count(self, as_of: date) -> int:
        """Pool records whose CNA edit is later than `as_of`: their matching may use post-D
        product names (no history kept), so E1 reports the count (AGENTS.md)."""
        updated = self._store.pool(as_of, self._config.pool_days).column("date_updated")
        return sum(1 for d in updated.to_pylist() if d is not None and d > as_of)

    def _eligible(self, as_of: date, profile: Profile | None) -> list[Scored]:
        """The whole pool without a profile, else only the CVEs in the profile's families."""
        rows = self._score_pool(as_of, profile)
        return rows if profile is None else [r for r in rows if r.matches]

    def _score_pool(self, as_of: date, profile: Profile | None) -> list[Scored]:
        rows = self._store.pool(as_of, self._config.pool_days).to_pylist()
        likelihoods = self._likelihood.score([r["cve_id"] for r in rows], as_of)
        alarms = self.trends(as_of, profile)
        return [self._score(r, likelihoods[r["cve_id"]], profile, alarms) for r in rows]

    def _score(
        self,
        row: dict[str, Any],
        likelihood: Likelihood,
        profile: Profile | None,
        alarms: Sequence[TrendAlarm],
    ) -> Scored:
        relevance = 1.0
        cwes = tuple(c for c in (row["cwes"] or []) if isinstance(c, str))
        # match every family once: the profile's matches are a subset, and AI tooling is flagged
        # whatever the reader ticked
        everything = self._matcher.match(row["vendors"], row["products"], self._config.family_names)
        matches = everything
        if profile is not None:
            wanted = {a.family for a in profile.assets}
            matches = [m for m in everything if m.family in wanted]
            relevance = self._relevance(profile, matches)
        emerging = _is_emerging(matches, cwes, alarms)
        momentum = self._config.trends.momentum_bonus if emerging else 1.0
        return Scored(
            cve_id=row["cve_id"],
            title=record_title(row) or row["cve_id"],
            first_seen=row["first_seen"],
            likelihood=likelihood,
            matches=matches if profile is not None else [],
            relevance=relevance,
            momentum=momentum,
            emerging=emerging,
            cwes=cwes,
            ai=any(m.family in AI_FAMILIES for m in everything),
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
    """ "Vendor Product" from the CNA record, or "" when it names neither.

    "+N" says how many more products the record lists, so a multi-product record
    (Windows lists a dozen) is not read as only its first one.
    """
    products = row["products"] or []
    more = len(set(products)) - 1
    parts = [
        row["vendors"][0] if row["vendors"] else "",
        products[0] if products else "",
        f"+{more}" if more > 0 else "",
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
        momentum=r.momentum,
        score=r.score,
    )


def _is_emerging(
    matches: Sequence[Match], cwes: Sequence[str], alarms: Sequence[TrendAlarm]
) -> bool:
    families = {m.family for m in matches}
    for alarm in alarms:
        if alarm.kind == "family" and alarm.key in families:
            return True
        if alarm.kind == "cwe" and alarm.key in cwes:
            return True
    return False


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
    return [*r.likelihood.reasons, *family, *ai_reason(r)]


def ai_reason(r: Scored) -> list[ReasonCode]:
    """F11 tag: the frontend's AI-tooling filter keys on it."""
    if not r.ai:
        return []
    return [ReasonCode(code="ai_stack", value="yes", source="CVE.org", seen_on=r.first_seen)]


def summary(r: Scored) -> StorySummary:
    return StorySummary(
        id=r.cve_id,
        title=r.title,
        score=breakdown(r),
        reasons=reasons(r),
        matched_families=[m.family for m in r.matches],
        contested=r.likelihood.contested,
        emerging=r.emerging,
    )
