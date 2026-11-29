"""API contract (DESIGN §5). The frontend codes against these models."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ReasonCode(BaseModel):
    code: str  # the frontend renders the sentence from this code; the backend never sends text
    value: float | str | None
    source: str
    seen_on: date | None


class ScoreBreakdown(BaseModel):
    likelihood: float
    relevance: float
    momentum: float
    score: float


class StoryItem(BaseModel):
    id: str
    kind: Literal["cve", "advisory", "poc", "kev"]
    source: str
    first_seen: date
    url: str


class StorySummary(BaseModel):
    id: str
    title: str
    score: ScoreBreakdown
    reasons: list[ReasonCode]
    matched_families: list[str]
    contested: bool
    emerging: bool


class StoryDetail(StorySummary):
    members: list[StoryItem]  # sorted by first_seen: this is the timeline


class BriefSentence(BaseModel):
    text: str
    source_id: str  # the cited text: the CVE id or an advisory id from the story
    source: str
    date: date


class StoryBrief(BaseModel):
    """F15: an AI-written summary of one story; empty sentences when grounded is False."""

    sentences: list[BriefSentence]
    grounded: bool
    cached: bool = False


class BriefRequest(BaseModel):
    as_of: date
    lang: Literal["en", "fr"]


class RankResponse(BaseModel):
    profile: str
    as_of: date
    k: int
    stories: list[StorySummary]
    global_watch: list[StorySummary]


class RankedCve(BaseModel):
    cve_id: str
    score: ScoreBreakdown
    reasons: list[ReasonCode]
    contested: bool


class GlobalRankResponse(BaseModel):
    as_of: date
    k: int
    cves: list[RankedCve]


class TrendAlarm(BaseModel):
    key: str
    kind: Literal["family", "cwe"]
    since: date
    statistic: float


class TrendsResponse(BaseModel):
    as_of: date
    alarms: list[TrendAlarm]


class GraphNode(BaseModel):
    id: str
    kind: Literal["asset", "story", "item"]
    label: str
    score: float | None


class GraphEdge(BaseModel):
    source: str
    target: str


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ReplayEvent(BaseModel):
    cve_id: str
    kev_date: date
    first_top20: date | None
    lead_days: int | None


class ReplayResponse(BaseModel):
    events: list[ReplayEvent]


class EvaluationResponse(BaseModel):
    metrics: dict[str, float]
    misses: list[ReplayEvent]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    profile: str | None
    as_of: date


class AskResponse(BaseModel):
    answer: str  # empty when grounded is False; the frontend shows its fallback text
    story_ids: list[str]  # the ids the answer cites, all from the ranked list it was shown
    grounded: bool


class AskStatus(BaseModel):
    enabled: bool  # False when no LLM key is set; the UI then hides the assistant
