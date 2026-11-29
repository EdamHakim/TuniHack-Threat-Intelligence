from typing import Any

import pytest


@pytest.fixture
def evidence() -> dict[str, Any]:
    """A minimal E1 evidence file: one window, the prototype source and two misses."""
    return {
        "window": {"name": "test", "start": "2025-07-01", "end": "2026-06-30"},
        "k": 20,
        "days": 365,
        "success": True,
        "oracle_precision": 0.245,
        "oracle_recall": 1.0,
        "burst_backtest": {"lift": 2.2659, "base_rate": 0.0156},
        "sources": [
            {
                "name": "prototype",
                "precision": 0.03931506849315068,
                "recall": 0.18,
                "auc_pr": 0.0145,
                "median_lead_days": 8,
                "flagged": 60,
                "positive_cves": 134,
                "misses": [
                    {"cve_id": "CVE-2025-1111", "kev_added": "2025-07-20"},
                    {"cve_id": "CVE-2026-2222", "kev_added": "2026-02-01"},
                ],
            }
        ],
    }
