"""Create or update prioritised GitHub issues from docs/FEATURES.md (dry run unless --apply)."""

import argparse
import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FEATURES = Path(__file__).resolve().parents[1] / "docs" / "FEATURES.md"


@dataclass(frozen=True)
class Ticket:
    title: str
    body: str
    labels: tuple[str, ...]


ID = re.compile(r"^[A-Z]\d+b?$")
# the area is the [PREFIX] in every issue title, so a reader knows the kind of work at a glance
AREAS: dict[str, str] = {
    "AI": "Models, evaluation, trends, LLM assistant",
    "DATA": "Feeds, point-in-time store, correlation",
    "BACKEND": "API, profiles, ranking service",
    "FRONTEND": "React UI",
    "DOCS": "Docs, disclosure, report",
    "RESEARCH": "User research, interviews",
}


def _sections(md: str) -> dict[str, str]:
    out: dict[str, str] = {}
    current: str | None = None
    for line in md.splitlines():
        if line.startswith("#"):
            m = re.match(r"^### (\S+?)\. ", line)
            current = m.group(1) if m else None
            if current:
                out[current] = ""
        elif current:
            out[current] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def parse_features(md: str) -> list[Ticket]:
    sections = _sections(md)
    tickets: list[Ticket] = []
    for line in md.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("| ") or len(cells) != 7 or not ID.match(cells[0]):
            continue
        fid, feature, area, priority, owner, verb, status = cells
        if status in ("✅", "❌"):
            continue
        if area not in AREAS:
            raise ValueError(f"{fid}: unknown area {area!r}")
        body = sections.get(fid) or "No details in FEATURES.md yet."
        # no owner labels: people assign themselves on GitHub; the role is only a suggestion
        body += f"\n\nSuggested owner: {owner} · Track verb: {verb} · Status: {status}"
        body += " · Source: docs/FEATURES.md"
        labels = (f"priority: {priority.lower()}", f"area: {area.lower()}", "enhancement")
        tickets.append(Ticket(f"[{area}] {fid}: {feature}", body, labels))
    return tickets


LABELS: dict[str, tuple[str, str]] = {
    "priority: must": ("b60205", "Needed for the submission"),
    "priority: should": ("fbca04", "Makes the demo strong"),
    "priority: stretch": ("0e8a16", "Only after 04:00 on 29 Nov"),
    **{f"area: {a.lower()}": ("1d76db", d) for a, d in AREAS.items()},
}

# follow-ups from the repo-skeleton final review
FOLLOW_UPS: list[Ticket] = [
    Ticket(
        "[BACKEND] fix: environment variables can override frozen settings",
        "Setting `K`, `LABEL_DAYS` or `POOL_DAYS` in the environment overrides "
        "`config/settings.yaml`, so a stray variable silently changes a frozen value. Read the "
        "frozen fields from the YAML file only, and have `make evidence` fail when they differ "
        "from the pre-registration.",
        ("priority: must", "area: backend", "bug"),
    ),
    Ticket(
        "[DOCS] chore: confirm data-source licences in DISCLOSURE.md",
        'Each source marked "to confirm" in `docs/DISCLOSURE.md` gets its licence or terms '
        "checked and filled in before its first use, with the date.",
        ("priority: must", "area: docs", "documentation"),
    ),
    Ticket(
        "[BACKEND] fix: /rank default k duplicates K from settings.yaml",
        "`api/main.py` hard-codes `k = 20`. Default it to `get_settings().k`, so the API and "
        "the evaluation cannot diverge.",
        ("priority: should", "area: backend", "bug"),
    ),
    Ticket(
        "[BACKEND] fix: validate dates and profile on /replay/events and /ask",
        "`/replay/events` accepts `from` after `to` and future dates; `/ask` does not check "
        "`as_of` or `profile`. Reuse the shared `as_of` and profile dependencies.",
        ("priority: should", "area: backend", "bug"),
    ),
    Ticket(
        "[BACKEND] fix: check product families on POST /profiles",
        "POST `/profiles` accepts any family name. Check names against the product-family "
        "vocabulary once F1 matching exists.",
        ("priority: should", "area: backend", "bug"),
    ),
    Ticket(
        "[FRONTEND] fix: translate preset profile names in the UI",
        "In French mode the preset names stay in English. Render `t('profile.<id>')`, falling "
        "back to `name`, with keys in `en.json` and `fr.json`.",
        ("priority: should", "area: frontend", "bug"),
    ),
    Ticket(
        "[FRONTEND] fix: language toggle should set html lang and page title",
        "The toggle changes only `<main lang>`. Set `document.documentElement.lang` and "
        "`document.title` from i18n. Click-test the toggle in a browser, which has not been "
        "done yet.",
        ("priority: should", "area: frontend", "bug", "accessibility"),
    ),
    Ticket(
        "[BACKEND] fix: settings paths only work from an editable install",
        "`REPO_ROOT = parents[2]` points into site-packages when installed from a wheel. Add a "
        "`TUNIHACK_ROOT` override, or document the limit.",
        ("priority: stretch", "area: backend", "bug"),
    ),
]


