from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from tunihack_ti.model.train import MODEL_NAMES, fit, select, stride_days
from tunihack_ti.settings import Split

SPLIT = Split(
    train_end=date(2024, 12, 31),
    validate_start=date(2025, 1, 1),
    validate_end=date(2025, 6, 30),
    test_start=date(2025, 7, 1),
    test_end=date(2026, 6, 30),
)


def _frame(n: int, days: list[date], seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pct = rng.random(n)
    poc = rng.poisson(0.5, n)
    p = 1 / (1 + np.exp(-(6 * pct + 1.5 * poc - 6.5)))
    return pd.DataFrame(
        {
            "day": [days[i % len(days)] for i in range(n)],
            "cve_id": [f"CVE-{seed}-{i}" for i in range(n)],
            "label": (rng.random(n) < p).astype(int),
            "epss": pct,
            "epss_percentile": pct,
            "epss_trend": rng.normal(0, 0.1, n),
            "epss_max": pct,
            "epss_model": 4,
            "cvss": np.where(rng.random(n) < 0.2, np.nan, rng.uniform(1, 10, n)),
            "nvd_cvss": rng.uniform(1, 10, n),
            "poc_count": poc,
            "advisory_count": rng.poisson(0.3, n),
            "vendor_kev_count": rng.poisson(1, n),
            "age_days": rng.integers(0, 30, n),
            "vendors": [["acme"]] * n,
            "products": [["x"]] * n,
            "cwe": rng.choice(np.array(["CWE-79", "CWE-89", None], dtype=object), n),
        }
    )


TRAIN_DAYS = [date(2024, 1, 1) + timedelta(days=i) for i in range(10)]
VAL_DAYS = [date(2025, 1, 1) + timedelta(days=i) for i in range(10)]
TRAIN = _frame(2000, TRAIN_DAYS, 1)
VAL = _frame(2000, VAL_DAYS, 2)


def test_select_refuses_training_labels_that_reach_validation():
    train = TRAIN.assign(day=date(2024, 10, 3))
    with pytest.raises(ValueError):
        select(train, VAL, [], SPLIT, 20, 90)


def test_select_refuses_test_window_days():
    with pytest.raises(ValueError):
        select(TRAIN, VAL.assign(day=date(2025, 7, 1)), [], SPLIT, 20, 90)


def test_select_reports_all_models_and_baselines():
    s = select(TRAIN, VAL, ["CWE-79"], SPLIT, 20, 90)
    assert set(s.scores) == {*MODEL_NAMES, "baseline_cvss", "baseline_cvss_cna", "baseline_epss"}
    assert set(s.scores["logreg"]) == {
        "precision_at_20",
        "precision_at_20_ci",
        "recall_at_20",
        "auc_pr",
    }
    assert s.winner in MODEL_NAMES and set(s.fitted) == set(MODEL_NAMES)
    best = max(MODEL_NAMES, key=lambda m: s.scores[m]["precision_at_20"])
    assert s.scores[s.winner]["precision_at_20"] == s.scores[best]["precision_at_20"]


NEW = ["lightgbm_plain", "xgboost_plain", "lightgbm_rank", "xgboost_rank"]


@pytest.mark.parametrize("name", ["lightgbm", "xgboost", *NEW])
@pytest.mark.parametrize("col", ["epss_percentile", "poc_count"])
def test_more_signal_never_lowers_the_score(name, col):
    f = fit(name, TRAIN, [])
    lo = VAL.iloc[[0]].copy()
    hi = lo.copy()
    hi[col] = lo[col] + (0.5 if col.startswith("epss") else 3)
    assert f.predict(hi)[0] >= f.predict(lo)[0]


def test_stride_days_cycles_weekdays():
    assert len({d.weekday() for d in stride_days(date(2024, 1, 1), date(2024, 3, 1), 5)}) == 7


@pytest.mark.parametrize("name", NEW)
def test_new_candidates_predict_probabilities(name):
    p = fit(name, TRAIN, []).predict(VAL)
    assert p.shape == (len(VAL),) and ((p >= 0) & (p <= 1)).all() and len(np.unique(p)) > 10


@pytest.mark.parametrize("name", ["lightgbm_rank", "xgboost_rank"])
def test_ranker_calibration_keeps_order(name):
    f = fit(name, TRAIN, [])
    raw, p = f.raw(VAL), f.predict(VAL)
    assert (np.argsort(raw, kind="stable") == np.argsort(p, kind="stable")).all()


def test_ranker_groups_do_not_depend_on_row_order():
    a = fit("lightgbm_rank", TRAIN, []).predict(VAL)
    b = fit("lightgbm_rank", TRAIN.sample(frac=1, random_state=3), []).predict(VAL)
    assert np.allclose(a, b, atol=1e-6)


def test_fitted_saved_before_calib_still_predicts():
    f = fit("random_forest", TRAIN, [])
    del f.__dict__["calib"]  # as unpickled from an old model.joblib
    assert f.predict(VAL).shape == (len(VAL),)
