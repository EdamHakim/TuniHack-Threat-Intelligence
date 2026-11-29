import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import shap

from tunihack_ti.model.explain import NO_ADVISORY_SOURCE, _shap, contested, explain
from tunihack_ti.model.features import build_matrix
from tunihack_ti.model.train import fit

_EN = json.loads((Path(__file__).parents[2] / "web/src/i18n/en.json").read_text("utf-8"))
FRONTEND_CODES = {k[7:] for k in _EN if k.startswith("reason.") and not k[7:].startswith("_")}


def _pool(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pct = rng.random(n)
    poc = rng.poisson(0.5, n)
    p = 1 / (1 + np.exp(-(6 * pct + 1.5 * poc - 6.5)))
    adv = rng.poisson(0.3, n)
    day = date(2024, 5, 1)
    return pd.DataFrame(
        {
            "label": (rng.random(n) < p).astype(int),
            "epss": pct,
            "epss_percentile": pct,
            "epss_trend": rng.normal(0, 0.1, n),
            "epss_raw_trend": rng.normal(0, 0.1, n),
            "epss_max": pct,
            "epss_model": 4,
            "epss_seen": [day] * n,
            "cvss": np.where(rng.random(n) < 0.2, np.nan, rng.uniform(1, 10, n)),
            "poc_count": poc,
            "poc_seen": [day if c else None for c in poc],
            "advisory_count": adv,
            "advisory_seen": [day if c else None for c in adv],
            "advisory_sources": [["CERT-FR", "ANCS"] if c else [] for c in adv],
            "vendor_kev_count": rng.poisson(1, n),
            "vendor_kev_seen": [day] * n,
            "age_days": rng.integers(0, 30, n),
            "published": [pd.Timestamp(day - timedelta(days=int(i % 30))) for i in range(n)],
            "vendors": [["ollama"] if i % 7 == 0 else ["acme"] for i in range(n)],
            "products": [["x"]] * n,
            "cwe": rng.choice(np.array(["CWE-79", "CWE-89", None], dtype=object), n),
        }
    )


POOL = _pool(400, 1)
# pool rows always carry day and cve_id; the rankers group on them
POOL = POOL.assign(
    day=[date(2024, 5, 1) - timedelta(days=i % 4) for i in range(len(POOL))],
    cve_id=[f"CVE-1-{i}" for i in range(len(POOL))],
)


@pytest.fixture(
    scope="module",
    params=["lightgbm", "random_forest", "xgboost", "logreg", "lightgbm_rank", "xgboost_plain"],
)
def fitted(request):
    return fit(request.param, POOL, ["CWE-79", "CWE-89"])


def test_three_reasons_from_the_frontend_codes(fitted):
    reasons = explain(fitted, POOL)
    assert len(reasons) == len(POOL)
    assert all(len(r) == 3 for r in reasons)
    assert {x["code"] for r in reasons for x in r} <= FRONTEND_CODES
    assert all(len({x["code"] for x in r}) == 3 for r in reasons)


def test_one_hot_cwe_folds_into_one_code(fitted):
    assert all(sum(x["code"] == "cwe" for x in r) <= 1 for r in explain(fitted, POOL))


def test_reason_carries_source_and_date(fitted):
    reasons = explain(fitted, POOL, k=8)
    x = next(x for r in reasons for x in r if x["code"] == "epss")
    assert x["source"] == "FIRST" and x["seen_on"] == date(2024, 5, 1)
    assert isinstance(x["value"], float)
    assert all(x["code"] != "epss_model" for r in reasons for x in r)
    adv = [x for r in reasons for x in r if x["code"] == "advisory_count"]
    assert any(x["source"] == "ANCS, CERT-FR" for x in adv)
    zero = [x for x in adv if x["value"] == 0]
    assert all(x["source"] == NO_ADVISORY_SOURCE and x["seen_on"] is None for x in zero)


def test_null_value_stays_none(fitted):
    reasons = explain(fitted, POOL, k=8)
    cvss = [x for r in reasons for x in r if x["code"] == "cvss"]
    assert any(x["value"] is None for x in cvss)


def test_ai_stack_values(fitted):
    vals = {x["value"] for r in explain(fitted, POOL, k=8) for x in r if x["code"] == "ai_stack"}
    assert vals <= {"yes", "no"} and "yes" in vals


def _f(**cols):
    return pd.DataFrame({"day": [date(2025, 1, 1)] * len(cols["cvss"]), **cols})


def test_contested_needs_cvss_and_epss():
    f = _f(cvss=[10, None, 1], epss=[0.01, 0.9, 0.5], likelihood=[0.0, 0.9, 0.5])
    assert contested(f, 0.6).tolist() == [True, False, False]


def test_contested_is_per_day():
    f = pd.DataFrame(
        {
            "day": [date(2025, 1, 1)] * 3 + [date(2025, 1, 2)] * 2,
            "cvss": [10, 5, 1, 5, 5],
            "epss": [0.0, 0.5, 1.0, 0.5, 0.5],
            "likelihood": [0.0, 0.5, 1.0, 0.5, 0.5],
        }
    )
    assert contested(f, 0.6).tolist() == [True, False, True, False, False]


@pytest.mark.parametrize("name", ["lightgbm", "xgboost"])
def test_native_contributions_match_shap(name):
    f = fit(name, POOL, [])
    X = build_matrix(POOL.head(50), f.cwes, impute=f.impute)
    X = X.reindex(columns=f.columns, fill_value=0.0)
    ref = np.asarray(shap.TreeExplainer(f.model)(X).values)
    ref = ref[:, :, -1] if ref.ndim == 3 else ref
    assert np.allclose(_shap(f, X), ref, atol=1e-4)
