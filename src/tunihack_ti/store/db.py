"""DuckDB access. No other module imports duckdb (DESIGN §3, decision 12)."""

import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Self

import duckdb
import pyarrow as pa
from pydantic import BaseModel

from tunihack_ti.store.exceptions import StoreError
from tunihack_ti.store.pool import POOL_MACRO, POOL_SQL
from tunihack_ti.store.schema import (
    KEYS,
    TABLES,
    AddResult,
    AdvisoryRecord,
    CveRecord,
    EpssFile,
    KevRecord,
    NvdCvssRecord,
    PocRecord,
    SsvcRecord,
    Table,
)

DDL: dict[Table, str] = {
    "cve": """CREATE TABLE IF NOT EXISTS cve (
        cve_id VARCHAR PRIMARY KEY, first_seen DATE NOT NULL, date_updated DATE,
        assigner VARCHAR, vendors VARCHAR[], products VARCHAR[], cwes VARCHAR[],
        cvss_score DOUBLE, cvss_version VARCHAR, description VARCHAR)""",
    "kev": """CREATE TABLE IF NOT EXISTS kev (
        cve_id VARCHAR PRIMARY KEY, first_seen DATE NOT NULL,
        vendor VARCHAR, product VARCHAR, ransomware VARCHAR)""",
    "epss": """CREATE TABLE IF NOT EXISTS epss (
        cve_id VARCHAR NOT NULL, first_seen DATE NOT NULL, epss DOUBLE, percentile DOUBLE,
        model_version VARCHAR, PRIMARY KEY (cve_id, first_seen))""",
    "poc": """CREATE TABLE IF NOT EXISTS poc (
        cve_id VARCHAR NOT NULL, first_seen DATE NOT NULL, url VARCHAR NOT NULL,
        fork BOOLEAN NOT NULL, PRIMARY KEY (cve_id, url))""",
    "ssvc": """CREATE TABLE IF NOT EXISTS ssvc (
        cve_id VARCHAR PRIMARY KEY, first_seen DATE NOT NULL,
        automatable VARCHAR, technical_impact VARCHAR)""",
    "nvd_cvss": """CREATE TABLE IF NOT EXISTS nvd_cvss (
        cve_id VARCHAR PRIMARY KEY, first_seen DATE NOT NULL,
        cvss_score DOUBLE NOT NULL, cvss_version VARCHAR NOT NULL)""",
    "advisory": """CREATE TABLE IF NOT EXISTS advisory (
        advisory_id VARCHAR PRIMARY KEY, first_seen DATE NOT NULL, published DATE NOT NULL,
        source VARCHAR NOT NULL, title VARCHAR NOT NULL, url VARCHAR NOT NULL,
        cve_ids VARCHAR[] NOT NULL)""",
}

# Snapshot readers skip key indexes: building them on 6 M EPSS rows took ~26 of the ~30 s load.
_KEY = re.compile(r",\s*PRIMARY KEY \([^)]*\)| PRIMARY KEY")
KEYLESS_DDL: dict[Table, str] = {t: _KEY.sub("", ddl) for t, ddl in DDL.items()}

# EPSS rows are kept only while the CVE can be in the daily pool (published ≤ window days ago).
# shortcut: drops EPSS for older CVEs; widen `window_days` if a feature needs a longer history.
EPSS_INSERT = """
INSERT OR REPLACE INTO epss
SELECT e.cve, $day, e.epss, e.percentile, $model
FROM read_csv($path, skip = $skip, header = true,
              columns = {'cve': 'VARCHAR', 'epss': 'DOUBLE', 'percentile': 'DOUBLE'}) e
JOIN cve c ON c.cve_id = e.cve
WHERE isfinite(e.epss) AND isfinite(e.percentile)
  AND $day BETWEEN c.first_seen AND c.first_seen + to_days($window)
"""


POOL_QUERY = """
SELECT c.* FROM cve c
WHERE c.first_seen <= $day AND c.first_seen > $day - to_days($days)
  AND NOT EXISTS (SELECT 1 FROM kev k WHERE k.cve_id = c.cve_id AND k.first_seen <= $day)
ORDER BY c.cve_id
"""

EPSS_AS_OF_QUERY = """
SELECT * FROM epss
WHERE cve_id IN (SELECT unnest($ids::VARCHAR[])) AND first_seen <= $day
QUALIFY row_number() OVER (PARTITION BY cve_id ORDER BY first_seen DESC) = 1
ORDER BY cve_id
"""

