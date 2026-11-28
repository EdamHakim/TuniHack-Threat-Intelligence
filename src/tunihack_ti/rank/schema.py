"""Types for F5 ranking."""

from dataclasses import dataclass
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from tunihack_ti.api.schemas import ReasonCode


class Rule(BaseModel):
    """Case-insensitive "contains" test on a CVE's CNA vendor and/or product strings."""

    model_config = ConfigDict(frozen=True)

    vendor: str | None = None
    product: str | None = None

    @model_validator(mode="after")
    def _needs_a_term(self) -> Self:
        if self.vendor is None and self.product is None:
            raise ValueError("a rule needs a vendor or a product")
        return self


class Family(BaseModel):
    """One product family of `config/families.yaml`."""

    model_config = ConfigDict(frozen=True)

    family: str
    core: list[Rule]
    plugin: list[Rule] = []


@dataclass(frozen=True, slots=True)
class Likelihood:
    """How likely a CVE is to be confirmed exploited soon; `None` = unknown, never filled in."""

    value: float | None
    reasons: list[ReasonCode]
    contested: bool = False  # F4: CVSS, EPSS and the model disagree on this CVE


@dataclass(frozen=True, slots=True)
class Match:
    family: str
    plugin: bool  # third-party plugin, counts at plugin_weight


@dataclass(frozen=True, slots=True)
class Watch:
    """One day for a reader: the pool CVEs that count for them, and the k they are shown."""

    pool: frozenset[str]
    top: frozenset[str]
