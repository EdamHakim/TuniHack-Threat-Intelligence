"""Ranking metrics, pure functions over plain values (no numpy needed for these sizes)."""

import random
from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from operator import itemgetter
from statistics import fmean

from tunihack_ti.evaluate.schema import Interval

UNKNOWN_SCORE = -1.0  # below every real score (all sources are ≥ 0): unknown ranks last


def order(values: dict[str, float | None]) -> list[str]:
    """CVE IDs best first; unknown last; ties broken by CVE ID so every run is identical."""
    # lambda: the key needs `values`; same order as rank.ranking.by_likelihood
    return sorted(values, key=lambda c: (values[c] is None, -(values[c] or 0.0), c))


def average_precision(scored: Sequence[tuple[float, bool]]) -> float | None:
    """Area under the precision-recall curve as step-wise average precision; None without
    positives. Ties keep input order (stable sort), which `order` already made deterministic."""
    total = sum(1 for _, positive in scored if positive)
    if total == 0:
        return None
    hits = 0
    area = 0.0
    for i, (_, positive) in enumerate(sorted(scored, key=itemgetter(0), reverse=True), start=1):
        if positive:
            hits += 1
            area += hits / i
    return area / total


def week_block_interval(values: Sequence[tuple[date, float]], reps: int, seed: int) -> Interval:
    """95% interval of the mean, resampling whole ISO weeks: neighbouring days share most of
    their pool, so resampling single days would make the interval look too narrow."""
    weeks: defaultdict[tuple[int, int], list[float]] = defaultdict(list)
    for day, value in values:
        iso = day.isocalendar()
        weeks[(iso.year, iso.week)].append(value)
    blocks = list(weeks.values())
    rng = random.Random(seed)
    means = sorted(
        fmean([v for block in rng.choices(blocks, k=len(blocks)) for v in block])
        for _ in range(reps)
    )
    return Interval(low=means[round(0.025 * (reps - 1))], high=means[round(0.975 * (reps - 1))])