# Inclusive [start, end] births for F7 series; callers pass end = as_of so no future rows leak.
CVE_BIRTHS_QUERY = """
SELECT cve_id, first_seen, vendors, products, cwes
FROM cve
WHERE first_seen >= $start AND first_seen <= $end
ORDER BY first_seen, cve_id
"""


# today's NVD CVSS, else the CNA's own score: for the CVSS baseline only, never a feature
CVSS_AS_OF_QUERY = """
SELECT c.cve_id, coalesce(n.cvss_score, c.cvss_score) AS cvss_score,
       CASE WHEN n.cvss_score IS NULL THEN 'CVE.org' ELSE 'NVD' END AS source,
       coalesce(n.first_seen, c.first_seen) AS first_seen
FROM cve c LEFT JOIN nvd_cvss n ON n.cve_id = c.cve_id AND n.first_seen <= $day
WHERE c.cve_id IN (SELECT unnest($ids::VARCHAR[])) AND c.first_seen <= $day
ORDER BY c.cve_id
"""


ADVISORY_REDATED_QUERY = """
WITH a AS (
  SELECT k.cve_id,
         bool_and(v.published < k.first_seen AND k.first_seen <= v.first_seen) AS redated
  FROM kev k JOIN (SELECT unnest(cve_ids) AS cve_id, published, first_seen FROM advisory) v
    ON v.cve_id = k.cve_id
  GROUP BY k.cve_id
)
SELECT avg(redated::INTEGER) FROM a
"""

KEV_VENDOR_MATCH_QUERY = """
WITH k AS (SELECT DISTINCT norm(vendor) AS nv FROM kev WHERE norm(vendor) <> ''),
c AS (SELECT DISTINCT norm(unnest(vendors)) AS nv FROM cve)
SELECT avg((k.nv IN (SELECT nv FROM c))::INTEGER) FROM k
"""

SSVC_REDATED_QUERY = """
SELECT avg((s.first_seen >= k.first_seen)::INTEGER)
FROM kev k JOIN ssvc s ON s.cve_id = k.cve_id
"""


