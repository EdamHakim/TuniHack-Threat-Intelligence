"""Rows the store accepts. Every row carries `first_seen`: the day it became public (AGENTS.md)."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, FiniteFloat

Table = Literal["cve", "kev", "epss", "poc", "ssvc", "nvd_cvss", "advisory"]
TABLES: tuple[Table, ...] = ("cve", "kev", "epss", "poc", "ssvc", "nvd_cvss", "advisory")
# primary key per table: the identity update mode uses to tell a new row from a known one
KEYS: dict[Table, tuple[str, ...]] = {
    "cve": ("cve_id",),
    "kev": ("cve_id",),
    "epss": ("cve_id", "first_seen"),
    "poc": ("cve_id", "url"),
    "ssvc": ("cve_id",),
    "nvd_cvss": ("cve_id",),
    "advisory": ("advisory_id",),
}


@dataclass(frozen=True, slots=True)
class AddResult:
    """What an add-only load did: rows inserted, and known rows whose source content changed
    (kept as first seen, only counted; AGENTS.md: report how many records changed)."""

    added: int
    changed: int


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


class PocRecord(BaseModel):
    """A public proof-of-concept repo from the PoC-in-GitHub index. Metadata only: no code, no
    stars (today's count grows after exploitation news, AGENTS.md). `first_seen` = `created_at`."""

    model_config = ConfigDict(frozen=True)

    cve_id: str
    first_seen: date
    url: str
    fork: bool


class SsvcRecord(BaseModel):
    """CISA Vulnrichment SSVC decision points. Never `Exploitation`: it is partly derived from KEV
    (AGENTS.md). `first_seen` = the assessment timestamp; a re-assessment moves it later."""

    model_config = ConfigDict(frozen=True)

    cve_id: str
    first_seen: date
    automatable: str | None
    technical_impact: str | None


class NvdCvssRecord(BaseModel):
    """Today's NVD CVSS, for the CVSS baseline only: NVD added it weeks after publication, so it
    is never a feature (AGENTS.md). `first_seen` = the CVE's NVD publication date."""

    model_config = ConfigDict(frozen=True)

    cve_id: str
    first_seen: date
    cvss_score: FiniteFloat
    cvss_version: str


class AdvisoryRecord(BaseModel):
    """A national CERT advisory (CERT-FR or ANCS/tunCERT), for threat stories. Title stays in its
    original language. No solution text: remediation is out of the TI track (AGENTS.md).
    `first_seen` = the latest revision date, since the CVE list may have grown in revisions."""

    model_config = ConfigDict(frozen=True)

    advisory_id: str
    first_seen: date
    published: date
    source: str
    title: str
    url: str
    cve_ids: list[str]
