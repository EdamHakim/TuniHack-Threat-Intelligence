import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tunihack_ti.api.main import app
from tunihack_ti.settings import get_settings

c = TestClient(app)


def source(name: str, precision: float, misses: list[dict[str, str]]) -> dict[str, object]:
    return {
        "name": name,
        "precision": precision,
        "recall": 0.5,
        "auc_pr": None,  # unknown: must be left out, never filled in
        "median_lead_days": 3.0,
        "flagged": 1,
        "positive_cves": 2,
        "misses": misses,
    }


EVIDENCE = {
    "k": 20,
    "days": 181,
    "success": True,
    "oracle_precision": 0.25,
    "oracle_recall": 1.0,
    "burst_backtest": {"alarms": 4, "hits": 3, "false_alarms": 1, "median_lead_days": None},
    "sources": [
        source("prototype", 0.05, [{"cve_id": "CVE-2025-0001", "kev_added": "2025-04-01"}]),
        source("cvss", 0.01, [{"cve_id": "CVE-2025-0002", "kev_added": "2025-04-02"}]),
    ],
}


@pytest.fixture
def out_dir(tmp_path: Path) -> Iterator[Path]:
    s = get_settings()
    evaluate = s.evaluate.model_copy(update={"out_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: s.model_copy(update={"evaluate": evaluate})
    yield tmp_path
    app.dependency_overrides.pop(get_settings)


def write(out_dir: Path, window: str, evidence: dict[str, object]) -> None:
    (out_dir / f"evidence-{window}.json").write_text(json.dumps(evidence), "utf-8")


def test_empty_until_make_evidence_ran(out_dir):
    assert c.get("/evaluation").json() == {"metrics": {}, "misses": []}


def test_serves_validation_metrics_and_prototype_misses(out_dir):
    write(out_dir, "validate", EVIDENCE)
    body = c.get("/evaluation").json()
    assert body["metrics"]["prototype.precision"] == 0.05
    assert body["metrics"]["cvss.precision"] == 0.01
    assert body["metrics"]["success"] == 1.0
    assert "prototype.auc_pr" not in body["metrics"]
    assert body["metrics"]["burst.hits"] == 3
    assert "burst.median_lead_days" not in body["metrics"]
    assert body["misses"] == [
        {
            "cve_id": "CVE-2025-0001",
            "kev_date": "2025-04-01",
            "first_top20": None,
            "lead_days": None,
        }
    ]


def test_test_window_wins_once_scored(out_dir):
    write(out_dir, "validate", EVIDENCE)
    write(out_dir, "test", {**EVIDENCE, "days": 365})
    assert c.get("/evaluation").json()["metrics"]["days"] == 365
