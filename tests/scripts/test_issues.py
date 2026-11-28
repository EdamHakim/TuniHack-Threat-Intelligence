import re

from issues import FOLLOW_UPS, LABELS, Ticket, create_issue, parse_features, plan_issues

from tunihack_ti.settings import REPO_ROOT

MD = (REPO_ROOT / "docs" / "FEATURES.md").read_text(encoding="utf-8")
# open IDs read straight from the Overview table, so adding a feature needs no test edit
ROWS = [[c.strip() for c in line.strip().strip("|").split("|")] for line in MD.splitlines()]
IDS = [r[0] for r in ROWS if re.fullmatch(r"[A-Z]\d+b?", r[0]) and r[-1] not in ("✅", "❌")]


def by_id(tickets):
    return {t.title.split(":")[0]: t for t in tickets}


def test_parses_every_open_feature():
    assert {"F1", "F4", "F8", "E1", "E2"} <= set(IDS)  # guards against an empty or broken table
    assert [t.title.split(":")[0] for t in parse_features(MD)] == IDS
    assert (
        by_id(parse_features(MD))["F1"].title == "F1: Company profile (product families + presets)"
    )


def test_priority_labels():
    t = by_id(parse_features(MD))
    assert t["F5"].labels == (
        "priority: must",
        "enhancement",
    )  # no owner labels: people self-assign
    assert t["R1"].labels == ("priority: must", "enhancement")
    assert t["F9"].labels[0] == "priority: should"
    assert t["S1"].labels[0] == "priority: stretch"


def test_body_carries_section_and_source():
    body = by_id(parse_features(MD))["F8"].body
    assert "CVSS side-by-side toggle" in body
    assert "Suggested owner: Frontend + Backend" in body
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


KNOWN = set(LABELS) | {"enhancement", "bug", "documentation", "accessibility"}


def test_every_label_is_known():
    for t in parse_features(MD) + FOLLOW_UPS:
        assert set(t.labels) <= KNOWN, t.title


def test_follow_ups_have_one_priority_each():
    assert len(FOLLOW_UPS) == 8
    for t in FOLLOW_UPS:
        assert sum(label.startswith("priority: ") for label in t.labels) == 1, t.title
        assert not any(label.startswith("owner: ") for label in t.labels), t.title


def test_plan_skips_existing_titles():
    a, b = Ticket("A", "x", ()), Ticket("B", "y", ())
    assert plan_issues([a, b], {"A"}) == [b]
    assert plan_issues([a, b], {"A", "B"}) == []


def test_create_passes_body_on_stdin_utf8():
    calls = []
    create_issue(
        Ticket("T", "« vôtres » →", ("bug", "priority: must")),
        run=lambda *a, **kw: calls.append((a, kw)),
    )
    (args,), kw = calls[0]
    assert args[:3] == ["gh", "issue", "create"] and "--body-file" in args
    assert args.count("--label") == 2
    assert kw["input"] == "« vôtres » →".encode() and kw["check"] is True
