"""Backtest F7 alarms against later KEV additions (label only — never a detector feature).

An alarm on key K, burst start S, first raised on day D is a **hit** when a CVE of K born
during the burst (`S ≤ published ≤ D`) enters KEV in `(D, D + label_days]`. Lead time is
`kev_added − D`. A KEV entry public by D, or a K CVE from outside the burst, earns nothing.

The **base rate** is the same test on random days: for each alarm, the share of days d in the
window where K CVEs born in the same-length window ending on d enter KEV in `(d, d + label]`.
Lift = hit rate ÷ base rate; a lift near 1 means the alarms do no better than chance.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, median
from typing import TYPE_CHECKING

from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.trends.alarms import alarms_as_of

if TYPE_CHECKING:
    # type only: importing tunihack_ti.rank here makes `import tunihack_ti.trends` circular
    # (rank.ranking imports trends back)
    from tunihack_ti.rank.families import FamilyMatcher

# (kind, key) → (published, kev_added) of every CVE of that key that is in KEV
Exploited = dict[tuple[str, str], list[tuple[date, date]]]


@dataclass(frozen=True, slots=True)
class BacktestResult:
    alarms: int
    hits: int
    false_alarms: int
    median_lead_days: float | None
    base_rate: float | None  # expected hit rate of the same keys and burst lengths on any day
    lift: float | None  # (hits / alarms) / base_rate


@dataclass(frozen=True, slots=True)
class Raised:
    kind: str
    key: str
    since: date
    day: date  # first day the alarm was active


def backtest_alarms(
    store: Store,
    matcher: FamilyMatcher,
    start: date,
    end: date,
    cfg: Trends,
    family_names: Sequence[str],
    label_days: int,
) -> BacktestResult:
    """Walk each day in `[start, end]`, then score each newly raised alarm (module docstring)."""
    raised = _raised(store, matcher, start, end, cfg, family_names)
    history = start - timedelta(days=cfg.history_days)
    exploited = _exploited(store, matcher, family_names, history, end)
    leads = [
        lead
        for r in raised
        if (lead := _lead(exploited, r.kind, r.key, r.since, r.day, label_days)) is not None
    ]
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    base_rate = (
        fmean(_control_rate(exploited, r, days, label_days) for r in raised) if raised else None
    )
    hit_rate = len(leads) / len(raised) if raised else None
    return BacktestResult(
        alarms=len(raised),
        hits=len(leads),
        false_alarms=len(raised) - len(leads),
        median_lead_days=float(median(leads)) if leads else None,
        base_rate=base_rate,
        lift=hit_rate / base_rate if hit_rate is not None and base_rate else None,
    )


def _raised(
    store: Store,
    matcher: FamilyMatcher,
    start: date,
    end: date,
    cfg: Trends,
    family_names: Sequence[str],
) -> list[Raised]:
    """Each burst run once, on the first day its alarm was active."""
    seen: dict[tuple[str, str, date], Raised] = {}
    day = start
    while day <= end:
        for alarm in alarms_as_of(store, matcher, day, cfg, family_names):
            token = (alarm.kind, alarm.key, alarm.since)
            seen.setdefault(token, Raised(alarm.kind, alarm.key, alarm.since, day))
        day += timedelta(days=1)
    return list(seen.values())


def _exploited(
    store: Store, matcher: FamilyMatcher, family_names: Sequence[str], start: date, end: date
) -> Exploited:
    """KEV CVEs born in `[start, end]`, keyed by family and CWE exactly like the series."""
    kev = _kev_added(store)
    out: Exploited = defaultdict(list)
    for row in store.cve_births(start, end).to_pylist():
        added = kev.get(row["cve_id"])
        if added is None:
            continue
        born: date = row["first_seen"]
        for match in matcher.match(row["vendors"], row["products"], family_names):
            out[("family", match.family)].append((born, added))
        for cwe in row["cwes"] or []:
            out[("cwe", cwe)].append((born, added))
    return out


def _kev_added(store: Store) -> dict[str, date]:
    # the label may look past any D; it never feeds the detector
    return {r["cve_id"]: r["first_seen"] for r in store.as_of("kev", date.max).to_pylist()}


def _lead(
    exploited: Exploited,
    kind: str,
    key: str,
    born_from: date,
    raised: date,
    label_days: int,
) -> int | None:
    horizon = raised + timedelta(days=label_days)
    leads = [
        (added - raised).days
        for born, added in exploited.get((kind, key), [])
        if born_from <= born <= raised and raised < added <= horizon
    ]
    return min(leads, default=None)


def _control_rate(exploited: Exploited, r: Raised, days: Sequence[date], label_days: int) -> float:
    width = r.day - r.since
    return fmean(
        _lead(exploited, r.kind, r.key, d - width, d, label_days) is not None for d in days
    )
