# GitHub Issues Backlog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One GitHub issue per open feature in `docs/FEATURES.md`, plus one per follow-up fix from the repo-skeleton review, each labelled with its priority and owner.

**Architecture:** A small script, `scripts/issues.py`, parses `docs/FEATURES.md`, which stays the single source of truth for features. It merges the parsed features with a fixed list of follow-up tickets and drives the `gh` CLI. It is dry-run by default and idempotent: it skips any issue whose title already exists, so it can be re-run safely after FEATURES.md changes.

**Tech Stack:** Python 3.12 standard library (`re`, `subprocess`, `dataclasses`, `argparse`), `gh` CLI (signed in as the repo owner, `repo` scope), pytest.

**Spec:** `docs/FEATURES.md` (IDs, priorities, owners, status) and `AGENTS.md` (bookkeeping rules). The follow-up tickets come from the repo-skeleton final review, and their text is fixed in Task 2.

## Global Constraints

- Priority labels mirror FEATURES.md exactly: `priority: must`, `priority: should`, `priority: stretch`.
- Owner labels: `owner: ml-1`, `owner: ml-2`, `owner: backend`, `owner: frontend`. A shared owner ("Backend + ML 1") gets both labels. "Any member" and "—" get no owner label.
- Type labels reuse the repo's existing labels: `enhancement` (features), `bug` (fixes), `documentation`, `accessibility`. Create no new type labels.
- Feature issue title: `<ID>: <Feature column text>`, for example `F1: Company profile (product families + presets)`.
- Features whose status is ✅ or ❌ get no issue.
- The repo is private. Issue bodies contain no personal data and no secrets.
- Issue text follows the output rules: never "you are vulnerable" or "threat detected".
- No new dependencies. The script runs as `uv run python scripts/issues.py [--apply]`.

## Review Focus

1. **Re-running the script:** a second `--apply` must create nothing new. This is covered by `test_plan_skips_existing_titles`.
2. **Non-ASCII text on Windows:** bodies contain «», é, → and emoji. Passing them as a command-line argument can garble them under a non-UTF-8 console code page. Bodies go through `--body-file -` on stdin, encoded as UTF-8. This is covered by `test_create_passes_body_on_stdin_utf8`.
3. **A `gh` failure partway through:** the script must stop at the first failed `gh` call and report which ticket failed, not carry on silently. Use `check=True`. On a re-run, the idempotent skip resumes the work.
4. **A FEATURES.md row with no `### <ID>.` section** (an ID added to the table only): the script must still create the issue, with the body "No details in FEATURES.md yet." It must not crash. This is covered by `test_row_without_section`.
5. **An unknown owner string** (a typo like "Backed"): the script must raise and name the row. It must not silently drop the owner. This is covered by `test_unknown_owner_raises`.

---

### Task 1: Parse FEATURES.md into tickets

**Files:**
- Create: `scripts/issues.py`
- Modify: `pyproject.toml`: add `pythonpath = ["scripts"]` under `[tool.pytest.ini_options]`, and add `"scripts"` to basedpyright `include`
- Test: `tests/scripts/test_issues.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Ticket`: `title: str`, `body: str`, `labels: tuple[str, ...]`
  - `OWNERS: dict[str, str] = {"ML 1": "owner: ml-1", "ML 2": "owner: ml-2", "Backend": "owner: backend", "Frontend": "owner: frontend", "Any member": "", "—": ""}` (an empty value means no label)
  - `parse_features(md: str) -> list[Ticket]`: one ticket per Overview table row whose Status is not ✅ or ❌, in table order. Labels are, in order: `priority: <priority lowercased>`, the owner labels, then `enhancement`. The body is the bullet or numbered text under `### <ID>. …` up to the next heading, then a blank line, then `Track verb: <verb> · Status: <status> · Source: docs/FEATURES.md`. Raises `ValueError` naming the ID when an owner part is not in `OWNERS`.

- [ ] **Step 1: Write the failing tests**

