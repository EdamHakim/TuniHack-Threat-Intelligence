"""Top reason codes per CVE from SHAP, and the contested flag (F4)."""

import datetime as dt

import numpy as np
import pandas as pd
import shap

from tunihack_ti.model.features import NUMERIC, build_matrix, is_ai_stack
from tunihack_ti.model.train import Fitted

_RENAME = {"epss_percentile": "epss", "epss_max": "epss"}


def _code(col: str) -> str | None:
    if col == "epss_model":
        return None
    if col.startswith("cwe="):
        return "cwe"
    col = col.removesuffix("_missing")
    return _RENAME.get(col, col)


CODE_OF: dict[str, str | None] = {
    c: _code(c) for c in [*NUMERIC, *(f"{c}_missing" for c in NUMERIC)]
}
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
    v = shap.TreeExplainer(f.model).shap_values(X)
    if isinstance(v, list):
        v = v[-1]
    v = np.asarray(v)
    return v[:, :, -1] if v.ndim == 3 else v


def _date(v) -> dt.date | None:
    return None if v is None or pd.isna(v) else pd.Timestamp(v).date()  # pyright: ignore[reportReturnType]


def _num(v, nd: int | None = None):
    if v is None or pd.isna(v):
        return None
    return round(float(v), nd) if nd is not None else v.item() if hasattr(v, "item") else v


def _value(c: str, row: pd.Series, ai: bool):
    match c:
        case "epss":
            return _num(row["epss"], 3)
        case "epss_trend":
            return _num(row["epss_raw_trend"], 3)
        case "cwe":
            return row["cwe"] if isinstance(row["cwe"], str) else None
        case "ai_stack":
            return "yes" if ai else "no"
    return _num(row[c])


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
    ai = [
        is_ai_stack(list(v) if v is not None else [], list(p) if p is not None else [])
        for v, p in zip(pool["vendors"], pool["products"], strict=True)
    ]
    rows = pool.reset_index(drop=True)
    out: list[list[dict[str, object]]] = []
    for r, idx in enumerate(top):
        row, reasons = rows.iloc[r], []
        for c in (codes[i] for i in idx):
            if c == "advisory_count":
                n = _num(row["advisory_count"])
                srcs = row["advisory_sources"]
                has = bool(n) and srcs is not None and len(srcs) > 0
                value, source = n, ", ".join(sorted(srcs or [])) if has else None
                seen = _date(row["advisory_seen"]) if has else None
            else:
                source, seen_col = SOURCE_OF[c]
                seen = _date(row[seen_col])
                value = _value(c, row, ai[r])
            reasons.append({"code": c, "value": value, "source": source, "seen_on": seen})
        out.append(reasons)
    return out


def contested(frame: pd.DataFrame, spread: float) -> pd.Series:
    """Per day, CVSS, EPSS and likelihood percentile ranks disagree by at least spread."""
    ranks = pd.concat(
        [frame.groupby("day")[c].rank(pct=True) for c in ("cvss", "epss", "likelihood")], axis=1
    )
    diff = ranks.max(axis=1) - ranks.min(axis=1)
    return (diff >= spread) & frame["cvss"].notna() & frame["epss"].notna()
