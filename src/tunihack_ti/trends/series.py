"""Build daily family and CWE birth series from the point-in-time store (F7)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from tunihack_ti.store import Store
from tunihack_ti.trends.schema import DailySeries

if TYPE_CHECKING:
    # type only: importing tunihack_ti.rank here makes `import tunihack_ti.trends` circular
    # (rank.ranking imports trends back)
    from tunihack_ti.rank.families import FamilyMatcher


def build_series(
    store: Store,
    matcher: FamilyMatcher,
    start: date,
    end: date,
    family_names: Sequence[str],
) -> list[DailySeries]:
    """Daily CVE-birth counts per family and per CWE in `[start, end]` (inclusive).

    Empty `family_names` skips family series; CWE series are still built. KEV is never read.
    """
    if end < start:
        return []
    rows = store.cve_births(start, end).to_pylist()
    family_counts: dict[str, dict[date, int]] = {f: defaultdict(int) for f in family_names}
    cwe_counts: dict[str, dict[date, int]] = defaultdict(lambda: defaultdict(int))

    for row in rows:
        day: date = row["first_seen"]
        if family_names:
            for match in matcher.match(row["vendors"], row["products"], family_names):
                family_counts[match.family][day] += 1
        for cwe in _cwes(row):
            cwe_counts[cwe][day] += 1

    days = _days(start, end)
    series = [
        DailySeries(key=name, kind="family", counts=_filled(counts, days))
        for name, counts in family_counts.items()
    ]
    series.extend(
        DailySeries(key=cwe, kind="cwe", counts=_filled(counts, days))
        for cwe, counts in sorted(cwe_counts.items())
    )
    return series


def _cwes(row: dict[str, Any]) -> Sequence[str]:
    raw = row.get("cwes") or []
    return [c for c in raw if isinstance(c, str) and c]


def _days(start: date, end: date) -> list[date]:
    out: list[date] = []
    day = start
    while day <= end:
        out.append(day)
        day += timedelta(days=1)
    return out


def _filled(counts: dict[date, int], days: Sequence[date]) -> dict[date, int]:
    return {d: int(counts.get(d, 0)) for d in days}