class Store:
    """Point-in-time store: a read on day D sees only rows first seen on or before D."""

    def __init__(self, con: duckdb.DuckDBPyConnection, keys: bool = True) -> None:
        self._con = con
        for ddl in (DDL if keys else KEYLESS_DDL).values():
            self._run(ddl)

    @classmethod
    def open(cls, path: Path | None = None) -> Self:
        """A database file (built by ingest), or in memory when `path` is None."""
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        return cls(duckdb.connect(str(path) if path else ":memory:"))

    @classmethod
    def from_snapshot(cls, snapshot_dir: Path, writable: bool = False) -> Self:
        """In-memory store loaded from the committed Parquet snapshot (offline demo/evaluation).
        Read-only by default: without key indexes, so never write to it unless `writable`."""
        store = cls(duckdb.connect(":memory:"), keys=writable)
        for table in TABLES:
            src = snapshot_dir / f"{table}.parquet"
            if not src.exists():
                raise FileNotFoundError(f"snapshot table missing: {src}")
            store._run(f"INSERT INTO {table} SELECT * FROM read_parquet(?)", [str(src)])
        return store

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def replace_cves(self, rows: Sequence[CveRecord]) -> int:
        return self._replace("cve", rows)

    def replace_kev(self, rows: Sequence[KevRecord]) -> int:
        return self._replace("kev", rows)

    def replace_pocs(self, rows: Sequence[PocRecord]) -> int:
        return self._replace("poc", rows)

    def replace_ssvc(self, rows: Sequence[SsvcRecord]) -> int:
        return self._replace("ssvc", rows)

    def replace_nvd_cvss(self, rows: Sequence[NvdCvssRecord]) -> int:
        return self._replace("nvd_cvss", rows)

    def replace_advisories(self, rows: Sequence[AdvisoryRecord]) -> int:
        return self._replace("advisory", rows)

    def add_cves(self, rows: Sequence[CveRecord]) -> AddResult:
        return self._add("cve", rows)

    def add_kev(self, rows: Sequence[KevRecord]) -> AddResult:
        return self._add("kev", rows)

    def add_pocs(self, rows: Sequence[PocRecord]) -> AddResult:
        return self._add("poc", rows)

    def add_ssvc(self, rows: Sequence[SsvcRecord]) -> AddResult:
        return self._add("ssvc", rows)

    def add_advisories(self, rows: Sequence[AdvisoryRecord]) -> AddResult:
        return self._add("advisory", rows)

    def latest_advisory_published(self, source: str) -> date | None:
        (row,) = self._run("SELECT max(published) FROM advisory WHERE source = ?", [source])
        return row[0]  # pyright: ignore[reportReturnType]

    def put_epss(self, file: EpssFile, window_days: int) -> int:
        """Load one daily EPSS file. Needs the cve table loaded first (it filters on it)."""
        params = {
            "path": file.path,
            "day": file.score_date,
            "model": file.model_version,
            "skip": file.skip_lines,
            "window": window_days,
        }
        before = self.count("epss")
        self._run(EPSS_INSERT, params)
        return self.count("epss") - before

    def last_cve_day(self) -> date | None:
        """The newest CVE publication date in the store."""
        return self._read("SELECT max(first_seen) FROM cve", None).column(0)[0].as_py()

    def kev_vendor_match_rate(self) -> float:
        """Share of distinct KEV vendors that match some CVE vendor after `norm`."""
        with self._con.cursor() as cur:
            cur.execute(POOL_MACRO)  # norm() is a temp macro, so it needs its own cursor
            rate = cur.sql(KEV_VENDOR_MATCH_QUERY).to_arrow_table().column(0)[0].as_py()
        return float(rate or 0.0)

    def epss_days(self) -> set[date]:
        rows = self._run("SELECT DISTINCT first_seen FROM epss")
        return {r[0] for r in rows}  # pyright: ignore[reportReturnType]

    def count(self, table: Table) -> int:
        (row,) = self._run(f"SELECT count(*) FROM {_checked(table)}")
        return int(row[0])  # pyright: ignore[reportArgumentType]

    def as_of(self, table: Table, day: date) -> pa.Table:
        """Rows public on `day`: first_seen ≤ day. The one point-in-time gate for every reader."""
        query = f"SELECT * FROM {_checked(table)} WHERE first_seen <= ? ORDER BY ALL"
        return self._read(query, [day])

    def as_of_for_cve(self, table: Table, cve_id: str, day: date) -> pa.Table:
        """`as_of` narrowed to the rows that mention one CVE (advisories list several)."""
        match_cve = "list_contains(cve_ids, ?)" if table == "advisory" else "cve_id = ?"
        query = (
            f"SELECT * FROM {_checked(table)} WHERE {match_cve} AND first_seen <= ? ORDER BY ALL"
        )
        return self._read(query, [cve_id, day])

    def pool(self, day: date, days: int) -> pa.Table:
        """CVEs that can be ranked on `day`: published in the `days` up to it, not in KEV on it.
        A CVE added to KEV after `day` stays: it is a future positive, not a known one."""
        return self._read(POOL_QUERY, {"day": day, "days": days})

    def model_pool(self, days: Sequence[date], pool_days: int, label_days: int) -> pa.Table:
        """One row per (day, cve_id) in each day's pool, with its `label_days` KEV label."""
        params = {"days": list(days), "pool_days": pool_days, "label_days": label_days}
        with self._con.cursor() as cur:
            cur.execute(POOL_MACRO)  # a temp macro lives on its own connection
            return cur.sql(POOL_SQL, params=params).to_arrow_table()

    def truncated(self, day: date) -> Self:
        """A new in-memory store holding only what was public on `day`."""
        cut = type(self).open()
        for table in TABLES:
            cut._con.register("cut_rows", self.as_of(table, day))
            cut._run(f"INSERT INTO {table} SELECT * FROM cut_rows")
            cut._con.unregister("cut_rows")
        return cut

    def redated_shares(self) -> dict[str, float]:
        """Share of KEV CVEs whose advisory/SSVC rows only became visible after the KEV date."""
        (adv,) = self._read(ADVISORY_REDATED_QUERY, None).column(0).to_pylist()
        (ssvc,) = self._read(SSVC_REDATED_QUERY, None).column(0).to_pylist()
        return {"advisory": adv or 0.0, "ssvc": ssvc or 0.0}

    def edited_cve_count(self, days: int) -> int:
        """CVEs whose record was edited more than `days` after publication."""
        sql = "SELECT count(*) FROM cve WHERE date_updated > first_seen + to_days($d)"
        return self._read(sql, {"d": days}).column(0)[0].as_py()

    def epss_as_of(self, cve_ids: Sequence[str], day: date) -> pa.Table:
        """Each CVE's latest EPSS row first seen on or before `day`; CVEs with none are absent."""
        params = {"ids": list(cve_ids), "day": day}
        return self._read(EPSS_AS_OF_QUERY, params)

    def cvss_as_of(self, cve_ids: Sequence[str], day: date) -> pa.Table:
        """CVSS baseline score per CVE public on `day`: NVD's, else the CNA's, else null."""
        return self._read(CVSS_AS_OF_QUERY, {"ids": list(cve_ids), "day": day})

    def kev_dates(self) -> dict[str, date]:
        """Every KEV `dateAdded`, past or future of any D. The label: only E1 reads it."""
        rows = self._run("SELECT cve_id, first_seen FROM kev")
        return {r[0]: r[1] for r in rows}  # pyright: ignore[reportReturnType]

    def cve_births(self, start: date, end: date) -> pa.Table:
        """CVEs first seen in the inclusive window `[start, end]` (F7 daily series input)."""
        return self._read(CVE_BIRTHS_QUERY, {"start": start, "end": end})

    def export_snapshot(self, snapshot_dir: Path) -> None:
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        for table in TABLES:
            dest = snapshot_dir / f"{table}.parquet"
            self._run(
                f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{dest.as_posix()}' "
                "(FORMAT parquet, COMPRESSION zstd)"
            )

    def _read(self, sql: str, params: object) -> pa.Table:
        # one cursor per read: a DuckDB connection serves one call at a time, and the API
        # reads the shared Store from FastAPI's threadpool
        with self._con.cursor() as cur:
            return cur.sql(sql, params=params).to_arrow_table()

    def _run(self, sql: str, params: object = None) -> list[tuple[object, ...]]:
        # DuckDB 2.0 refuses the next statement until the previous result is fetched
        return self._con.execute(sql, params).fetchall()

    def _replace(self, table: Table, rows: Sequence[BaseModel]) -> int:
        self._run("BEGIN")
        try:
            self._run(f"DELETE FROM {table}")
            if rows:
                src = pa.Table.from_pylist([r.model_dump() for r in rows])
                self._con.register("src", src)
                self._run(f"INSERT INTO {table} BY NAME SELECT * FROM src")
                self._con.unregister("src")
            self._run("COMMIT")
        except duckdb.Error:
            self._run("ROLLBACK")
            raise
        return len(rows)

    def _add(self, table: Table, rows: Sequence[BaseModel]) -> AddResult:
        """Insert rows whose key is new; a known key keeps its first-seen version (update mode)."""
        key = KEYS[_checked(table)]
        unique: dict[tuple[object, ...], dict[str, object]] = {}
        for r in rows:
            row = r.model_dump()
            unique.setdefault(tuple(row[k] for k in key), row)  # first occurrence wins
        if not unique:
            return AddResult(added=0, changed=0)
        columns = list(next(iter(unique.values())))
        differs = " OR ".join(f"s.{c} IS DISTINCT FROM t.{c}" for c in columns if c not in key)
        using = ", ".join(key)
        self._con.register("src", pa.Table.from_pylist(list(unique.values())))
        self._run("BEGIN")
        try:
            (row,) = self._run(
                f"SELECT count(*) FROM src s JOIN {table} t USING ({using}) WHERE {differs}"
            )
            before = self.count(table)
            self._run(
                f"INSERT INTO {table} BY NAME "
                f"SELECT s.* FROM src s ANTI JOIN {table} t USING ({using})"
            )
            added = self.count(table) - before
            self._run("COMMIT")
        except duckdb.Error as e:
            self._run("ROLLBACK")
            raise StoreError(f"add to {table} rolled back: {e}") from e
        finally:
            self._con.unregister("src")
        return AddResult(added=added, changed=int(row[0]))  # pyright: ignore[reportArgumentType]


def _checked(table: Table) -> Table:
    # table names go into SQL text, so only the known ones pass
    if table not in TABLES:
        raise ValueError(f"unknown table: {table}")
    return table
