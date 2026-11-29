from datetime import date
from typing import Any

from tunihack_ti.assistant.evidence import evidence_block


def test_metrics_are_display_ready(evidence: dict[str, Any]) -> None:
    text = evidence_block(evidence, date(2026, 6, 30)).text
    assert "prototype.precision = 3.9%" in text
    assert "burst.lift = 2.27" in text
    assert "prototype.median_lead_days = 8" in text
    assert "success = yes" in text
    assert "test (2025-07-01 to 2026-06-30)" in text


def test_misses_after_as_of_are_left_out(evidence: dict[str, Any]) -> None:
    block = evidence_block(evidence, date(2025, 8, 1))
    assert block.miss_ids == {"CVE-2025-1111"}
    assert "CVE-2025-1111 · KEV 2025-07-20" in block.text
    assert "CVE-2026-2222" not in block.text


def test_no_misses_yet_says_none(evidence: dict[str, Any]) -> None:
    block = evidence_block(evidence, date(2025, 7, 1))
    assert block.miss_ids == frozenset()
    assert block.text.rstrip().endswith("none")


def test_no_evidence() -> None:
    block = evidence_block(None, date(2025, 8, 1))
    assert block.text == "No evaluation evidence is available."
    assert block.miss_ids == frozenset()
