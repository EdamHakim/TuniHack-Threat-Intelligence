"""Fit the four candidate models and choose one on the validation window (F4)."""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from tunihack_ti.model.features import MONOTONE, build_matrix
from tunihack_ti.model.metrics import auc_pr, precision_at_k, recall_at_k
from tunihack_ti.settings import Split

MODEL_NAMES = ("logreg", "random_forest", "lightgbm", "xgboost")
NAN_NATIVE = {"lightgbm", "xgboost"}
_SEED = 0


def make_model(name: str, columns: list[str], pos_weight: float):
    mono = [1 if c in MONOTONE else 0 for c in columns]
    match name:
        case "logreg":
            return make_pipeline(
                StandardScaler(),
                LogisticRegression(class_weight="balanced", max_iter=2000, random_state=_SEED),
            )
        case "random_forest":
            return RandomForestClassifier(
                n_estimators=300, max_depth=12, min_samples_leaf=20,
                class_weight="balanced_subsample", n_jobs=-1, random_state=_SEED,
            )  # fmt: skip
        case "lightgbm":
            return LGBMClassifier(
                n_estimators=400, learning_rate=0.05, num_leaves=31, min_child_samples=50,
                is_unbalance=True, monotone_constraints=mono, verbose=-1,
                n_jobs=-1, random_state=_SEED,
            )  # fmt: skip
        case "xgboost":
            return XGBClassifier(
                n_estimators=400, learning_rate=0.05, max_depth=5, tree_method="hist",
                scale_pos_weight=pos_weight, monotone_constraints=tuple(mono),
                verbosity=0, n_jobs=-1, random_state=_SEED,
            )  # fmt: skip
    raise ValueError(f"unknown model {name!r}")


@dataclass
class Fitted:
    name: str
    model: object
    columns: list[str]
    cwes: list[str]
    impute: bool

    def predict(self, pool: pd.DataFrame) -> np.ndarray:
        X = build_matrix(pool, self.cwes, impute=self.impute)
        X = X.reindex(columns=self.columns, fill_value=0.0)
        return self.model.predict_proba(X)[:, 1]  # pyright: ignore[reportAttributeAccessIssue]


def fit(name: str, train: pd.DataFrame, cwes: list[str]) -> Fitted:
    impute = name not in NAN_NATIVE
    X = build_matrix(train, cwes, impute=impute)
    y = train["label"].astype(int)
    pos = int(y.to_numpy().sum())
    model = make_model(name, list(X.columns), (len(y) - pos) / max(pos, 1))
    model.fit(X, y)
    return Fitted(name, model, list(X.columns), list(cwes), impute)


def stride_days(start: date, end: date, stride: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(0, (end - start).days + 1, stride)]


@dataclass
class Selection:
    winner: str
    scores: dict[str, dict[str, float]]
    fitted: dict[str, Fitted]


def select(
    train: pd.DataFrame,
    val: pd.DataFrame,
    cwes: list[str],
    split: Split,
    k: int,
    label_days: int,
) -> Selection:
    last_label = pd.to_datetime(train["day"]).max() + pd.Timedelta(days=label_days)
    if last_label.date() >= split.validate_start:
        raise ValueError("training labels reach into the validation window")
    vdays = pd.to_datetime(val["day"])
    if (vdays.dt.date < split.validate_start).any() or (vdays.dt.date > split.validate_end).any():
        raise ValueError("validation days outside the validation window")

    def report(frame: pd.DataFrame) -> dict[str, float]:
        return {
            f"precision_at_{k}": precision_at_k(frame, "score", k),
            f"recall_at_{k}": recall_at_k(frame, "score", k),
            "auc_pr": auc_pr(frame, "score"),
        }

    base = val[["day", "cve_id", "label"]]
    scores = {
        "baseline_cvss": report(base.assign(score=val["nvd_cvss"].fillna(val["cvss"]))),
        "baseline_cvss_cna": report(base.assign(score=val["cvss"])),
        "baseline_epss": report(base.assign(score=val["epss"])),
    }
    fitted = {n: fit(n, train, cwes) for n in MODEL_NAMES}
    for n, f in fitted.items():
        scores[n] = report(base.assign(score=f.predict(val)))
    winner = max(MODEL_NAMES, key=lambda n: scores[n][f"precision_at_{k}"])  # first wins ties
    return Selection(winner, scores, fitted)