```python
import pytest

from issues import parse_features
from tunihack_ti.settings import REPO_ROOT

MD = (REPO_ROOT / "docs" / "FEATURES.md").read_text(encoding="utf-8")
IDS = ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "E1", "E2", "R1",
       "F9", "F10", "F10b", "F11", "F12", "F13", "S1", "S2"]


def by_id(tickets):
    return {t.title.split(":")[0]: t for t in tickets}


def test_parses_every_open_feature():
    assert [t.title.split(":")[0] for t in parse_features(MD)] == IDS
    assert by_id(parse_features(MD))["F1"].title == "F1: Company profile (product families + presets)"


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


TABLE = (
    "| ID | Feature | Priority | Owner | Track verb | Status |\n|---|---|---|---|---|---|\n"
)


def test_done_and_dropped_skipped():
    md = TABLE + "| X1 | Done | Must | Backend | — | ✅ |\n| X2 | Dropped | Must | Backend | — | ❌ |\n"
    assert parse_features(md) == []


def test_row_without_section():
    md = TABLE + "| X3 | New | Should | Frontend | — | ⬜ |\n"
    assert parse_features(md)[0].body.startswith("No details in FEATURES.md yet.")


def test_unknown_owner_raises():
    with pytest.raises(ValueError, match="X4"):
        parse_features(TABLE + "| X4 | Typo | Must | Backed | — | ⬜ |\n")
```

- [ ] **Step 2: Run, expect FAIL**: `uv run pytest tests/scripts -v`. Expected: a collection error, `No module named 'issues'`.
- [ ] **Step 3: Implement `parse_features` in `scripts/issues.py`.** Find table rows with a regex on lines that start with `| ` and whose first cell matches `^[A-Z]\d+b?$`. A section is the lines after `### <ID>. …` up to the next line starting with `#` (so `## Should` and `## Never in scope` end it too), keyed by the ID. Split owners on `+` and strip each part.
- [ ] **Step 4: Run `make fmt && make check`.** Expected: green, with the 6 new tests passing.
- [ ] **Step 5: Commit**: `git add scripts/issues.py tests/scripts pyproject.toml && git commit -m "feat(scripts): parse features into github issue tickets"`

---

### Task 2: Follow-up tickets, labels and the `gh` runner

**Files:**
- Modify: `scripts/issues.py`
- Modify: `AGENTS.md` (Bookkeeping section, one line)
- Test: `tests/scripts/test_issues.py`

**Interfaces:**
- Consumes: `Ticket`, `parse_features` (Task 1)
- Produces:
  - `LABELS: dict[str, tuple[str, str]]`, label name → (colour, description): `priority: must` `b60205` "Needed for the submission", `priority: should` `fbca04` "Makes the demo strong", `priority: stretch` `0e8a16` "Only after 04:00 on 29 Nov", and the four owner labels in `5319e7` "Owned by <role>"
  - `FOLLOW_UPS: list[Ticket]`, exactly the table below
  - `plan_issues(tickets: list[Ticket], existing_titles: set[str]) -> list[Ticket]`: the tickets whose title is not in `existing_titles`, in order
  - `create_issue(t: Ticket, run=subprocess.run) -> None`: `gh issue create --title <title> --body-file - [--label <l>]…`, with `input=t.body.encode("utf-8")` and `check=True`
  - `main(argv: list[str] | None = None) -> int`:
    - Without `--apply`, print `would create: <title> [<labels>]` for each planned ticket and return 0.
    - With `--apply`, first run `gh label create <name> --color <c> --description <d> --force` for each label in `LABELS`. Then read the existing titles with `gh issue list --state all --limit 500 --json title`. Then call `create_issue` for each planned ticket and print `created: <title>`.
    - A failed `gh` call (`CalledProcessError`) is printed as `failed on: <title>` and returns 1.

Follow-up tickets (title · labels · body):

