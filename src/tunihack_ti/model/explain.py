"""Top reason codes per CVE from SHAP, and the contested flag (F4)."""

import os

import numpy as np
import pandas as pd
import shap
import xgboost
from joblib import Parallel, delayed

from tunihack_ti.model.features import NUMERIC, build_matrix
from tunihack_ti.model.train import Fitted

_RENAME = {"epss_percentile": "epss", "epss_max": "epss"}


def _code(col: str) -> str | None:
    if col.startswith("cwe="):
        return "cwe"
    col = col.removesuffix("_missing")
    if col == "epss_model":
        return None
    return _RENAME.get(col, col)


CODE_OF: dict[str, str | None] = {
    c: _code(c) for c in [*NUMERIC, *(f"{c}_missing" for c in NUMERIC)]
}
# a count of 0 still names the feeds that were checked (ReasonCode.source is required)
NO_ADVISORY_SOURCE = "ANCS/tunCERT, CERT-FR"
SOURCE_OF: dict[str, tuple[str, str]] = {
    "epss": ("FIRST", "epss_seen"),
    "epss_trend": ("FIRST", "epss_seen"),
    "cvss": ("CVE.org", "published"),
    "cwe": ("CVE.org", "published"),
    "age_days": ("CVE.org", "published"),
    "ai_stack": ("CVE.org", "published"),
    "poc_count": ("PoC-in-GitHub", "poc_seen"),
    "vendor_kev_count": ("CISA KEV", "vendor_kev_seen"),
}


def _shap(f: Fitted, X: pd.DataFrame) -> np.ndarray:
    """SHAP values as (rows, columns) for the positive class."""
    if f.name == "logreg":
        scaler, lr = f.model.steps[0][1], f.model.steps[1][1]  # pyright: ignore[reportAttributeAccessIssue]
        Z = scaler.transform(X)
        return lr.coef_[0] * (Z - Z.mean(axis=0))
    if f.name.startswith("lightgbm"):  # native TreeSHAP: multithreaded, minutes not hours
        return np.asarray(f.model.predict(X, pred_contrib=True))[:, :-1]  # pyright: ignore[reportAttributeAccessIssue]
    if f.name.startswith("xgboost"):
        booster = f.model.get_booster()  # pyright: ignore[reportAttributeAccessIssue]
        return np.asarray(booster.predict(xgboost.DMatrix(X), pred_contribs=True))[:, :-1]
    # tree SHAP is single-threaded: split the rows across all cores
    chunks = np.array_split(np.arange(len(X)), min(_CORES, max(1, len(X) // 2000)))
    parts = Parallel(n_jobs=len(chunks))(delayed(_tree_shap)(f.model, X.iloc[i]) for i in chunks)
    return np.concatenate([np.asarray(p) for p in parts])


_CORES = os.cpu_count() or 1


def _tree_shap(model: object, X: pd.DataFrame) -> np.ndarray:
    # __call__ skips the LightGBM warning; additivity check off: it only re-predicts
    v = np.asarray(shap.TreeExplainer(model)(X, check_additivity=False).values)
    return v[:, :, -1] if v.ndim == 3 else v


def _objs(s: pd.Series | pd.DataFrame, nd: int | None = None) -> list:
    """Column as Python objects with nulls as None."""
    s = s.round(nd) if nd is not None else s
    return s.astype(object).where(s.notna(), None).tolist()


def _dates(s: pd.Series | pd.DataFrame) -> list:
    d = pd.to_datetime(s)
    return d.dt.date.astype(object).where(d.notna(), None).tolist()


def explain(f: Fitted, pool: pd.DataFrame, k: int = 3) -> list[list[dict[str, object]]]:
    """Top k reasons per row: {code, value, source, seen_on}.

    Advisory count 0 has no source or date, so both are None. Null values stay None.
    """
    X = build_matrix(pool, f.cwes, impute=f.impute).reindex(columns=f.columns, fill_value=0.0)
    sv = np.abs(_shap(f, X))
    codes = sorted({c for col in f.columns if (c := _code(col))})
    S = np.stack(
        [
            sv[:, [i for i, col in enumerate(f.columns) if _code(col) == c]].sum(axis=1)
            for c in codes
        ],
        axis=1,
    )
    top = np.argsort(-S, axis=1, kind="stable")[:, :k]
    pool = pool.reset_index(drop=True)
    n = len(pool)
    ai = X["ai_stack"].astype(bool).tolist()
    # per code: value, source and seen_on for every row, built column-wise once
    cols: dict[str, tuple[list, list, list]] = {}
    for c in codes:
        if c == "advisory_count":
            cnt = pool["advisory_count"]
            has = (cnt.fillna(0) > 0) & pool["advisory_sources"].map(
                lambda v: v is not None and len(v) > 0
            )
            src = pool["advisory_sources"].map(
                lambda v: ", ".join(sorted(v)) if v is not None else None
            )
            seen = _dates(pool["advisory_seen"])
            hs = has.tolist()
            cols[c] = (
                _objs(cnt),
                [x if h else NO_ADVISORY_SOURCE for x, h in zip(src.tolist(), hs, strict=True)],
                [x if h else None for x, h in zip(seen, hs, strict=True)],
            )
            continue
        label, seen_col = SOURCE_OF[c]
        match c:
            case "epss":
                val = _objs(pool["epss"], 3)
            case "epss_trend":
                val = _objs(pool["epss_raw_trend"], 3)
            case "cwe":
                val = [v if isinstance(v, str) else None for v in pool["cwe"]]
            case "ai_stack":
                val = ["yes" if a else "no" for a in ai]
            case _:
                val = _objs(pool[c])
        cols[c] = (val, [label] * n, _dates(pool[seen_col]))
    names = [codes[i] for i in range(len(codes))]
    return [
        [
            {
                "code": names[i],
                "value": cols[names[i]][0][r],
                "source": cols[names[i]][1][r],
                "seen_on": cols[names[i]][2][r],
            }  # fmt: skip
            for i in idx
        ]
        for r, idx in enumerate(top.tolist())
    ]


def contested(frame: pd.DataFrame, spread: float) -> pd.Series:
    """Per day, CVSS, EPSS and likelihood percentile ranks disagree by at least spread."""
    ranks = pd.concat(
        [frame.groupby("day")[c].rank(pct=True) for c in ("cvss", "epss", "likelihood")], axis=1
    )
    diff = ranks.max(axis=1) - ranks.min(axis=1)
    return (diff >= spread) & frame["cvss"].notna() & frame["epss"].notna()
