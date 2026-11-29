"""The test window is scored once, by the F4 model, with every day scored (AGENTS.md)."""

from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pytest

import tunihack_ti.evaluate.__main__ as evaluate_main
import tunihack_ti.evaluate.guard as guard
from tunihack_ti.evaluate.guard import EVIDENCE_FILE, refusals
from tunihack_ti.evaluate.schema import Window
from tunihack_ti.store import SCORES_SCHEMA, write_scores

WINDOW = Window("test", date(2025, 7, 1), date(2025, 7, 3))


def scores(tmp_path: Path, days: int) -> Path:
    """A scores file with one row on each of the window's first `days` days."""
    n = days
    table = pa.table(
        {
            "day": [WINDOW.start + timedelta(days=i) for i in range(n)],
            "cve_id": ["CVE-2025-0001"] * n,
            "likelihood": [0.5] * n,
            "rank": [1] * n,
            "reasons": ["[]"] * n,
            "contested": [False] * n,
            "model": ["final"] * n,
            "cvss": [5.0] * n,
            "epss": [0.1] * n,
        },
        schema=SCORES_SCHEMA,
    )
    path = tmp_path / "scores.parquet"
    write_scores(table, path)
    return path


def check(tmp_path: Path, likelihood: str = "model", days: int = 3) -> list[str]:
    path = scores(tmp_path, days) if days else tmp_path / "missing.parquet"
    return refusals(likelihood, path, WINDOW, tmp_path / EVIDENCE_FILE)


def test_complete_model_run_is_allowed(tmp_path):
    assert check(tmp_path) == []


def test_epss_likelihood_is_refused(tmp_path):
    (msg,) = check(tmp_path, likelihood="epss")
    assert "rank.likelihood" in msg


def test_missing_last_day_is_refused(tmp_path):
    (msg,) = check(tmp_path, days=2)
    assert "2025-07-03" in msg


def test_missing_scores_file_is_refused(tmp_path):
    (msg,) = check(tmp_path, days=0)
    assert "3" in msg


def test_existing_evidence_is_refused(tmp_path):
    (tmp_path / EVIDENCE_FILE).write_text("{}")
    (msg,) = check(tmp_path)
    assert EVIDENCE_FILE in msg


def test_replay_file_does_not_block(tmp_path):
    (tmp_path / "replay-test.json").write_text("{}")
    assert check(tmp_path) == []


def test_problems_add_up(tmp_path):
    (tmp_path / EVIDENCE_FILE).write_text("{}")
    assert len(check(tmp_path, likelihood="epss", days=0)) == 3


def test_validate_only_skips_the_check(monkeypatch):
    def boom(*_: object) -> None:
        raise AssertionError("the check ran on a validation-only run")

    monkeypatch.setattr(evaluate_main, "refuse_test_run", boom)
    monkeypatch.setattr(evaluate_main, "Store", None)  # stop before any real work
    with pytest.raises(AttributeError):  # reached the store: the check was skipped
        evaluate_main.main(["--window", "validate"])


def test_test_window_refusal_exits_before_the_store(monkeypatch):
    monkeypatch.setattr(guard, "refusals", lambda *_: ["no"])  # pyright: ignore[reportUnknownLambdaType]
    monkeypatch.setattr(evaluate_main, "Store", None)
    with pytest.raises(SystemExit) as e:
        evaluate_main.main(["--window", "test"])
    assert e.value.code == 1


def test_replay_refuses_too(monkeypatch):
    import tunihack_ti.evaluate.replay as replay

    monkeypatch.setattr(guard, "refusals", lambda *_: ["no"])  # pyright: ignore[reportUnknownLambdaType]
    monkeypatch.setattr(replay, "Store", None)
    with pytest.raises(SystemExit):
        replay.main()
