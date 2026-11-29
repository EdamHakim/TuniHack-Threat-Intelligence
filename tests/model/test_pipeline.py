"""F4 pipeline on a small synthetic store: run, score files, score_new (synthetic data)."""

import json
import shutil
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from tunihack_ti.model import train
from tunihack_ti.model.pipeline import run, score_new, select_only
from tunihack_ti.settings import Settings, get_settings
from tunihack_ti.store import Store, read_scores
from tunihack_ti.store.schema import CveRecord, KevRecord

FIRST, LAST = date(2023, 3, 1), date(2025, 8, 10)
TEST_START = date(2025, 7, 1)


@dataclass
class TinyRun:
    store: Store
    settings: Settings
    winner: str


def _settings(model_dir: Path) -> Settings:
    s = get_settings()
    m = s.model.model_copy(
        update={"dir": model_dir, "selection_out": model_dir / "selection.json", "stride_days": 30}
    )
    return s.model_copy(update={"model": m})


def _store() -> Store:
    """Two CVEs a day; about one in six joins KEV 5–60 days later, with a higher EPSS."""
    rng = np.random.default_rng(0)
    cves, kev, epss = [], [], []
    for i in range((LAST - FIRST).days + 1):
        day = FIRST + timedelta(days=i)
        for j in range(2):
            cve_id = f"CVE-{day:%Y%m%d}-{j}"
            hot = rng.random() < 0.17
            cves.append(
                CveRecord(
                    cve_id=cve_id,
                    first_seen=day,
                    date_updated=None,
                    assigner="x",
                    vendors=[str(rng.choice(["Acme", "Globex", "Initech"]))],
                    products=["widget"],
                    cwes=[str(rng.choice(["CWE-79", "CWE-89", "CWE-787"]))],
                    cvss_score=float(rng.uniform(3, 10)),
                    cvss_version="3.1",
                    description=None,
                )
            )
            score = float(rng.uniform(0.3, 0.9) if hot else rng.uniform(0, 0.4))
            epss.append((cve_id, day + timedelta(days=1), score, score, "v2025.03.14"))
            if hot:
                added = day + timedelta(days=int(rng.integers(5, 60)))
                kev.append(
                    KevRecord(
                        cve_id=cve_id,
                        first_seen=added,
                        vendor="Acme",
                        product="w",
                        ransomware="Unknown",
                    )  # fmt: skip
                )
    s = Store.open()
    s.replace_cves(cves)
    s.replace_kev(kev)
    cols = ["cve_id", "first_seen", "epss", "percentile", "model_version"]
    s._con.register("ep", pa.Table.from_pylist([dict(zip(cols, r, strict=True)) for r in epss]))
    s._run("INSERT INTO epss SELECT * FROM ep")
    return s


@pytest.fixture(scope="module")
def tiny_run(tmp_path_factory):
    orig = train.make_model

    def small(name, columns, pos_weight):  # same models, fewer trees: keeps the test fast
        m = orig(name, columns, pos_weight)
        return m if name == "logreg" else m.set_params(n_estimators=20)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(train, "make_model", small)
        store = _store()
        settings = _settings(tmp_path_factory.mktemp("model"))
        sel = run(store, settings)
    yield TinyRun(store, settings, sel.winner)
    store.close()


@pytest.fixture
def tmp_settings(tmp_path):
    return _settings(tmp_path)


@pytest.fixture
def store():
    with Store.open() as s:
        yield s


def _copy(r: TinyRun, tmp_path: Path) -> Settings:
    shutil.copytree(r.settings.model.dir, tmp_path / "m")
    return _settings(tmp_path / "m")


def _scores(s: Settings):
    return read_scores(s.model.dir / "scores.parquet").to_pandas()


def test_score_new_without_new_days_returns_zero(tiny_run):
    assert score_new(tiny_run.store, tiny_run.settings) == 0


def test_score_new_before_any_run_asks_for_run(tmp_settings, store):
    with pytest.raises(FileNotFoundError, match="run"):
        score_new(store, tmp_settings)


