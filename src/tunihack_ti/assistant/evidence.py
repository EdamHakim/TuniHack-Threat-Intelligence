"""F18: the frozen evaluation evidence as a short, display-ready block for the assistant.
Numbers are formatted here so the LLM only ever quotes them; misses are cut at as_of
so a Time Machine replay never shows a KEV addition from its future."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from tunihack_ti.api.evaluation import evaluation_view

EVIDENCE_ID = "EVIDENCE"
NO_EVIDENCE = "No evaluation evidence is available."


@dataclass(frozen=True, slots=True)
class EvidenceBlock:
    text: str
    miss_ids: frozenset[str]


def display(metric: str, value: float) -> str:
    if metric.endswith(("precision", "recall", "auc_pr")) or metric == "burst.base_rate":
        return f"{value * 100:.1f}%"
    if metric == "burst.lift":
        return f"{value:.2f}"
    if metric == "success":
        return "yes" if value else "no"
    return str(int(value))


def evidence_block(evidence: dict[str, Any] | None, as_of: date) -> EvidenceBlock:
    if evidence is None:
        return EvidenceBlock(NO_EVIDENCE, frozenset())
    view = evaluation_view(evidence)
    w = evidence["window"]
    lines = [
        f"Window: {w['name']} ({w['start']} to {w['end']}) · source: make evidence · "
        f"{w['name']} window"
    ]
    lines += [f"{m} = {display(m, v)}" for m, v in view.metrics.items()]
    seen = [m for m in view.misses if m.kev_date <= as_of]
    lines.append(f"Misses (added to KEV on or before {as_of.isoformat()}, never in the top 20):")
    lines += [f"{m.cve_id} · KEV {m.kev_date.isoformat()}" for m in seen] or ["none"]
    return EvidenceBlock("\n".join(lines), frozenset(m.cve_id for m in seen))
