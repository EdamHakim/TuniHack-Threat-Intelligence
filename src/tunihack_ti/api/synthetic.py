"""SYNTHETIC stories so the UI can be built before F3/F5/F7/F8/F9 land. Not real data.

A seeded generator spreads fake CVE stories over the test window. Every endpoint rebuilds
day D only from rows that exist on D, like the real store will (point-in-time rule).

shortcut: fixture only, delete this module when the endpoints read the real store and model.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from typing import Literal

from tunihack_ti.api.schemas import (
    GlobalRankResponse,
    GraphEdge,
    GraphNode,
    GraphResponse,
    RankedCve,
    RankResponse,
    ReasonCode,
    ReplayEvent,
    ScoreBreakdown,
    StoryDetail,
    StoryItem,
    StorySummary,
    TrendAlarm,
)
from tunihack_ti.profiles import WEIGHTS, Profile
from tunihack_ti.settings import get_settings

OUTSIDE_RELEVANCE = 0.1  # shortcut: placeholder weight for families outside the profile, until F5
FIRST_DAY = date(2025, 6, 1)  # a month before the test window, so day one already has a pool
LAST_DAY = date(2026, 6, 30)
COUNT = 1800

# family, is AI/LLM tooling, sampling weight, vendor KEV entries before the window (made up)
FAMILIES: list[tuple[str, bool, float, int]] = [
    ("Langflow", True, 3, 1),
    ("Ollama", True, 3, 0),
    ("vLLM", True, 2, 0),
    ("LangChain", True, 2, 0),
    ("ComfyUI", True, 2, 0),
    ("MLflow", True, 2, 1),
    ("Gradio", True, 2, 0),
    ("WordPress", False, 5, 6),
    ("WooCommerce", False, 2, 1),
    ("PHP", False, 2, 4),
    ("MySQL", False, 1, 1),
    ("Nginx", False, 2, 1),
    ("Fortinet VPN", False, 3, 18),
    ("Windows Server", False, 5, 140),
    ("Microsoft Exchange Server", False, 2, 31),
    ("Progress MOVEit Transfer", False, 1, 6),
    ("Citrix NetScaler ADC", False, 2, 12),
    ("Palo Alto PAN-OS", False, 2, 11),
    ("Joomla", False, 2, 3),
    ("Atlassian Confluence", False, 2, 9),
    ("Apache Tomcat", False, 2, 5),
    ("Ivanti Connect Secure", False, 2, 22),
    ("Cisco IOS XE", False, 2, 15),
    ("Siemens SIMATIC", False, 2, 0),
]
AI = {f for f, ai, _, _ in FAMILIES if ai}
VENDOR_KEV = {f: n for f, _, _, n in FAMILIES}
WEAKNESSES = [
    ("code injection", "CWE-94"),
    ("path traversal", "CWE-22"),
    ("SQL injection", "CWE-89"),
    ("authentication bypass", "CWE-287"),
    ("unsafe deserialization", "CWE-502"),
    ("heap overflow", "CWE-122"),
    ("request forgery", "CWE-918"),
    ("privilege escalation", "CWE-269"),
    ("cross-site scripting", "CWE-79"),
]


@dataclass(frozen=True)
class Syn:
    id: str
    title: str
    family: str
    cwe: str
    published: date
    cvss: float
    base: float  # likelihood before any exploitation signal shows up
    automatable: bool
    kev: date | None
    members: list[tuple[str, str, date]] = field(default_factory=list)  # kind, source, first seen


def _days(d: date, n: int) -> date:
    return d + timedelta(days=n)


@cache
def stories() -> dict[str, Syn]:
    rng = random.Random(20251128)
    span = (LAST_DAY - FIRST_DAY).days
    names = [f for f, *_ in FAMILIES]
    weights = [w for _, _, w, _ in FAMILIES]
    out: dict[str, Syn] = {}
    for i in range(1, COUNT + 1):
        family = rng.choices(names, weights)[0]
        weakness, cwe = rng.choice(WEAKNESSES)
        published = _days(FIRST_DAY, rng.randrange(span))
        base = round(rng.betavariate(1.3, 6), 3)
        kev = (
            _days(published, rng.randint(4, 85))
            if rng.random() < min(0.8, base * 1.6) * 0.3
            else None
        )
        if kev and rng.random() < 0.75:
            base = round(
                min(0.9, base + rng.uniform(0.15, 0.4)), 3
            )  # most exploited ones show signals
        cvss = round(rng.uniform(6.5 if kev else 4.3, 10.0), 1)  # exploited ones skew severe
        if rng.random() < 0.06:
            cvss, base, kev = 9.8, round(rng.uniform(0.01, 0.06), 3), None  # severe but quiet
        sid = f"SYN-{i:04d}"
        members = [("cve", "NVD", published)]
        if rng.random() < 0.55:
            members.append(("advisory", "CERT-FR", _days(published, rng.randint(-6, 5))))
        if rng.random() < 0.25:
            members.append(("advisory", "ANCS", _days(published, rng.randint(0, 8))))
        for _ in range(int(base * 12 * rng.random())):
            members.append(("poc", "PoC-in-GitHub", _days(published, rng.randint(1, 30))))
        if kev:
            members.append(("kev", "CISA KEV", kev))
        out[sid] = Syn(
            id=sid,
            title=f"{family} {weakness}",
            family=family,
            cwe=cwe,
            published=published,
            cvss=cvss,
            base=base,
            automatable=rng.random() < 0.4 + base / 2,
            kev=kev,
            members=sorted(members, key=lambda m: m[2]),
        )
    return out


def _seen(s: Syn, day: date) -> list[tuple[str, str, date]]:
    return [m for m in s.members if m[2] <= day]


def _recent(family: str, day: date, days: int) -> int:
    return sum(
        1 for s in stories().values() if s.family == family and 0 <= (day - s.published).days < days
    )


Weights = tuple[tuple[str, float], ...] | None  # hashable profile: (family, weight) pairs


def _w(profile: Profile | None) -> Weights:
    return tuple((a.family, WEIGHTS[a.criticality]) for a in profile.assets) if profile else None


def _summary(s: Syn, day: date, w: Weights) -> StorySummary:
    seen = _seen(s, day)
    pocs = [m for m in seen if m[0] == "poc"]
    advisories = [m for m in seen if m[0] == "advisory"]
    age = (day - s.published).days
    likelihood = round(min(0.95, s.base + 0.05 * len(pocs) + 0.04 * bool(advisories)), 3)
    epss = round(min(0.97, s.base * (0.6 + 0.4 * min(1, age / 14))), 2)
    recent = _recent(s.family, day, 14)
    momentum = round(1 + min(0.3, 0.1 * max(0, recent - 1)), 2)
    vendor_kev = VENDOR_KEV[s.family] + sum(
        1 for o in stories().values() if o.family == s.family and o.kev and o.kev < day
    )

    weights = dict(w or ())
    matched = [s.family] if s.family in weights else []
    relevance = (weights[s.family] if matched else OUTSIDE_RELEVANCE) if w is not None else 1.0
    yesterday = _days(day, -1)

    # candidate reasons with a rough weight; the real ones come from SHAP (F4)
    cands: list[tuple[float, ReasonCode]] = [
        (epss, ReasonCode(code="epss", value=epss, source="FIRST", seen_on=yesterday)),
        (0.2, ReasonCode(code="cwe", value=s.cwe, source="CVE.org", seen_on=s.published)),
        (
            0.35 if s.automatable else 0.05,
            ReasonCode(
                code="ssvc_automatable",
                value="yes" if s.automatable else "no",
                source="CISA Vulnrichment",
                seen_on=_days(s.published, 2) if age >= 2 else None,
            ),
        ),
    ]
    if pocs:
        cands.append(
            (
                0.15 * len(pocs),
                ReasonCode(
                    code="poc_count", value=len(pocs), source="PoC-in-GitHub", seen_on=pocs[-1][2]
                ),
            )
        )
    if advisories:
        srcs = ", ".join(sorted({m[1] for m in advisories}))
        cands.append(
            (
                0.3,
                ReasonCode(
                    code="advisory_count",
                    value=len(advisories),
                    source=srcs,
                    seen_on=advisories[-1][2],
                ),
            )
        )
    if vendor_kev:
        cands.append(
            (
                min(0.6, vendor_kev / 40),
                ReasonCode(
                    code="vendor_kev_count", value=vendor_kev, source="CISA KEV", seen_on=yesterday
                ),
            )
        )
    reasons = [r for _, r in sorted(cands, key=lambda c: -c[0])[:3]]
    if w is not None and not matched:
        reasons = [
            ReasonCode(code="not_in_profile", value=None, source="profile", seen_on=None),
            *reasons[:2],
        ]
    if s.family in AI:
        # contract: AI-tooling items always carry ai_stack, the AI-stack view filters on it (F11)
        tag = ReasonCode(code="ai_stack", value="yes", source="RASSAD", seen_on=None)
        reasons = [*reasons[:2], tag]

    return StorySummary(
        id=s.id,
        title=s.title,
        score=ScoreBreakdown(
            likelihood=likelihood,
            relevance=relevance,
            momentum=momentum,
            score=round(likelihood * relevance * momentum, 4),
        ),
        reasons=reasons,
        matched_families=matched,
        contested=(s.cvss >= 9 and likelihood < 0.2) or (s.cvss < 6 and likelihood > 0.5),
        emerging=recent >= 3,
    )


def _pool(day: date) -> list[Syn]:
    days = get_settings().pool_days
    # CVEs already in KEV on D are left out of the pool (AGENTS.md label rule)
    return [
        s
        for s in stories().values()
        if 0 <= (day - s.published).days < days and (s.kev is None or s.kev > day)
    ]


@cache
def _ranked(day: date, w: Weights) -> tuple[StorySummary, ...]:
    return tuple(
        sorted((_summary(s, day, w) for s in _pool(day)), key=lambda x: (-x.score.score, x.id))
    )


def _cve_id(story_id: str) -> str:
    return story_id.replace("SYN-", "SYN-CVE-")


def rank(
    day: date, k: int, profile: Profile | None, baseline: str | None = None
) -> RankResponse | GlobalRankResponse:
    ranked = _ranked(day, _w(profile))
    if baseline == "cvss":
        # the plain CVSS list for the same day; our own score stays attached for comparison
        by_id = {r.id: r for r in ranked}
        pool = [s for s in _pool(day) if not profile or by_id[s.id].matched_families]
        pool.sort(key=lambda s: (-s.cvss, s.id))
        cves = [
            RankedCve(
                cve_id=_cve_id(s.id),
                score=by_id[s.id].score,
                reasons=[ReasonCode(code="cvss", value=s.cvss, source="NVD", seen_on=s.published)],
                contested=by_id[s.id].contested,
            )
            for s in pool[:k]
        ]
        return GlobalRankResponse(as_of=day, k=k, cves=cves)
    if profile is None:
        cves = [
            RankedCve(cve_id=_cve_id(r.id), score=r.score, reasons=r.reasons, contested=r.contested)
            for r in ranked[:k]
        ]
        return GlobalRankResponse(as_of=day, k=k, cves=cves)
    return RankResponse(
        profile=profile.id,
        as_of=day,
        k=k,
        stories=[r for r in ranked if r.matched_families][:k],
        global_watch=[r for r in ranked if not r.matched_families],
    )


def story(story_id: str, day: date) -> StoryDetail | None:
    s = stories().get(story_id)
    if s is None or s.published > day:
        return None  # did not exist yet on that day
    members = [
        StoryItem(
            id=_cve_id(s.id) if kind == "cve" else f"{s.id}-{kind.upper()}-{i}",
            kind=kind,  # pyright: ignore[reportArgumentType]
            source=src,
            first_seen=seen,
            url=f"https://example.org/synthetic/{s.id}/{kind}-{i}",
        )
        for i, (kind, src, seen) in enumerate(_seen(s, day))
    ]
    return StoryDetail(**_summary(s, day, None).model_dump(), members=members)


def _top_ids(day: date, k: int, w: Weights) -> set[str]:
    ranked = _ranked(day, w)
    return {r.id for r in (ranked if w is None else [r for r in ranked if r.matched_families])[:k]}


def replay(start: date, end: date, k: int, profile: Profile | None) -> list[ReplayEvent]:
    """KEV additions in [start, end], with the first day each one sat in our top k beforehand."""
    families = {a.family for a in profile.assets} if profile else None
    label_days = get_settings().label_days
    events: list[ReplayEvent] = []
    for s in sorted(stories().values(), key=lambda x: (x.kev or LAST_DAY, x.id)):
        if (
            s.kev is None
            or not start <= s.kev <= end
            or (families is not None and s.family not in families)
        ):
            continue
        day, first = max(s.published, _days(s.kev, -label_days)), None
        while day < s.kev:
            if s.id in _top_ids(day, k, _w(profile)):
                first = day
                break
            day = _days(day, 1)
        events.append(
            ReplayEvent(
                cve_id=_cve_id(s.id),
                kev_date=s.kev,
                first_top20=first,
                lead_days=(s.kev - first).days if first else None,
            )
        )
    return events


def trends(day: date, profile: Profile | None) -> list[TrendAlarm]:
    """Burst alarms: last 7 days against the 4 weeks before (a stand-in for CUSUM/EWMA, F7)."""
    families = {a.family for a in profile.assets} if profile else None
    alarms: list[TrendAlarm] = []
    keys: list[tuple[Literal["family", "cwe"], Callable[[Syn], str]]] = [
        ("family", lambda s: s.family),
        ("cwe", lambda s: s.cwe),
    ]
    for kind, key_of in keys:
        groups: dict[str, list[Syn]] = {}
        for s in stories().values():
            if families is not None and s.family not in families:
                continue
            if 0 <= (day - s.published).days < 35:
                groups.setdefault(key_of(s), []).append(s)
        for key, items in groups.items():
            week = [s for s in items if (day - s.published).days < 7]
            before = (len(items) - len(week)) / 4
            ratio = len(week) / max(before, 0.5)
            if len(week) >= 3 and ratio >= 2:
                alarms.append(
                    TrendAlarm(
                        key=key,
                        kind=kind,
                        since=min(s.published for s in week),
                        statistic=round(ratio, 1),
                    )
                )
    return sorted(alarms, key=lambda a: -a.statistic)


def graph(day: date, k: int, profile: Profile | None) -> GraphResponse:
    w = _w(profile)
    shown = [r for r in _ranked(day, w) if profile is None or r.matched_families][:k]
    # stories CISA confirmed in the last 14 days stay on the map, so the node can turn red
    confirmed = [
        _summary(s, day, w)
        for s in stories().values()
        if s.kev
        and 0 <= (day - s.kev).days < 14
        and (profile is None or s.family in {a.family for a in profile.assets})
    ]
    nodes: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []
    if profile:
        for a in profile.assets:
            nodes[f"asset:{a.family}"] = GraphNode(
                id=f"asset:{a.family}", kind="asset", label=a.family, score=None
            )
    for r in [*shown, *confirmed]:
        s = stories()[r.id]
        nodes[r.id] = GraphNode(id=r.id, kind="story", label=r.title, score=r.score.score)
        hub = f"asset:{s.family}"
        if hub not in nodes:
            nodes[hub] = GraphNode(id=hub, kind="asset", label=s.family, score=None)
        edges.append(GraphEdge(source=r.id, target=hub))
        for i, (kind, src, _) in enumerate(_seen(s, day)):
            if kind == "cve":
                continue
            item = f"{r.id}-{kind.upper()}-{i}"
            nodes[item] = GraphNode(id=item, kind="item", label=f"{kind}:{src}", score=None)
            edges.append(GraphEdge(source=item, target=r.id))
    return GraphResponse(nodes=list(nodes.values()), edges=edges)