def boom(*_a, **_k):
    raise AssertionError("score_new must not refit")


def test_score_new_scores_a_new_day_without_refitting(tiny_run, monkeypatch, tmp_path):
    monkeypatch.setattr(train, "fit", boom)
    s = _copy(tiny_run, tmp_path)
    new = LAST + timedelta(days=1)
    store = tiny_run.store.truncated(LAST)
    store.add_cves(
        [
            CveRecord(
                cve_id="CVE-NEW-1",
                first_seen=new,
                date_updated=None,
                assigner="x",
                vendors=["Acme"],
                products=["widget"],
                cwes=["CWE-79"],
                cvss_score=9.8,
                cvss_version="3.1",
                description=None,
            )  # fmt: skip
        ]
    )
    assert score_new(store, s) == 1
    t = _scores(s)
    assert set(t.loc[t.day == new, "model"]) == {"final"} and "CVE-NEW-1" in set(t.cve_id)


def test_score_new_never_scores_validation_days(tiny_run, tmp_path):
    s = _copy(tiny_run, tmp_path)
    p = s.model.dir / "scores.parquet"
    sp = s.split
    val = [
        sp.validate_start + timedelta(days=i) for i in range((TEST_START - sp.validate_start).days)
    ]
    pq.write_table(read_scores(p, val), p)
    assert score_new(tiny_run.store, s) == (LAST - TEST_START).days + 1
    t = _scores(s)
    assert set(t.loc[t.day < TEST_START, "model"]) == {"selection"}


def test_validation_days_come_from_the_selection_model(tiny_run):
    t = _scores(tiny_run.settings)
    assert set(t.loc[t.day < TEST_START, "model"]) == {"selection"}
    assert set(t.loc[t.day >= TEST_START, "model"]) == {"final"}
    sp = tiny_run.settings.split
    assert t.day.min() == sp.validate_start and t.day.max() == LAST
    assert sp.validate_end + timedelta(days=1) == TEST_START


def test_rank_one_is_the_highest_likelihood_and_reasons_are_dated(tiny_run):
    t = _scores(tiny_run.settings)
    g = t[t.day == TEST_START].sort_values("rank")
    assert list(g["rank"]) == list(range(1, len(g) + 1))
    assert g["likelihood"].is_monotonic_decreasing
    reasons = json.loads(g["reasons"].iloc[0])
    assert len(reasons) == 3 and set(reasons[0]) == {"code", "value", "source", "seen_on"}
    dated = [r["seen_on"] for r in reasons if r["seen_on"] is not None]
    assert all(date.fromisoformat(d) <= TEST_START for d in dated)


def test_selection_json(tiny_run):
    out = json.loads(tiny_run.settings.model.selection_out.read_text("utf-8"))
    assert out["winner"] == tiny_run.winner in train.MODEL_NAMES
    assert set(out) == {
        "winner", "scores", "features", "rows", "redated_shares", "edited_cve_count_30d",
        "vendor_match_rate", "generated_from",
    }  # fmt: skip
    assert out["generated_from"] == LAST.isoformat()
    assert set(out["rows"]) == {"train", "val", "final"}
    assert out["rows"]["val"]["positives"] > 0
    assert all("precision_at_20_ci" in v for v in out["scores"].values())


def test_select_only_writes_json_and_leaves_scores(tiny_run, tmp_path):
    s = _copy(tiny_run, tmp_path)
    kept = ("scores.parquet", "model.joblib")
    before = {n: (s.model.dir / n).stat().st_mtime_ns for n in kept}
    sel = select_only(tiny_run.store, s)
    assert {n: (s.model.dir / n).stat().st_mtime_ns for n in kept} == before
    out = json.loads(s.model.selection_out.read_text("utf-8"))
    assert out["winner"] == sel.winner
    assert set(out["rows"]) == {"train", "val", "final"}  # final: rows the kept model saw
    lo, hi = out["scores"][sel.winner]["precision_at_20_ci"]
    assert lo <= out["scores"][sel.winner]["precision_at_20"] <= hi
