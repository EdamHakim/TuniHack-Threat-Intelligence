import re

import pytest
from issues import (
    AREAS,
    FOLLOW_UPS,
    LABELS,
    Ticket,
    all_tickets,
    create_issue,
    edit_issue,
    issue_key,
    parse_features,
    sync_plan,
)

from tunihack_ti.settings import REPO_ROOT

MD = (REPO_ROOT / "docs" / "FEATURES.md").read_text(encoding="utf-8")
# open IDs read straight from the Overview table, so adding a feature needs no test edit
ROWS = [[c.strip() for c in line.strip().strip("|").split("|")] for line in MD.splitlines()]
IDS = [r[0] for r in ROWS if re.fullmatch(r"[A-Z]\d+b?", r[0]) and r[-1] not in ("✅", "❌")]


def by_id(tickets):
    return {issue_key(t.title): t for t in tickets}


def test_parses_every_open_feature():
    assert {"F4", "F8", "F10", "E1"} <= set(IDS)  # guards against an empty or broken table
    assert [issue_key(t.title) for t in parse_features(MD)] == IDS
    assert by_id(parse_features(MD))["F4"].title == (
        "[AI] F4: Exploitation-likelihood model with reason codes"
    )


def test_priority_and_area_labels():
    # inline rows, so the test survives features landing in FEATURES.md
    md = TABLE + "| X1 | A | BACKEND | Must | — | ⬜ |\n"
    md += "| X2 | B | AI | Should | — | 🟨 |\n"
    md += "| X3 | C | DATA | Stretch | — | ⬜ |\n"
    t = by_id(parse_features(md))
    # no owner labels: people self-assign
    assert t["X1"].labels == ("priority: must", "area: backend", "enhancement")
    assert t["X2"].labels == ("priority: should", "area: ai", "enhancement")
    assert t["X3"].labels[0] == "priority: stretch"


def test_body_carries_section_and_source():
    body = by_id(parse_features(MD))["F8"].body
    assert "CVSS side-by-side toggle" in body
    assert "Track verb: All four" in body
    assert "owner" not in body.lower()  # people self-assign on GitHub
    assert body.endswith("Source: docs/FEATURES.md")
    assert "\n#" not in body  # stops at the next heading of any level


TABLE = "| ID | Feature | Area | Priority | Track verb | Status |\n|---|---|---|---|---|---|\n"


def test_done_and_dropped_skipped():
    md = TABLE + "| X1 | Done | DATA | Must | — | ✅ |\n"
    md += "| X2 | Gone | DATA | Must | — | ❌ |\n"
    assert parse_features(md) == []


def test_row_without_section():
    md = TABLE + "| X3 | New | FRONTEND | Should | — | ⬜ |\n"
    assert parse_features(md)[0].body.startswith("No details in FEATURES.md yet.")


def test_unknown_area_raises():
    with pytest.raises(ValueError, match="X4"):
        parse_features(TABLE + "| X4 | Typo | DEVV | Must | — | ⬜ |\n")


def test_every_ticket_title_starts_with_its_area():
    for t in parse_features(MD) + FOLLOW_UPS:
        area = t.title[1 : t.title.index("]")]
        assert t.title.startswith(f"[{area}] "), t.title
        assert area in AREAS and f"area: {area.lower()}" in t.labels, t.title


KNOWN = set(LABELS) | {"enhancement", "bug", "documentation", "accessibility"}


def test_every_label_is_known():
    for t in parse_features(MD) + FOLLOW_UPS:
        assert set(t.labels) <= KNOWN, t.title


def test_follow_ups_have_one_priority_and_area_each():
    assert len(FOLLOW_UPS) == 8
    for t in FOLLOW_UPS:
        assert sum(label.startswith("priority: ") for label in t.labels) == 1, t.title
        assert sum(label.startswith("area: ") for label in t.labels) == 1, t.title


def gh(number, title, *labels):
    return {"number": number, "title": title, "labels": [{"name": n} for n in labels]}


def test_issue_key_ignores_area_prefix():
    assert issue_key("[AI] F4: Model") == issue_key("F4: Model renamed") == "F4"
    assert issue_key("[DOCS] chore: confirm licences") == "chore: confirm licences"


def test_issue_key_ignores_several_prefixes():
    assert issue_key("[MUST][DATA] F2: Collect") == "F2"
    assert issue_key("[SHOULD] [BACKEND] fix: k") == "fix: k"


def test_titles_carry_area_but_no_priority_text():
    titles = {issue_key(t.title): t.title for t in all_tickets(MD)}
    assert titles["F4"] == "[AI] F4: Exploitation-likelihood model with reason codes"
    for t in all_tickets(MD):
        assert not t.title.startswith(("[MUST]", "[SHOULD]", "[STRETCH]")), t.title


def test_sync_renames_priority_prefixed_titles():
    t = Ticket("[DATA] F2: Collect", "b", ("priority: must", "area: data"))
    live = [gh(3, "[MUST][DATA] F2: Collect", "priority: must", "area: data")]
    assert sync_plan([t], live) == ([], [(3, t)])


def test_sync_matches_live_double_prefixed_titles():
    t = Ticket("[DATA] F2: Collect", "b", ("priority: must", "area: data"))
    live = [gh(3, "[MUST][DATA] F2: Collect", "priority: must", "area: data")]
    create, _ = sync_plan([t], live)
    assert create == []  # never a duplicate of an existing issue


def test_sync_renames_old_titles_and_creates_new():
    new = Ticket("[AI] F4: Model", "b", ("priority: must", "area: ai", "enhancement"))
    extra = Ticket("[DATA] F2: Collect", "b", ("priority: must", "area: data", "enhancement"))
    old = [gh(5, "F4: Model", "priority: must", "enhancement")]
    assert sync_plan([new, extra], old) == ([extra], [(5, new)])


def test_sync_is_a_no_op_when_up_to_date():
    t = Ticket("[AI] F4: Model", "b", ("priority: must", "area: ai"))
    assert sync_plan([t], [gh(5, "[AI] F4: Model", "priority: must", "area: ai", "x")]) == ([], [])


def test_edit_renames_and_adds_labels():
    calls = []
    edit_issue(
        5,
        Ticket("[AI] F4: M", "b", ("area: ai", "priority: must")),
        run=lambda *a, **kw: calls.append((a, kw)),
    )
    (args,), kw = calls[0]
    assert args[:4] == ["gh", "issue", "edit", "5"]
    assert args[args.index("--title") + 1] == "[AI] F4: M"
    assert args.count("--add-label") == 2 and kw["check"] is True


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