def with_priority(t: Ticket) -> Ticket:
    """Title as used on GitHub: "[MUST][DATA] F2: ...", priority first, then area."""
    priority = next(lb for lb in t.labels if lb.startswith("priority: "))
    return Ticket(f"[{priority.removeprefix('priority: ').upper()}]{t.title}", t.body, t.labels)


def all_tickets(md: str) -> list[Ticket]:
    return [with_priority(t) for t in parse_features(md) + FOLLOW_UPS]


def issue_key(title: str) -> str:
    """Stable identity of an issue: the feature ID, or the title without its [..] prefixes."""
    # titles on GitHub may carry several prefixes, e.g. "[MUST][DATA] F2: ..."; strip them all,
    # or no existing issue matches and --apply creates a duplicate of every one
    bare = re.sub(r"^(?:\[[A-Z]+\]\s*)+", "", title)
    m = re.match(r"^([A-Z]\d+b?): ", bare)
    return m.group(1) if m else bare


def sync_plan(
    tickets: list[Ticket], existing: list[dict[str, Any]]
) -> tuple[list[Ticket], list[tuple[int, Ticket]]]:
    """Tickets to create, and (issue number, ticket) pairs whose title or labels are behind."""
    by_key = {issue_key(i["title"]): i for i in existing}
    create: list[Ticket] = []
    update: list[tuple[int, Ticket]] = []
    for t in tickets:
        old = by_key.get(issue_key(t.title))
        if old is None:
            create.append(t)
        elif old["title"] != t.title or not set(t.labels) <= {lb["name"] for lb in old["labels"]}:
            update.append((old["number"], t))
    return create, update


def create_issue(t: Ticket, run: Callable[..., Any] = subprocess.run) -> None:
    args = ["gh", "issue", "create", "--title", t.title, "--body-file", "-"]
    for label in t.labels:
        args += ["--label", label]
    # body on stdin as UTF-8: a command-line argument can be garbled by the Windows code page
    run(args, input=t.body.encode("utf-8"), check=True)


def edit_issue(number: int, t: Ticket, run: Callable[..., Any] = subprocess.run) -> None:
    # renames and adds labels; never removes labels or rewrites the body people may have edited
    args = ["gh", "issue", "edit", str(number), "--title", t.title]
    for label in t.labels:
        args += ["--add-label", label]
    run(args, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the changes to GitHub")
    apply = parser.parse_args(argv).apply
    tickets = all_tickets(FEATURES.read_text(encoding="utf-8"))
    current = "issue list"
    try:
        out = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "500"]
            + ["--json", "number,title,labels"],
            check=True,
            capture_output=True,
            encoding="utf-8",
        ).stdout
        create, update = sync_plan(tickets, json.loads(out))
        if not apply:
            for t in create:
                print(f"would create: {t.title} [{', '.join(t.labels)}]")
            for n, t in update:
                print(f"would update #{n}: {t.title} [{', '.join(t.labels)}]")
            return 0
        for name, (color, desc) in LABELS.items():
            current = f"label {name}"
            subprocess.run(
                ["gh", "label", "create", name, "--color", color, "--description", desc, "--force"],
                check=True,
            )
        for t in create:
            current = t.title
            create_issue(t)
            print(f"created: {t.title}")
        for n, t in update:
            current = t.title
            edit_issue(n, t)
            print(f"updated #{n}: {t.title}")
    except subprocess.CalledProcessError as e:
        print(f"failed on: {current}\n{e.stderr or ''}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
