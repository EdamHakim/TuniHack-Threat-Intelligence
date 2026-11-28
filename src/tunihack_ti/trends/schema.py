"""Types for F7 emerging-trend alarms."""

from dataclasses import dataclass
from datetime import date
from typing import Literal


@dataclass(frozen=True, slots=True)
class DailySeries:
    """Daily birth counts for one family or CWE key."""

    key: str
    kind: Literal["family", "cwe"]
    counts: dict[date, int]  # missing days mean 0
