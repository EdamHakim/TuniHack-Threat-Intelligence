import pandas as pd
import pytest

from tunihack_ti.model.metrics import auc_pr, precision_at_k, recall_at_k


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
