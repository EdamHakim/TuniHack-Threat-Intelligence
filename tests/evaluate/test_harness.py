from dataclasses import replace
from datetime import date

import pytest
from eval_world import FLAWED, PERFECT, WINDOW, Y, Z, build_store, evaluator

from tunihack_ti.evaluate.report import markdown
from tunihack_ti.trends import BacktestResult


def test_metrics_misses_and_false_alarms():
    e = evaluator(build_store(), FLAWED)[0].run(WINDOW)
    proto = next(s for s in e.sources if s.name == "prototype")
    assert (e.days, e.days_with_positive) == (3, 3)
    assert e.oracle_precision == 1.0
    assert proto.precision == pytest.approx(1 / 3)
    assert proto.recall == pytest.approx(1 / 3)
    assert (proto.flagged, proto.positive_cves) == (1, 2)
    assert proto.median_lead_days == 1  # X flagged 1 Mar, KEV 2 Mar
    [miss] = proto.misses
    assert (miss.cve_id, miss.best_rank, miss.days_positive) == (Y, 2, 2)
    [alarm] = proto.false_alarms
    assert (alarm.cve_id, alarm.days_in_top, alarm.kev_added) == (Z, 2, None)
    assert not e.success  # the "cvss" stub is perfect


def test_success_when_prototype_beats_both_baselines():
    ev = evaluator(build_store(), PERFECT, cvss=FLAWED, epss=FLAWED)[0]
    assert ev.run(WINDOW).success


def test_unknown_scores_rank_last_ties_by_id():
    e = evaluator(build_store(), FLAWED)[0].run(WINDOW)
    epss = next(s for s in e.sources if s.name == "epss")
    # all unknown: ties broken by CVE ID, so X (lowest ID) is first on 1 Mar, Y after
    assert epss.precision == 1.0


def test_edited_after_counts_post_d_cna_edits():
    assert evaluator(build_store(y_updated=date(2025, 3, 2)), FLAWED)[0].run(WINDOW).edited_after
    assert not evaluator(build_store(y_updated=None), FLAWED)[0].run(WINDOW).edited_after


def test_markdown_reports_every_source_and_the_success_bar():
    text = markdown(evaluator(build_store(), FLAWED)[0].run(WINDOW))
    assert "| prototype |" in text and "| cvss |" in text and "| oracle ceiling |" in text
    assert "**not met**" in text


def test_markdown_reports_the_burst_backtest():
    e = evaluator(build_store(), FLAWED)[0].run(WINDOW)
    assert "Not run." in markdown(e)
    burst = BacktestResult(
        alarms=4, hits=3, false_alarms=1, median_lead_days=12.0, base_rate=0.25, lift=3.0
    )
    assert "| 4 | 3 | 1 | 12.0 | 0.250 | 3.00 |" in markdown(replace(e, burst_backtest=burst))
