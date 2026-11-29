"""F5 likelihood from F4's precomputed scores: that day's row, unknown when absent."""

import json
from datetime import date

import pyarrow as pa

from tunihack_ti.api.schemas import ReasonCode
from tunihack_ti.rank.likelihood import SOURCES, ModelLikelihood
from tunihack_ti.rank.schema import Likelihood
from tunihack_ti.store import SCORES_SCHEMA, Store, write_scores

D = date(2025, 7, 2)
REASONS = [{"code": "epss", "value": 0.42, "source": "FIRST", "seen_on": "2025-07-01"}]


def test_model_source_reads_that_days_scores(tmp_path):
    p = tmp_path / "scores.parquet"
    row = {
        "cve_id": "CVE-1", "likelihood": 0.8, "rank": 1, "reasons": json.dumps(REASONS),
        "contested": True, "model": "final", "cvss": 9.0, "epss": 0.42,
    }  # fmt: skip
    rows = [{**row, "day": D}, {**row, "day": date(2025, 7, 1), "likelihood": 0.1}]
    write_scores(pa.Table.from_pylist(rows, schema=SCORES_SCHEMA), p)
    assert SOURCES["model"] is ModelLikelihood
    with Store.open() as store:
        got = ModelLikelihood(store, path=p).score(["CVE-1", "CVE-2"], D)
        unscored = ModelLikelihood(store, path=p).score(["CVE-1"], date(2025, 7, 3))
    reason = ReasonCode(code="epss", value=0.42, source="FIRST", seen_on=date(2025, 7, 1))
    assert got["CVE-1"] == Likelihood(value=0.8, reasons=[reason], contested=True)
    assert got["CVE-2"] == Likelihood(value=None, reasons=[])
    # a day with no scores falls back to EPSS (none in this empty store: unknown, source FIRST)
    assert [r.source for r in unscored["CVE-1"].reasons] == ["FIRST"]
