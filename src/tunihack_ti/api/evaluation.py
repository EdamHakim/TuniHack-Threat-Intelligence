"""Flatten an E1 evidence file (`eval/evidence-<window>.json`) into the `/evaluation` contract."""

from typing import Any

from tunihack_ti.api.schemas import EvaluationResponse, ReplayEvent

# per-source fields sent as "<source>.<field>"; unknown (None) values are left out, never filled
SOURCE_FIELDS = (
    "precision",
    "recall",
    "auc_pr",
    "median_lead_days",
    "flagged",
    "positive_cves",
)


def evaluation_view(evidence: dict[str, Any]) -> EvaluationResponse:
    """Metrics for every ranking plus the oracle; misses are the prototype's false negatives."""
    metrics: dict[str, float | None] = {
        "k": evidence["k"],
        "days": evidence["days"],
        "success": float(evidence["success"]),
        "oracle.precision": evidence["oracle_precision"],
        "oracle.recall": evidence["oracle_recall"],
    }
    burst: dict[str, Any] = evidence.get("burst_backtest") or {}
    for field, value in burst.items():
        metrics[f"burst.{field}"] = value
    prototype: dict[str, Any] = {}
    for source in evidence["sources"]:
        if source["name"] == "prototype":
            prototype = source
        for field in SOURCE_FIELDS:
            metrics[f"{source['name']}.{field}"] = source[field]
    misses = [
        ReplayEvent(cve_id=m["cve_id"], kev_date=m["kev_added"], first_top20=None, lead_days=None)
        for m in prototype.get("misses", [])
    ]
    return EvaluationResponse(
        metrics={k: v for k, v in metrics.items() if v is not None}, misses=misses
    )
