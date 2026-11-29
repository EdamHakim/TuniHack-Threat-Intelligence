"""Where F5 gets each CVE's likelihood: EPSS as of D, or F4's model scores for D."""

import json
from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from tunihack_ti.api.schemas import ReasonCode
from tunihack_ti.rank.exceptions import UnknownLikelihoodSourceError
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store, read_scores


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


class ModelLikelihood(LikelihoodSource):
    """F4's precomputed daily scores (`python -m tunihack_ti.model`); no row means unknown.

    A day with no scores at all (before validation, or not yet scored) falls back to EPSS."""

    def __init__(self, store: Store, path: Path | None = None) -> None:
        self._path = path or get_settings().model.dir / "scores.parquet"
        self._epss = EpssLikelihood(store)

    def score(self, cve_ids: Sequence[str], as_of: date) -> dict[str, Likelihood]:
        rows = {r["cve_id"]: r for r in read_scores(self._path, [as_of]).to_pylist()}
        if not rows:
            return self._epss.score(cve_ids, as_of)
        out: dict[str, Likelihood] = {}
        for cve_id in cve_ids:
            row = rows.get(cve_id)
            if row is None:
                out[cve_id] = Likelihood(value=None, reasons=[])
                continue
            reasons = [ReasonCode(**r) for r in json.loads(row["reasons"])]
            out[cve_id] = Likelihood(row["likelihood"], reasons, contested=bool(row["contested"]))
        return out


SOURCES: dict[str, type[LikelihoodSource]] = {"epss": EpssLikelihood, "model": ModelLikelihood}


def make_likelihood(name: str, store: Store) -> LikelihoodSource:
    source = SOURCES.get(name)
    if source is None:
        raise UnknownLikelihoodSourceError(f"unknown likelihood source: {name}")
    return source(store)
