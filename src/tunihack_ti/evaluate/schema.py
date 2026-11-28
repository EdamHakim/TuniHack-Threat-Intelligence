"""Types for E1 evidence. Every number in them comes from `make evidence`, never typed by hand."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # type only: importing tunihack_ti.trends before tunihack_ti.rank hits their import cycle
    from tunihack_ti.trends import BacktestResult


@dataclass(frozen=True, slots=True)
class EvalConfig:
    k: int
    pool_days: int
    label_days: int
    bootstrap_reps: int
    seed: int


@dataclass(frozen=True, slots=True)
class Window:
    name: str
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class Interval:
    """95% week-block bootstrap interval."""

    low: float
    high: float


@dataclass(frozen=True, slots=True)
class DayOutcome:
    """One ranking source on one day: positives in its top K, positives in the pool."""

    day: date
    hits: int
    positives: int


@dataclass(frozen=True, slots=True)
class Miss:
    """False negative: a CVE that entered KEV within 90 days but was never in the top K
    while it was a positive. `best_*` is its closest call."""

    cve_id: str
    kev_added: date
    best_rank: int
    best_day: date
    likelihood_on_best_day: float | None
    days_positive: int


@dataclass(frozen=True, slots=True)
class FalseAlarm:
    """False positive: a CVE in the top K on days when it did not enter KEV within 90 days.
    `kev_added` is set when it entered KEV later than that (or before the window ended)."""

    cve_id: str
    days_in_top: int
    kev_added: date | None


@dataclass(frozen=True, slots=True)
class SourceResult:
    name: str
    precision: float  # precision@K, mean over all days
    precision_ci: Interval
    recall: float | None  # recall@K, mean over days with at least one positive
    recall_ci: Interval | None
    auc_pr: float | None  # average precision over every (day, CVE) pair
    median_lead_days: float | None  # KEV dateAdded − first day in the top K, flagged CVEs only
    flagged: int  # positive CVEs that were in the top K on at least one positive day
    positive_cves: int
    misses: list[Miss]
    false_alarms: list[FalseAlarm]


@dataclass(frozen=True, slots=True)
class Evidence:
    window: Window
    k: int
    label_days: int
    pool_days: int
    prototype_source: str  # the `rank.likelihood` source scored as "prototype"
    days: int
    days_with_positive: int
    oracle_precision: float
    oracle_recall: float | None
    edited_after: int  # pool CVEs whose CNA record was edited after the day they were scored
    success: bool  # prototype beats both baselines on precision@K (DESIGN §4)
    sources: list[SourceResult]
    burst_backtest: BacktestResult | None = None  # F7 alarms vs later KEV, set by the CLI
