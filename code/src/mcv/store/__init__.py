"""mcv.store: the application's SQLite stores.

Two stores live here side by side:

- `ledger` (exported as `Store`, with `Ledger`, `IntegrityError`, `plain`, `canonical`, `digest`):
  the generic records + audit ledger the current app service uses. Unchanged.
- `store` (`mcv.store.store.Store`): the store from the store spec. It has typed tables, append-only
  and guard triggers (separation of duty, notes, previews, rule lifecycle), the HMAC audit chain with a
  head file, and verify. It imports nothing from mcv.app/api/web/cli and never reads the clock;
  callers pass `at` and `audit_key`.
"""

from .audit import AUDIT_ACTIONS, VerifyReport
from .db import REFUSAL_MESSAGES, Conflict, NotFound, Refused, StoreError, StoreUnavailable
from .ledger import IntegrityError, Ledger, Store, canonical, digest, plain, utc_now

__all__ = [
    # ledger (current app service)
    "Store", "Ledger", "IntegrityError", "plain", "canonical", "digest", "utc_now",
    # spec store (mcv.store.store.Store)
    "VerifyReport", "AUDIT_ACTIONS", "REFUSAL_MESSAGES",
    "StoreError", "Refused", "Conflict", "StoreUnavailable", "NotFound",
]
