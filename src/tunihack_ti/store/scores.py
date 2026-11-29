"""F4's daily score file: one row per (day, cve_id), read by F5's model likelihood source."""

import os
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

SCORES_SCHEMA = pa.schema(
    [
        ("day", pa.date32()),
        ("cve_id", pa.string()),
        ("likelihood", pa.float64()),
        ("rank", pa.int32()),
        ("reasons", pa.string()),  # JSON list of {code, value, source, seen_on}
        ("contested", pa.bool_()),
        ("model", pa.string()),
        ("cvss", pa.float64()),
        ("epss", pa.float64()),
    ]
)


def _read(path: Path, filters: list[tuple[str, str, list[date]]] | None) -> pa.Table:
    if not path.exists():
        return SCORES_SCHEMA.empty_table()
    return pq.read_table(path, schema=SCORES_SCHEMA, filters=filters)


def read_scores(path: Path, days: Sequence[date] | None = None) -> pa.Table:
    """Rows of `days` (all days when None); an empty table when the file is missing."""
    return _read(path, None if days is None else [("day", "in", list(days))])


def write_scores(table: pa.Table, path: Path) -> None:
    """Replace the rows of the days in `table`, keep the other days. Atomic: temp file, replace."""
    new = table.select(SCORES_SCHEMA.names).cast(SCORES_SCHEMA)
    keep = _read(path, [("day", "not in", new.column("day").unique().to_pylist())])
    out = pa.concat_tables([keep, new]).sort_by([("day", "ascending"), ("rank", "ascending")])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    pq.write_table(out, tmp, compression="zstd")
    os.replace(tmp, path)


def scored_days(path: Path) -> set[date]:
    if not path.exists():
        return set()
    return set(pq.read_table(path, columns=["day"]).column("day").unique().to_pylist())
