"""The two pre-registered baselines (DESIGN §4): sort by CVSS, sort by EPSS as of D."""

from collections.abc import Sequence
from datetime import date

from tunihack_ti.api.schemas import ReasonCode
from tunihack_ti.rank.likelihood import EpssLikelihood, LikelihoodSource
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.store import Store


class CvssBaseline(LikelihoodSource):
    """Today's NVD CVSS (allowed for this baseline only, AGENTS.md), else the CNA's CVSS.
    Not a probability: only the order matters, which is all the metrics read."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def score(self, cve_ids: Sequence[str], as_of: date) -> dict[str, Likelihood]:
        rows = {r["cve_id"]: r for r in self._store.cvss_as_of(cve_ids, as_of).to_pylist()}
        out: dict[str, Likelihood] = {}
        for cve_id in cve_ids:
            row = rows.get(cve_id)
            value = None if row is None else row["cvss_score"]
            reason = ReasonCode(
                code="cvss",
                value=value,
                source="unknown" if row is None else row["source"],
                seen_on=None if row is None else row["first_seen"],
            )
            out[cve_id] = Likelihood(value=value, reasons=[reason])
        return out


BASELINES: dict[str, type[LikelihoodSource]] = {"cvss": CvssBaseline, "epss": EpssLikelihood}
