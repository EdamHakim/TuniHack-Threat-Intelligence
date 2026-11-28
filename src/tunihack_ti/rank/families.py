"""Match a CVE's CNA vendor/product strings to the product families a reader ticked (F5).

Only names from the CVE record are read: matching never asks for versions (no audit).
"""

from collections.abc import Iterable, Sequence
from pathlib import Path

import yaml
from pydantic import TypeAdapter
from rapidfuzz.distance import OSA

from tunihack_ti.rank.exceptions import DuplicateFamilyError
from tunihack_ti.rank.schema import Family, Match, Rule


def load_families(path: Path) -> dict[str, Family]:
    items = TypeAdapter(list[Family]).validate_python(yaml.safe_load(path.read_text("utf-8")))
    families: dict[str, Family] = {}
    for f in items:
        if f.family in families:
            raise DuplicateFamilyError(f"duplicate family: {f.family}")
        families[f.family] = f
    return families


def known_family_names(path: Path) -> frozenset[str]:
    """The product-family vocabulary from families.yaml (F1 / #25)."""
    return frozenset(load_families(path))


class FamilyMatcher:
    def __init__(
        self, families: dict[str, Family], fuzzy_max_edits: int, fuzzy_min_len: int
    ) -> None:
        self._families = families
        self._max_edits = fuzzy_max_edits
        self._min_len = fuzzy_min_len

    def match(
        self, vendors: Sequence[str], products: Sequence[str], wanted: Iterable[str]
    ) -> list[Match]:
        """The `wanted` families this CVE matches; a name without an alias matches nothing."""
        vs = [v.lower() for v in vendors]
        ps = [p.lower() for p in products]
        matches: list[Match] = []
        for name in wanted:
            family = self._families.get(name)
            if family is None:
                continue
            if any(self._holds(r, vs, ps) for r in family.core):
                matches.append(Match(family=name, plugin=False))
            elif any(self._holds(r, vs, ps) for r in family.plugin):
                matches.append(Match(family=name, plugin=True))
        return matches

    def _holds(self, rule: Rule, vendors: list[str], products: list[str]) -> bool:
        # vendor and product lists are not paired in the CNA record: any vendor × any product
        return self._any_contains(rule.vendor, vendors) and self._any_contains(
            rule.product, products
        )

    def _any_contains(self, term: str | None, texts: list[str]) -> bool:
        if term is None:
            return True
        term = term.lower()
        if any(term in t for t in texts):
            return True
        # fuzzy is a typo fallback ("NetSclaer ADC", "Microsfot"): at most a few edits, a swap
        # counting as one. Similarity ratios let lookalikes in (orocommerce~woocommerce 91,
        # FortiDDoS~FortiOS 88); short terms ("php", "f5") never fuzz
        return len(term) >= self._min_len and any(
            OSA.distance(term, t) <= self._max_edits for t in texts
        )
