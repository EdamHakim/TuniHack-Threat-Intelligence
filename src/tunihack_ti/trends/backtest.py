"""Backtest F7 alarms against later KEV additions (label only — never a detector feature)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import TYPE_CHECKING

from tunihack_ti.settings import Trends
from tunihack_ti.store import Store
from tunihack_ti.trends.alarms import alarms_as_of

if TYPE_CHECKING:
    # type only: importing tunihack_ti.rank here makes `import tunihack_ti.trends` circular
    # (rank.ranking imports trends back)
    from tunihack_ti.rank.families import FamilyMatcher


@dataclass(frozen=True, slots=True)
class BacktestResult:
    alarms: int
    hits: int
    false_alarms: int
    median_lead_days: float | None


def backtest_alarms(
    store: Store,
    matcher: FamilyMatcher,
    start: date,
    end: date,
    cfg: Trends,
    family_names: Sequence[str],
    label_days: int,
) -> BacktestResult:
    """Walk each day in `[start, end]` and score newly raised alarms against later KEV.

    An alarm first raised on day D is a hit when some CVE that matches the alarm key enters
    KEV in `(D, D + label_days]`. Lead time is `kev_first_seen - D`: a KEV entry already public
    when the alarm fired is not something the alarm anticipated.
    """
    seen: set[tuple[str, str, date]] = set()  # kind, key, since — one credit per burst run
    hits = 0
    false_alarms = 0
    leads: list[int] = []

    day = start
    while day <= end:
        for alarm in alarms_as_of(store, matcher, day, cfg, family_names):
            token = (alarm.kind, alarm.key, alarm.since)
            if token in seen:
                continue
            seen.add(token)
            lead = _lead_days(store, matcher, alarm.kind, alarm.key, day, label_days)
            if lead is None:
                false_alarms += 1
            else:
                hits += 1
                leads.append(lead)
        day += timedelta(days=1)

    return BacktestResult(
        alarms=len(seen),
        hits=hits,
        false_alarms=false_alarms,
        median_lead_days=float(median(leads)) if leads else None,
    )


def _lead_days(
    store: Store,
    matcher: FamilyMatcher,
    kind: str,
    key: str,
    raised: date,
    label_days: int,
) -> int | None:
    horizon = raised + timedelta(days=label_days)
    rows = store.as_of("kev", horizon).to_pylist()
    best: int | None = None
    for row in rows:
        added: date = row["first_seen"]
        if added <= raised or added > horizon:
            continue
        cves = store.as_of_for_cve("cve", row["cve_id"], added).to_pylist()
        if not cves:
            continue
        cve = cves[0]
        if (
            kind == "cwe"
            and key in (cve["cwes"] or [])
            or kind == "family"
            and matcher.match(cve["vendors"], cve["products"], [key])
        ):
            lead = (added - raised).days
            best = lead if best is None else min(best, lead)
    return best
