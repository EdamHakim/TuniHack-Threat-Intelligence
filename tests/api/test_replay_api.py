"""GET /replay/events serves the precomputed F8 replay; empty, never synthetic, without it."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tunihack_ti.api.main import app, load_replay
from tunihack_ti.api.schemas import ReplayEvent
from tunihack_ti.evaluate.replay import FILE_NAME, GLOBAL, ReplayFile
from tunihack_ti.settings import get_settings

c = TestClient(app)
JULY = ReplayEvent(
    cve_id="CVE-1", kev_date=date(2025, 7, 5), first_top20=date(2025, 7, 2), lead_days=3
)
AUGUST = ReplayEvent(cve_id="CVE-2", kev_date=date(2025, 8, 5), first_top20=None, lead_days=None)
SME = ReplayEvent(cve_id="CVE-3", kev_date=date(2025, 7, 9), first_top20=None, lead_days=None)


@pytest.fixture
def out_dir(tmp_path: Path) -> Iterator[Path]:
    s = get_settings()
    evaluate = s.evaluate.model_copy(update={"out_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: s.model_copy(update={"evaluate": evaluate})
    load_replay.cache_clear()
    yield tmp_path
    app.dependency_overrides.pop(get_settings)
    load_replay.cache_clear()


def write(out_dir: Path) -> None:
    replay = ReplayFile(
        start=date(2025, 7, 1),
        end=date(2026, 6, 30),
        k=20,
        likelihood="epss",
        events={GLOBAL: [JULY, AUGUST], "ecommerce-sme": [SME]},
    )
    (out_dir / FILE_NAME).write_text(replay.model_dump_json(), "utf-8")


def events(**params: str) -> list[str]:
    r = c.get("/replay/events", params={"from": "2025-07-01", "to": "2025-07-31", **params})
    return [e["cve_id"] for e in r.json()["events"]]


def test_empty_before_the_replay_ran(out_dir):
    assert events() == []


def test_global_events_inside_the_dates(out_dir):
    write(out_dir)
    assert events() == ["CVE-1"]
    assert events(to="2025-08-31") == ["CVE-1", "CVE-2"]


def test_profile_events_and_uncovered_profile(out_dir):
    write(out_dir)
    assert events(profile="ecommerce-sme") == ["CVE-3"]
    assert events(profile="ai-startup") == []  # not in the file: empty, never made up
