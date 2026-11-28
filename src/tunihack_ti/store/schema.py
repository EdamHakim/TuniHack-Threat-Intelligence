"""Rows the store accepts. Every row carries `first_seen`: the day it became public (AGENTS.md)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, FiniteFloat

Table = Literal["cve", "kev", "epss"]
TABLES: tuple[Table, ...] = ("cve", "kev", "epss")


class CveRecord(BaseModel):
    """CNA container of a cvelistV5 record, as published. `first_seen` = `datePublished`."""

    model_config = ConfigDict(frozen=True)

    cve_id: str
    first_seen: date
    # last CNA edit; the record may differ from what was public on first_seen (AGENTS.md)
    date_updated: date | None
    assigner: str | None
    vendors: list[str]
    products: list[str]
    cwes: list[str]
    cvss_score: FiniteFloat | None
    cvss_version: str | None
    description: str | None


class KevRecord(BaseModel):
    """CISA KEV entry. The label, never a feature. `first_seen` = `dateAdded`."""

    model_config = ConfigDict(frozen=True)

    cve_id: str
    first_seen: date
    vendor: str
    product: str
    ransomware: str


class EpssFile(BaseModel):
    """One daily FIRST EPSS file. Its rows get `first_seen` = `score_date`."""

    model_config = ConfigDict(frozen=True)

    path: str
    score_date: date
    model_version: str | None
    skip_lines: int  # leading "#model_version:..." comment lines before the CSV header
