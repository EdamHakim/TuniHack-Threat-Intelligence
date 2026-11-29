"""The only module that talks to the database (DESIGN §3, decision 12)."""

from tunihack_ti.store.briefs import read_brief, write_brief
from tunihack_ti.store.db import Store
from tunihack_ti.store.exceptions import StoreError
from tunihack_ti.store.scores import SCORES_SCHEMA, read_scores, scored_days, write_scores

__all__ = [
    "SCORES_SCHEMA",
    "Store",
    "StoreError",
    "read_brief",
    "read_scores",
    "scored_days",
    "write_brief",
    "write_scores",
]
