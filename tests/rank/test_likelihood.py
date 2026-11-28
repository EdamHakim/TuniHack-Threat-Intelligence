"""F5 likelihood plug-in point: EPSS as of D, unknown stays unknown, nothing after D."""

import gzip
from datetime import date, timedelta
from pathlib import Path

import pytest

from tunihack_ti.api.schemas import ReasonCode
from tunihack_ti.rank.exceptions import UnknownLikelihoodSourceError
from tunihack_ti.rank.likelihood import make_likelihood
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord, EpssFile

D = date(2025, 3, 10)
CVE_ID = "CVE-2025-0001"


def put_epss(store: Store, tmp_path: Path, day: date, rows: str) -> None:
    path = tmp_path / f"epss_{day}.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write(f"#model_version:v2025.03.14,score_date:{day}\ncve,epss,percentile\n{rows}")
    store.put_epss(
        EpssFile(path=str(path), score_date=day, model_version="v2025.03.14", skip_lines=1),
        window_days=30,
    )


@pytest.fixture
def store() -> Store:
    s = Store.open()
    s.replace_cves(
        [
            CveRecord(
                cve_id=CVE_ID,
                first_seen=D - timedelta(days=5),
                date_updated=None,
                assigner="acme",
                vendors=["Acme"],
                products=["Widget"],
                cwes=[],
                cvss_score=None,
                cvss_version=None,
                description=None,
            )
        ]
    )
    return s


def test_epss_value_and_dated_reason(store, tmp_path):
    put_epss(store, tmp_path, D - timedelta(days=1), f"{CVE_ID},0.42,0.9\n")
    got = make_likelihood("epss", store).score([CVE_ID], D)[CVE_ID]
    reason = ReasonCode(code="epss", value=0.42, source="FIRST", seen_on=D - timedelta(days=1))
    assert got == Likelihood(value=0.42, reasons=[reason])


def test_missing_epss_is_unknown_not_zero(store):
    got = make_likelihood("epss", store).score([CVE_ID], D)[CVE_ID]
    assert got.value is None
    assert got.reasons == [ReasonCode(code="epss", value=None, source="FIRST", seen_on=None)]


def test_epss_after_d_is_not_used(store, tmp_path):
    put_epss(store, tmp_path, D + timedelta(days=1), f"{CVE_ID},0.99,0.99\n")
    assert make_likelihood("epss", store).score([CVE_ID], D)[CVE_ID].value is None


def test_unknown_source_name_raises(store):
    with pytest.raises(UnknownLikelihoodSourceError):
        make_likelihood("nope", store)
