"""Per-source running totals over the days of a window, turned into one `SourceResult`."""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from statistics import fmean, median

from tunihack_ti.evaluate.metrics import UNKNOWN_SCORE, average_precision, week_block_interval
from tunihack_ti.evaluate.schema import (
    DayOutcome,
    EvalConfig,
    FalseAlarm,
    Miss,
    SourceResult,
)

MAX_FALSE_ALARMS = 25  # shortcut: the most frequent ones only; raise it if the report needs more


@dataclass(slots=True)
class Closest:
    """A positive CVE's best rank so far, and how many positive days it had in the pool."""

    rank: int
    day: date
    value: float | None
    days_positive: int


class SourceTally:
    def __init__(self, name: str, config: EvalConfig) -> None:
        self.name = name
        self._config = config
        self._days: list[DayOutcome] = []
        self._scored: list[tuple[float, bool]] = []
        self._closest: dict[str, Closest] = {}
        self._first_flag: dict[str, date] = {}
        self._false_days: Counter[str] = Counter()

    def add_day(
        self, day: date, values: dict[str, float | None], ranked: list[str], positives: set[str]
    ) -> None:
        """`ranked`: the whole pool, best first. `positives`: pool CVEs entering KEV in 90 days."""
        k = self._config.k
        hits = sum(1 for c in ranked[:k] if c in positives)
        self._days.append(DayOutcome(day=day, hits=hits, positives=len(positives)))
        for rank, cve_id in enumerate(ranked, start=1):
            value = values[cve_id]
            positive = cve_id in positives
            self._scored.append((UNKNOWN_SCORE if value is None else value, positive))
            if positive:
                self._track_positive(cve_id, rank, day, value)
            elif rank <= k:
                self._false_days[cve_id] += 1

    def result(self, kev: dict[str, date]) -> SourceResult:
        reps, seed = self._config.bootstrap_reps, self._config.seed
        precision_days = [(d.day, d.hits / self._config.k) for d in self._days]
        recall_days = [(d.day, d.hits / d.positives) for d in self._days if d.positives]
        leads = [(kev[c] - day).days for c, day in self._first_flag.items()]
        return SourceResult(
            name=self.name,
            precision=fmean(v for _, v in precision_days),
            precision_ci=week_block_interval(precision_days, reps, seed),
            recall=fmean(v for _, v in recall_days) if recall_days else None,
            recall_ci=week_block_interval(recall_days, reps, seed) if recall_days else None,
            auc_pr=average_precision(self._scored),
            median_lead_days=median(leads) if leads else None,
            flagged=len(self._first_flag),
            positive_cves=len(self._closest),
            misses=self._misses(kev),
            false_alarms=[
                FalseAlarm(cve_id=c, days_in_top=n, kev_added=kev.get(c))
                for c, n in self._false_days.most_common(MAX_FALSE_ALARMS)
            ],
        )

    def _track_positive(self, cve_id: str, rank: int, day: date, value: float | None) -> None:
        if rank <= self._config.k:
            self._first_flag.setdefault(cve_id, day)
        seen = self._closest.get(cve_id)
        if seen is None:
            self._closest[cve_id] = Closest(rank=rank, day=day, value=value, days_positive=1)
            return
        seen.days_positive += 1
        if rank < seen.rank:
            seen.rank, seen.day, seen.value = rank, day, value

    def _misses(self, kev: dict[str, date]) -> list[Miss]:
        misses = [
            Miss(
                cve_id=c,
                kev_added=kev[c],
                best_rank=s.rank,
                best_day=s.day,
                likelihood_on_best_day=s.value,
                days_positive=s.days_positive,
            )
            for c, s in self._closest.items()
            if c not in self._first_flag
        ]
        return sorted(misses, key=lambda m: (m.best_rank, m.cve_id))  # closest calls first
