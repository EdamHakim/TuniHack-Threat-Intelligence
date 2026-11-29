"""Ranking metrics over (day, cve_id, label, score) frames (F4). Days without rows are absent."""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score


def _day_hits(frame: pd.DataFrame, score: str, k: int) -> list[tuple[int, int]]:
    """(positives in top k, positives) per day; ties break on cve_id, null scores last."""
    out: list[tuple[int, int]] = []
    for _, g in frame.groupby("day"):
        g = g.sort_values([score, "cve_id"], ascending=[False, True], na_position="last")
        labels = g["label"].to_numpy(dtype=int)
        out.append((int(labels[:k].sum()), int(labels.sum())))
    return out


def precision_at_k(frame: pd.DataFrame, score: str, k: int) -> float:
    return float(np.mean([h / k for h, _ in _day_hits(frame, score, k)]))


def recall_at_k(frame: pd.DataFrame, score: str, k: int) -> float:
    return float(np.mean([h / t for h, t in _day_hits(frame, score, k) if t > 0]))


def auc_pr(frame: pd.DataFrame, score: str) -> float:
    s = frame[score].astype(float)
    return float(average_precision_score(frame["label"], s.fillna(s.min())))


def precision_ci(
    frame: pd.DataFrame, score: str, k: int, reps: int = 1000, seed: int = 0
) -> list[float]:
    """95% interval of mean daily precision@k, resampling whole ISO weeks (days within a week
    share CVEs, so they are not independent)."""
    days = sorted(frame["day"].unique())
    daily = np.array([h / k for h, _ in _day_hits(frame, score, k)])  # same order as `days`
    week = pd.to_datetime(pd.Series(days)).dt.isocalendar()
    groups = [
        daily[idx]
        for idx in pd.Series(range(len(days))).groupby([week.year, week.week]).groups.values()
    ]
    rng = np.random.default_rng(seed)
    stats = [
        np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]).mean()
        for _ in range(reps)
    ]
    return [float(np.quantile(stats, 0.025)), float(np.quantile(stats, 0.975))]
