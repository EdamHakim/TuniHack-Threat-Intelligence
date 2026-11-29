"""Why an evaluation run must not happen. The test window is scored once, by the chosen model
(AGENTS.md); ModelLikelihood silently falls back to EPSS on a day with no scores, so a missing
day would make the "model" evidence partly EPSS."""

import sys
from datetime import timedelta
from pathlib import Path

from tunihack_ti.evaluate.schema import Window
from tunihack_ti.store import scored_days

EVIDENCE_FILE = "evidence-test.json"
SHOWN_DAYS = 5


def refusals(
    likelihood: str, scores_path: Path, window: Window, evidence_path: Path | None
) -> list[str]:
    """One message per reason to refuse; empty means the run may go ahead. `evidence_path` is
    the scored-once marker, given for the test window only."""
    out: list[str] = []
    if likelihood != "model":
        out.append(f"rank.likelihood is {likelihood!r}; the test window is scored by the model")
    days = (window.start + timedelta(days=i) for i in range((window.end - window.start).days + 1))
    missing = sorted(set(days) - scored_days(scores_path))
    if missing:
        shown = ", ".join(d.isoformat() for d in missing[:SHOWN_DAYS])
        out.append(
            f"{len(missing)} {window.name}-window days have no model scores"
            f" in {scores_path}: {shown}"
        )
    if evidence_path is not None and evidence_path.exists():
        out.append(
            f"{evidence_path} exists: the test window was already scored. "
            "Delete it only to rerun on purpose; the deletion shows in git"
        )
    return out


def refuse_run(
    likelihood: str, scores_path: Path, window: Window, evidence_path: Path | None
) -> None:
    """Exit 1 with the reasons, before anything is computed or written."""
    problems = refusals(likelihood, scores_path, window, evidence_path)
    for problem in problems:
        print(f"refused: {problem}", file=sys.stderr)
    if problems:
        raise SystemExit(1)
