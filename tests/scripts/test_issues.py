import pytest
from issues import parse_features

from tunihack_ti.settings import REPO_ROOT

MD = (REPO_ROOT / "docs" / "FEATURES.md").read_text(encoding="utf-8")
IDS = [
    "F1",
    "F2",
    "F3",
    "F4",
    "F5",
    "F6",
    "F7",
    "F8",
    "E1",
    "E2",
    "R1",
    "F9",
    "F10",
    "F10b",
    "F11",
    "F12",
    "F13",
    "S1",
    "S2",
]


def by_id(tickets):
    return {t.title.split(":")[0]: t for t in tickets}


def test_parses_every_open_feature():
    assert [t.title.split(":")[0] for t in parse_features(MD)] == IDS
    assert (
        by_id(parse_features(MD))["F1"].title == "F1: Company profile (product families + presets)"
    )


def test_priority_and_owner_labels():
    t = by_id(parse_features(MD))
    assert t["F5"].labels == ("priority: must", "owner: backend", "owner: ml-1", "enhancement")
    assert t["R1"].labels == ("priority: must", "enhancement")
    assert t["F9"].labels[0] == "priority: should"
    assert t["S1"].labels[0] == "priority: stretch"


def test_body_carries_section_and_source():
    body = by_id(parse_features(MD))["F8"].body
    assert "CVSS side-by-side toggle" in body
    assert body.endswith("Source: docs/FEATURES.md")
    assert "\n#" not in body  # stops at the next heading of any level


TABLE = "| ID | Feature | Priority | Owner | Track verb | Status |\n|---|---|---|---|---|---|\n"


def test_done_and_dropped_skipped():
    md = (
        TABLE
        + "| X1 | Done | Must | Backend | — | ✅ |\n| X2 | Dropped | Must | Backend | — | ❌ |\n"
    )
    assert parse_features(md) == []


def test_row_without_section():
    md = TABLE + "| X3 | New | Should | Frontend | — | ⬜ |\n"
    assert parse_features(md)[0].body.startswith("No details in FEATURES.md yet.")


def test_unknown_owner_raises():
    with pytest.raises(ValueError, match="X4"):
        parse_features(TABLE + "| X4 | Typo | Must | Backed | — | ⬜ |\n")
