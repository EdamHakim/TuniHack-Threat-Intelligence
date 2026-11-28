"""Create prioritised GitHub issues from docs/FEATURES.md (dry run unless --apply)."""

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
        if not line.startswith("| ") or len(cells) != 6 or not ID.match(cells[0]):
            continue
        fid, feature, priority, owner, verb, status = cells
        if status in ("✅", "❌"):
            continue
        body = sections.get(fid) or "No details in FEATURES.md yet."
        # no owner labels: people assign themselves on GitHub; the role is only a suggestion
        body += f"\n\nSuggested owner: {owner} · Track verb: {verb} · Status: {status}"
        body += " · Source: docs/FEATURES.md"
        labels = (f"priority: {priority.lower()}", "enhancement")
        tickets.append(Ticket(f"{fid}: {feature}", body, labels))
    return tickets


LABELS: dict[str, tuple[str, str]] = {
    "priority: must": ("b60205", "Needed for the submission"),
    "priority: should": ("fbca04", "Makes the demo strong"),
    "priority: stretch": ("0e8a16", "Only after 04:00 on 29 Nov"),
}

# follow-ups from the repo-skeleton final review
FOLLOW_UPS: list[Ticket] = [
    Ticket(
        "fix: environment variables can override frozen settings",
        "Setting `K`, `LABEL_DAYS` or `POOL_DAYS` in the environment overrides "
        "`config/settings.yaml`, so a stray variable silently changes a frozen value. Read the "
        "frozen fields from the YAML file only, and have `make evidence` fail when they differ "
        "from the pre-registration.",
        ("priority: must", "bug"),
    ),
    Ticket(
        "chore: confirm data-source licences in DISCLOSURE.md",
        'Each source marked "to confirm" in `docs/DISCLOSURE.md` gets its licence or terms '
        "checked and filled in before its first use, with the date.",
        ("priority: must", "documentation"),
    ),
    Ticket(
        "fix: /rank default k duplicates K from settings.yaml",
        "`api/main.py` hard-codes `k = 20`. Default it to `get_settings().k`, so the API and "
        "the evaluation cannot diverge.",
        ("priority: should", "bug"),
    ),
    Ticket(
        "fix: validate dates and profile on /replay/events and /ask",
        "`/replay/events` accepts `from` after `to` and future dates; `/ask` does not check "
        "`as_of` or `profile`. Reuse the shared `as_of` and profile dependencies.",
        ("priority: should", "bug"),
    ),
    Ticket(
        "fix: check product families on POST /profiles",
        "POST `/profiles` accepts any family name. Check names against the product-family "
        "vocabulary once F1 matching exists.",
        ("priority: should", "bug"),
    ),
    Ticket(
        "fix: translate preset profile names in the UI",
        "In French mode the preset names stay in English. Render `t('profile.<id>')`, falling "
        "back to `name`, with keys in `en.json` and `fr.json`.",
        ("priority: should", "bug"),
    ),
    Ticket(
        "fix: language toggle should set html lang and page title",
        "The toggle changes only `<main lang>`. Set `document.documentElement.lang` and "
        "`document.title` from i18n. Click-test the toggle in a browser, which has not been "
        "done yet.",
        ("priority: should", "bug", "accessibility"),
    ),
    Ticket(
        "fix: settings paths only work from an editable install",
        "`REPO_ROOT = parents[2]` points into site-packages when installed from a wheel. Add a "
        "`TUNIHACK_ROOT` override, or document the limit.",
        ("priority: stretch", "bug"),
    ),
]


def plan_issues(tickets: list[Ticket], existing_titles: set[str]) -> list[Ticket]:
    return [t for t in tickets if t.title not in existing_titles]


def create_issue(t: Ticket, run: Callable[..., Any] = subprocess.run) -> None:
    args = ["gh", "issue", "create", "--title", t.title, "--body-file", "-"]
    for label in t.labels:
        args += ["--label", label]
    # body on stdin as UTF-8: a command-line argument can be garbled by the Windows code page
    run(args, input=t.body.encode("utf-8"), check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create the issues on GitHub")
    apply = parser.parse_args(argv).apply
    tickets = parse_features(FEATURES.read_text(encoding="utf-8")) + FOLLOW_UPS
    if not apply:
        for t in tickets:
            print(f"would create: {t.title} [{', '.join(t.labels)}]")
        return 0
    current = ""
    try:
        for name, (color, desc) in LABELS.items():
            current = f"label {name}"
            subprocess.run(
                ["gh", "label", "create", name, "--color", color, "--description", desc, "--force"],
                check=True,
            )
        current = "issue list"
        out = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "500", "--json", "title"],
            check=True,
            capture_output=True,
            encoding="utf-8",
        ).stdout
        for t in plan_issues(tickets, {i["title"] for i in json.loads(out)}):
            current = t.title
            create_issue(t)
            print(f"created: {t.title}")
    except subprocess.CalledProcessError:
        print(f"failed on: {current}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
