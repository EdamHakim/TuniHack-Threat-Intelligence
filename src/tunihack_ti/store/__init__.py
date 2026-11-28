"""The only module that talks to the database (DESIGN §3, decision 12)."""

from tunihack_ti.store.db import Store
from tunihack_ti.store.exceptions import StoreError

__all__ = ["Store", "StoreError"]
