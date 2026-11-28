"""Create prioritised GitHub issues from docs/FEATURES.md (dry run unless --apply)."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Ticket:
    title: str
    body: str
    labels: tuple[str, ...]


# an empty value means the role gets no owner label
OWNERS: dict[str, str] = {
    "ML 1": "owner: ml-1",
    "ML 2": "owner: ml-2",
    "Backend": "owner: backend",
    "Frontend": "owner: frontend",
    "Any member": "",
    "—": "",
}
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
        owner_labels: list[str] = []
        for part in (p.strip() for p in owner.split("+")):
            if part not in OWNERS:
                raise ValueError(f"{fid}: unknown owner {part!r}")
            if OWNERS[part]:
                owner_labels.append(OWNERS[part])
        body = sections.get(fid) or "No details in FEATURES.md yet."
        body += f"\n\nTrack verb: {verb} · Status: {status} · Source: docs/FEATURES.md"
        labels = (f"priority: {priority.lower()}", *owner_labels, "enhancement")
        tickets.append(Ticket(f"{fid}: {feature}", body, labels))
    return tickets
