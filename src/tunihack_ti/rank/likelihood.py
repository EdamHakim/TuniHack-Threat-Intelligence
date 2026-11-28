"""Where F5 gets each CVE's likelihood. EPSS as of D for now; F4's model registers here later."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import date

from tunihack_ti.api.schemas import ReasonCode
from tunihack_ti.rank.exceptions import UnknownLikelihoodSourceError
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.store import Store


class LikelihoodSource(ABC):
    @abstractmethod
    def __init__(self, store: Store) -> None: ...

    @abstractmethod
    def score(self, cve_ids: Sequence[str], as_of: date) -> dict[str, Likelihood]:
        """One entry for every requested CVE, using only data public on `as_of`."""


class EpssLikelihood(LikelihoodSource):
    def __init__(self, store: Store) -> None:
        self._store = store

    def score(self, cve_ids: Sequence[str], as_of: date) -> dict[str, Likelihood]:
        rows = {r["cve_id"]: r for r in self._store.epss_as_of(cve_ids, as_of).to_pylist()}
        out: dict[str, Likelihood] = {}
        for cve_id in cve_ids:
            row = rows.get(cve_id)
            value = None if row is None else row["epss"]
            seen_on = None if row is None else row["first_seen"]
            reason = ReasonCode(code="epss", value=value, source="FIRST", seen_on=seen_on)
            out[cve_id] = Likelihood(value=value, reasons=[reason])
        return out


SOURCES: dict[str, type[LikelihoodSource]] = {"epss": EpssLikelihood}


def make_likelihood(name: str, store: Store) -> LikelihoodSource:
    source = SOURCES.get(name)
    if source is None:
        raise UnknownLikelihoodSourceError(f"unknown likelihood source: {name}")
    return source(store)
