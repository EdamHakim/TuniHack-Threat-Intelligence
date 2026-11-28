from datetime import date, timedelta

import pytest

from tunihack_ti.evaluate.metrics import average_precision, order, week_block_interval


def test_order_best_first_unknown_last_ties_by_id():
    values = {"CVE-B": 0.5, "CVE-A": 0.5, "CVE-C": None, "CVE-D": 0.9}
    assert order(values) == ["CVE-D", "CVE-A", "CVE-B", "CVE-C"]


def test_average_precision_known_value():
    # hits at ranks 1 and 3: (1/1 + 2/3) / 2
    scored = [(0.9, True), (0.7, False), (0.5, True)]
    assert average_precision(scored) == pytest.approx(5 / 6)


def test_average_precision_without_positives_is_unknown():
    assert average_precision([(0.9, False)]) is None


def test_week_block_interval_is_seeded_and_brackets_the_mean():
    start = date(2025, 1, 6)  # a Monday
    values = [(start + timedelta(days=i), float(i % 7 == 0)) for i in range(70)]
    first = week_block_interval(values, reps=200, seed=1)
    assert first == week_block_interval(values, reps=200, seed=1)
    # one positive day per week: every week has the same mean, so the interval collapses
    assert first.low == pytest.approx(1 / 7)
    assert first.high == pytest.approx(1 / 7)
