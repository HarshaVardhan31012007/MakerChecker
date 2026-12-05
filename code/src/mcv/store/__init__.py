"""mcv.store: SQLite store, append-only tables and the HMAC audit chain.

The app service is the only caller. The store imports nothing from mcv.app, mcv.api, mcv.web or
mcv.cli, never reads the clock (callers pass `at`) and never reads keys (callers pass `audit_key`).
"""

from .audit import AUDIT_ACTIONS, VerifyReport
from .db import REFUSAL_MESSAGES, Conflict, NotFound, Refused, StoreError, StoreUnavailable
from .store import Store

__all__ = [
    "Store", "VerifyReport", "AUDIT_ACTIONS", "REFUSAL_MESSAGES",
    "StoreError", "Refused", "Conflict", "StoreUnavailable", "NotFound",
]
