"""F4 end to end: pools, model selection, final refit, daily score files (F5 reads them)."""

import json
from collections.abc import Sequence
from datetime import date, timedelta
from itertools import groupby

import joblib
import pandas as pd
import pyarrow as pa

from tunihack_ti.model import train
from tunihack_ti.model.explain import contested, explain
from tunihack_ti.model.features import top_cwes
from tunihack_ti.settings import Settings
from tunihack_ti.store import SCORES_SCHEMA, Store, scored_days, write_scores

_RUN_FIRST = "run `python -m tunihack_ti.model` first"


def _months(days: Sequence[date]) -> list[list[date]]:
    return [list(g) for _, g in groupby(sorted(days), key=lambda d: (d.year, d.month))]


def _span(start: date, end: date) -> list[date]:
    return train.stride_days(start, end, 1) if start <= end else []


def pool_frame(store: Store, days: Sequence[date], s: Settings) -> pd.DataFrame:
    """The pools of `days`, queried one calendar month at a time to bound memory."""
    parts = [
        store.model_pool(m, s.pool_days, s.label_days).to_pandas() for m in _months(days) or [[]]
    ]
    return pd.concat(parts, ignore_index=True)


def _iso(v: object) -> str:
    if isinstance(v, date):
        return v.isoformat()
    raise TypeError(f"not JSON serialisable: {v!r}")


def score_days(
    f: train.Fitted, store: Store, days: Sequence[date], s: Settings, model_tag: str
) -> pa.Table:
    """Likelihood, rank in the day (1 = highest, ties on cve_id), reasons and contested flag."""
    out = []
    for month in _months(days):
        pool = store.model_pool(month, s.pool_days, s.label_days).to_pandas()
        if pool.empty:
            continue
        frame = pd.DataFrame(
            {
                "day": pool["day"],
                "cve_id": pool["cve_id"],
                "likelihood": f.predict(pool),
                "reasons": [
                    json.dumps(r, default=_iso, separators=(",", ":")) for r in explain(f, pool)
                ],
                "model": model_tag,
                "cvss": pool["cvss"],
                "epss": pool["epss"],
            }
        )
        frame["contested"] = contested(frame, s.model.contested_spread)
        frame = frame.sort_values(
            ["day", "likelihood", "cve_id"], ascending=[True, False, True], ignore_index=True
        )
        frame["rank"] = frame.groupby("day").cumcount() + 1
        out.append(pa.Table.from_pandas(frame, schema=SCORES_SCHEMA, preserve_index=False))
    return pa.concat_tables(out) if out else SCORES_SCHEMA.empty_table()


def _rows(frame: pd.DataFrame) -> dict[str, int]:
    return {"rows": len(frame), "positives": int(frame["label"].to_numpy().sum())}


def _round(v):
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    return [_round(x) for x in v] if isinstance(v, list) else round(v, 4)


def run(store: Store, s: Settings) -> train.Selection:
    """Select on validation, refit the winner up to `final_train_end`, write scores and JSON."""
    m, sp = s.model, s.split
    last = store.last_cve_day()
    if last is None:
        raise ValueError("the store has no CVEs")
    if m.final_train_end + timedelta(days=s.label_days) >= sp.test_start:
        raise ValueError("final training labels reach into the test window")
    tr, va, val_days = _comparison_frames(store, s)
    fin = pool_frame(store, train.stride_days(m.train_start, m.final_train_end, m.stride_days), s)
    sel = train.select(tr, va, top_cwes(tr, m.top_cwes), sp, s.k, s.label_days)
    final = train.fit(sel.winner, fin, top_cwes(fin, m.top_cwes))
    rows = {"train": _rows(tr), "val": _rows(va), "final": _rows(fin)}
    del tr, va, fin  # the frames are large on the real snapshot

    m.dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"selection": sel.fitted[sel.winner], "final": final}, m.dir / "model.joblib")
    path = m.dir / "scores.parquet"
    write_scores(score_days(sel.fitted[sel.winner], store, val_days, s, "selection"), path)
    write_scores(score_days(final, store, _span(sp.test_start, last), s, "final"), path)

    _write_report(store, s, sel, final.columns, rows, last)
    return sel


def select_only(store: Store, s: Settings) -> train.Selection:
    """The validation comparison and its JSON only; never touches the model or score files."""
    last = store.last_cve_day()
    if last is None:
        raise ValueError("the store has no CVEs")
    tr, va, _ = _comparison_frames(store, s)
    sel = train.select(tr, va, top_cwes(tr, s.model.top_cwes), s.split, s.k, s.label_days)
    m = s.model  # final rows are only counted (no fit): the kept model.joblib was fitted on them
    fin = pool_frame(store, train.stride_days(m.train_start, m.final_train_end, m.stride_days), s)
    rows = {"train": _rows(tr), "val": _rows(va), "final": _rows(fin)}
    _write_report(store, s, sel, sel.fitted[sel.winner].columns, rows, last)
    return sel


def _comparison_frames(store: Store, s: Settings) -> tuple[pd.DataFrame, pd.DataFrame, list[date]]:
    m, sp = s.model, s.split
    tr = pool_frame(store, train.stride_days(m.train_start, m.select_train_end, m.stride_days), s)
    val_days = _span(sp.validate_start, sp.validate_end)
    return tr, pool_frame(store, val_days, s), val_days


def _write_report(
    store: Store,
    s: Settings,
    sel: train.Selection,
    columns: list[str],
    rows: dict[str, dict[str, int]],
    last: date,
) -> None:
    report = {
        "winner": sel.winner,
        "scores": _round(sel.scores),
        "features": columns,
        "rows": rows,
        "redated_shares": _round(store.redated_shares()),
        "edited_cve_count_30d": store.edited_cve_count(30),
        "vendor_match_rate": round(store.kev_vendor_match_rate(), 4),
        "generated_from": last.isoformat(),
    }
    out = s.model.selection_out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", "utf-8")


def score_new(store: Store, s: Settings) -> int:
    """Score the days after the last scored one with the saved final model; never refits."""
    path, saved = s.model.dir / "scores.parquet", s.model.dir / "model.joblib"
    if not path.exists() or not saved.exists():
        raise FileNotFoundError(_RUN_FIRST)
    last = store.last_cve_day()
    done = scored_days(path)
    start = max(done) + timedelta(days=1) if done else s.split.test_start
    days = _span(max(start, s.split.test_start), last) if last else []  # never a validation day
    if not days:
        return 0
    final: train.Fitted = joblib.load(saved)["final"]
    write_scores(score_days(final, store, days, s, "final"), path)
    return len(days)
