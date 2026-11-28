"""A three-day synthetic world for the E1 tests (synthetic CVE IDs), K = 1."""

from collections.abc import Sequence
from datetime import date

from tunihack_ti.evaluate import EvalConfig, Evaluator
from tunihack_ti.evaluate.schema import Window
from tunihack_ti.rank.likelihood import LikelihoodSource
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, KevRecord

PUBLISHED = date(2025, 2, 20)
WINDOW = Window("validate", date(2025, 3, 1), date(2025, 3, 3))
X = "CVE-2025-9001"  # KEV 2 Mar: positive on 1 Mar, out of the pool from 2 Mar
Y = "CVE-2025-9002"  # KEV 31 May: 91 days after 1 Mar (negative), ≤ 90 after 2 and 3 Mar
Z = "CVE-2025-9003"  # never in KEV
CONFIG = EvalConfig(k=1, pool_days=30, label_days=90, bootstrap_reps=100, seed=1)

PERFECT: dict[str, float | None] = {X: 0.95, Y: 0.9, Z: 0.0}
FLAWED: dict[str, float | None] = {X: 0.9, Y: 0.5, Z: 0.7}  # hits X on 1 Mar, then Z over Y
UNKNOWN: dict[str, float | None] = {X: None, Y: None, Z: None}


class StubSource(LikelihoodSource):
    """Fixed scores; records every call so tests can check what a source was shown."""

    def __init__(self, values: dict[str, float | None]) -> None:  # pyright: ignore[reportMissingSuperCall]
        self._values = values
        self.calls: list[tuple[list[str], date]] = []

    def score(self, cve_ids: Sequence[str], as_of: date) -> dict[str, Likelihood]:
        self.calls.append((list(cve_ids), as_of))
        return {c: Likelihood(value=self._values[c], reasons=[]) for c in cve_ids}


def cve(cve_id: str, updated: date | None = None) -> CveRecord:
    return CveRecord(
        cve_id=cve_id,
        first_seen=PUBLISHED,
        date_updated=updated,
        assigner="acme",
        vendors=["Acme"],
        products=["Widget"],
        cwes=[],
        cvss_score=5.0,
        cvss_version="3.1",
        description=None,
    )


def kev(cve_id: str, added: date) -> KevRecord:
    return KevRecord(
        cve_id=cve_id, first_seen=added, vendor="Acme", product="Widget", ransomware=""
    )


def build_store(y_updated: date | None = date(2025, 3, 2)) -> Store:
    s = Store.open()
    s.replace_cves([cve(X), cve(Y, updated=y_updated), cve(Z)])
    s.replace_kev([kev(X, date(2025, 3, 2)), kev(Y, date(2025, 5, 31))])
    return s


def evaluator(
    store: Store,
    prototype: dict[str, float | None],
    cvss: dict[str, float | None] = PERFECT,
    epss: dict[str, float | None] = UNKNOWN,
) -> tuple[Evaluator, StubSource]:
    proto = StubSource(prototype)
    sources: dict[str, LikelihoodSource] = {
        "prototype": proto,
        "cvss": StubSource(cvss),
        "epss": StubSource(epss),
    }
    return Evaluator(store, sources, "stub", CONFIG), proto
