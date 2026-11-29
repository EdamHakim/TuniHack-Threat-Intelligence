from datetime import date

import numpy as np
import pandas as pd
import pytest

from tunihack_ti.model.metrics import auc_pr, precision_at_k, precision_ci, recall_at_k


def _f(rows):
    return pd.DataFrame(rows, columns=["day", "cve_id", "label", "s"])


def test_precision_short_day_divides_by_k():
    f = _f([("d1", "A", 1, 3.0), ("d1", "B", 0, 2.0), ("d1", "C", 0, 1.0)])
    assert precision_at_k(f, "s", 20) == pytest.approx(1 / 20)


def test_recall_skips_days_without_positives():
    f = _f([("d1", "A", 1, 1.0), ("d2", "B", 0, 1.0)])
    assert recall_at_k(f, "s", 20) == 1.0


def test_ties_break_on_cve_id_and_null_last():
    f = _f([("d", "B", 1, 1.0), ("d", "A", 0, 1.0), ("d", "C", 1, None)])
    assert precision_at_k(f, "s", 1) == 0.0  # A beats B on the tie
    assert recall_at_k(f, "s", 2) == 0.5  # null C is last


def test_auc_pr_null_is_minimum():
    f = _f([("d", "A", 1, 0.9), ("d", "B", 0, 0.5), ("d", "C", 0, None)])
    assert auc_pr(f, "s") == 1.0


def test_precision_ci_contains_mean_and_is_reproducible():
    rng = np.random.default_rng(0)
    days = pd.date_range("2025-01-01", periods=60).date
    f = pd.DataFrame(
        {
            "day": np.repeat(days, 30),
            "cve_id": [f"C{i}" for i in range(1800)],
            "label": rng.random(1800) < 0.05,
            "s": rng.random(1800),
        }
    )
    lo, hi = precision_ci(f, "s", 20)
    assert lo <= precision_at_k(f, "s", 20) <= hi and [lo, hi] == precision_ci(f, "s", 20)


def test_precision_ci_single_week_without_positives():
    f = pd.DataFrame({"day": [date(2025, 1, 1)] * 5, "cve_id": list("abcde"), "label": 0, "s": 1.0})
    assert precision_ci(f, "s", 20) == [0.0, 0.0]