| Title | Labels | Body |
|---|---|---|
| `fix: environment variables can override frozen settings` | `priority: must`, `owner: backend`, `bug` | Setting `K`, `LABEL_DAYS` or `POOL_DAYS` in the environment overrides `config/settings.yaml`, so a stray variable silently changes a frozen value. Read the frozen fields from the YAML file only, and have `make evidence` fail when they differ from the pre-registration. |
| `chore: confirm data-source licences in DISCLOSURE.md` | `priority: must`, `owner: backend`, `documentation` | Each source marked "to confirm" in `docs/DISCLOSURE.md` gets its licence or terms checked and filled in before its first use, with the date. |
| `fix: /rank default k duplicates K from settings.yaml` | `priority: should`, `owner: backend`, `bug` | `api/main.py` hard-codes `k = 20`. Default it to `get_settings().k`, so the API and the evaluation cannot diverge. |
| `fix: validate dates and profile on /replay/events and /ask` | `priority: should`, `owner: backend`, `bug` | `/replay/events` accepts `from` after `to` and future dates; `/ask` does not check `as_of` or `profile`. Reuse the shared `as_of` and profile dependencies. |
| `fix: check product families on POST /profiles` | `priority: should`, `owner: backend`, `bug` | POST `/profiles` accepts any family name. Check names against the product-family vocabulary once F1 matching exists. |
| `fix: translate preset profile names in the UI` | `priority: should`, `owner: frontend`, `bug` | In French mode the preset names stay in English. Render `t('profile.<id>')`, falling back to `name`, with keys in `en.json` and `fr.json`. |
| `fix: language toggle should set html lang and page title` | `priority: should`, `owner: frontend`, `bug`, `accessibility` | The toggle changes only `<main lang>`. Set `document.documentElement.lang` and `document.title` from i18n. Click-test the toggle in a browser, which has not been done yet. |
| `fix: settings paths only work from an editable install` | `priority: stretch`, `owner: backend`, `bug` | `REPO_ROOT = parents[2]` points into site-packages when installed from a wheel. Add a `TUNIHACK_ROOT` override, or document the limit. |

- [ ] **Step 1: Write the failing tests** (append to `tests/scripts/test_issues.py`)

```python
from issues import FOLLOW_UPS, LABELS, Ticket, create_issue, plan_issues

KNOWN = set(LABELS) | {"enhancement", "bug", "documentation", "accessibility"}


def test_every_label_is_known():
    for t in parse_features(MD) + FOLLOW_UPS:
        assert set(t.labels) <= KNOWN, t.title


def test_follow_ups_have_one_priority_each():
    assert len(FOLLOW_UPS) == 8
    for t in FOLLOW_UPS:
        assert sum(label.startswith("priority: ") for label in t.labels) == 1, t.title


def test_plan_skips_existing_titles():
    a, b = Ticket("A", "x", ()), Ticket("B", "y", ())
    assert plan_issues([a, b], {"A"}) == [b]
    assert plan_issues([a, b], {"A", "B"}) == []


def test_create_passes_body_on_stdin_utf8():
    calls = []
    create_issue(Ticket("T", "« vôtres » →", ("bug", "priority: must")),
                 run=lambda *a, **kw: calls.append((a, kw)))
    (args,), kw = calls[0]
    assert args[:3] == ["gh", "issue", "create"] and "--body-file" in args
    assert args.count("--label") == 2
    assert kw["input"] == "« vôtres » →".encode("utf-8") and kw["check"] is True
```

- [ ] **Step 2: Run, expect FAIL**: `uv run pytest tests/scripts -v`. Expected: ImportError on `FOLLOW_UPS`.
- [ ] **Step 3: Implement** `LABELS`, `FOLLOW_UPS`, `plan_issues`, `create_issue` and `main` in `scripts/issues.py`, with `if __name__ == "__main__": raise SystemExit(main())`.
- [ ] **Step 4: Run `make fmt && make check`.** Expected: green, with 10 tests in `tests/scripts`.
- [ ] **Step 5: Dry run**: `uv run python scripts/issues.py`. Expected: 27 `would create:` lines (19 features and 8 follow-ups), with no gh calls made.
- [ ] **Step 6: AGENTS.md.** Under Bookkeeping, add: `- Work is tracked as GitHub issues, created from FEATURES.md by \`uv run python scripts/issues.py --apply\` (dry run without the flag); priority labels mirror FEATURES.md.`
- [ ] **Step 7: Commit**: `git add scripts/issues.py tests/scripts AGENTS.md && git commit -m "feat(scripts): create prioritised github issues from features"`
- [ ] **Step 8: Ask the user before running `--apply`.** It creates 27 issues on the shared GitHub repo, which is an outward-facing action.
- [ ] **Step 9: Apply**: `uv run python scripts/issues.py --apply`. Expected: 27 `created:` lines. Then check `gh issue list --label "priority: must" --limit 50`, which should list 11 feature issues and 2 follow-ups. Finally, re-run `--apply`. Expected: 0 created.

---

Not in this plan: milestones per timeline checkpoint, a GitHub Project board, assigning issues to people (the owner roles have no GitHub usernames yet), and writing issue numbers back into FEATURES.md.
