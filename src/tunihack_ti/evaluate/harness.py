"""E1 orchestrator: replay every day of a window, rank the pool with each source, score it.

Point in time: each source sees only data public on D (the store's gate). Only the label
reads KEV past D, and it is never handed to a source.
"""

from datetime import date, timedelta
from statistics import fmean

from tunihack_ti.evaluate.metrics import order
from tunihack_ti.evaluate.schema import EvalConfig, Evidence, SourceResult, Window
from tunihack_ti.evaluate.tally import SourceTally
from tunihack_ti.rank.likelihood import LikelihoodSource
from tunihack_ti.settings import Split
from tunihack_ti.store import Store

PROTOTYPE = "prototype"
BASELINE_NAMES = ("cvss", "epss")


def windows(split: Split) -> dict[str, Window]:
    """The scored windows. Train is not scored: the model fits on it."""
    return {
        "validate": Window("validate", split.validate_start, split.validate_end),
        "test": Window("test", split.test_start, split.test_end),
    }


def positives_on(day: date, pool: list[str], kev: dict[str, date], label_days: int) -> set[str]:
    """The frozen label: positive on D when D < KEV dateAdded ≤ D + label_days."""
    horizon = day + timedelta(days=label_days)
    return {c for c in pool if c in kev and day < kev[c] <= horizon}


class Evaluator:
    def __init__(
        self,
        store: Store,
        sources: dict[str, LikelihoodSource],
        prototype_source: str,
        config: EvalConfig,
    ) -> None:
        """`sources` must hold "prototype" and both baselines."""
        self._store = store
        self._sources = sources
        self._prototype_source = prototype_source
        self._config = config

    def run(self, window: Window) -> Evidence:
        kev = self._store.kev_dates()
        tallies = {name: SourceTally(name, self._config) for name in self._sources}
        positives_per_day: list[int] = []
        edited_after: set[str] = set()
        day = window.start
        while day <= window.end:
            positives_per_day.append(self._day(day, kev, tallies, edited_after))
            day += timedelta(days=1)
        results = [t.result(kev) for t in tallies.values()]
        return self._evidence(window, results, positives_per_day, len(edited_after))

    def _day(
        self,
        day: date,
        kev: dict[str, date],
        tallies: dict[str, SourceTally],
        edited_after: set[str],
    ) -> int:
        pool = self._store.pool(day, self._config.pool_days).to_pylist()
        ids = [r["cve_id"] for r in pool]
        # matching may have used a post-D CNA edit (no history kept): counted, AGENTS.md
        edited_after.update(
            r["cve_id"] for r in pool if r["date_updated"] and r["date_updated"] > day
        )
        positives = positives_on(day, ids, kev, self._config.label_days)
        for name, source in self._sources.items():
            values = {c: s.value for c, s in source.score(ids, day).items()}
            tallies[name].add_day(day, values, order(values), positives)
        return len(positives)

    def _evidence(
        self,
        window: Window,
        results: list[SourceResult],
        positives_per_day: list[int],
        edited_after: int,
    ) -> Evidence:
        k = self._config.k
        positive_days = [p for p in positives_per_day if p]
        by_name = {r.name: r for r in results}
        prototype = by_name[PROTOTYPE].precision
        return Evidence(
            window=window,
            k=k,
            label_days=self._config.label_days,
            pool_days=self._config.pool_days,
            prototype_source=self._prototype_source,
            days=len(positives_per_day),
            days_with_positive=len(positive_days),
            # the best any ranking could do: all positives first
            oracle_precision=fmean(min(k, p) / k for p in positives_per_day),
            oracle_recall=fmean(min(k, p) / p for p in positive_days) if positive_days else None,
            edited_after=edited_after,
            success=all(prototype > by_name[b].precision for b in BASELINE_NAMES),
            sources=results,
        )
