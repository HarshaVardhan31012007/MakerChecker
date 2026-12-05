"""SQLite plumbing for mcv.store: connections, write transactions, and error translation.

Nothing outside mcv.store sees a raw sqlite3 error: every failure becomes a StoreError.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

__all__ = [
    "StoreError", "Refused", "Conflict", "StoreUnavailable", "NotFound",
    "REFUSAL_MESSAGES", "connect", "write_tx", "translate", "SCHEMA_PATH",
]

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Stable refusal codes (the exact trigger text) and what a person should be told.
# The app maps every code to HTTP 403 / CLI exit 3. Add-only.
REFUSAL_MESSAGES: dict[str, str] = {
    "refused: unknown result": "There is no such result.",
    "refused: unapproved result": "This result was made under an unapproved ruleset; it is a preview and takes no decisions.",
    "refused: superseded result": "A newer result exists for this case; review it again.",
    "refused: case not pending": "This case has already been decided.",
    "refused: no submission": "This result has no Maker submission, so separation of duty cannot be checked.",
    "refused: approve incomplete": "Validation was incomplete; it can only be investigated or re-run.",
    "refused: exception needs note": "Approving a case with an exception needs a written note.",
    "refused: agent cannot decide": "Agents never record decisions.",
    "refused: admin cannot decide": "Admins do not decide cases.",
    "refused: staff id mismatch": "The staff ID does not belong to this Checker.",
    "refused: separation of duty": "You requested, approved or submitted this case, so you cannot check it.",
    "refused: duplicate decision": "This staff ID has already decided this result.",
    "refused: audit link": "A decision must be tied to its own audit entry.",
    "refused: actor mismatch": "The signed-in person is not the person named in the request.",
    "refused: preview cannot be latest": "A preview result can never become a case's current result.",
    "refused: result for another case": "That result belongs to another case.",
    "refused: new case must be pending": "A new case starts as PENDING.",
    "refused: new result must be pending": "A new result needs a new review.",
    "refused: case already decided": "A decided case changes only with a new result.",
    "refused: not enough approvals": "Not enough different Checkers have approved this result.",
    "refused: investigate decision exists": "A Checker chose Investigate; the case cannot be approved.",
    "refused: result already reviewed": "A result that already has decisions cannot become the current result again.",
    "refused: no investigate decision": "No Checker chose Investigate for this result.",
    "refused: case columns fixed": "A case's request and customer never change.",
    "refused: customer mismatch": "This result names a different customer than the case.",
    "refused: delete not allowed": "Records are never deleted.",
    "refused: submitter not an operator": "Only an Operator (a person) can submit a case.",
    "refused: submission mismatch": "The result is for a different request than the submission.",
    "refused: second approval waived": "The request needs a second approval; the result asks for fewer Checkers.",
    "refused: unknown ruleset": "That ruleset was never approved.",
    "refused: ruleset not active": "Only the active ruleset gives live results; anything else is a preview.",
    "refused: preview needs proposal": "A preview run must name its proposal.",
    "refused: baseline exists": "A different baseline ruleset is already imported.",
    "refused: ruleset differs from proposal": "The ruleset does not match the proposal that was reviewed.",
    "refused: stale proposal": "The active ruleset changed since this proposal was made; propose again.",
    "refused: approval record": "The baseline needs an approval record signed by at least two people.",
    "refused: proposal not approved": "A proposal's ruleset is stored only after its approval (or auto-publication).",
    "refused: nothing to revert": "There is no earlier human-approved ruleset to return to.",
    "refused: revert needs admin": "Only an Admin can revert the ruleset.",
    "refused: activation reason": "That ruleset cannot be activated for this reason.",
    "refused: case exists": "That case already exists; it changes only through a new result.",
    "refused: proposal exists": "A proposal with that ID already exists.",
    "refused: proposal state": "A proposal's state only moves forward.",
    "refused: proposal columns fixed": "A proposal's content never changes.",
    "refused: new proposal must be proposed": "A new proposal starts as PROPOSED.",
    "refused: author type mismatch": "The author type does not match the account.",
    "refused: self review": "The author of a rule change cannot review it.",
    "refused: reviewer required": "Approving or rejecting a proposal needs a reviewer.",
    "refused: reviewer fixed": "A proposal's reviewer never changes.",
    "refused: reviewer not admin": "Only an Admin can approve a rule change.",
    "refused: agent cannot approve": "Agents never approve rule changes.",
    "refused: auto-publish has no reviewer": "An automatic publication has no reviewer; a reviewed change is APPROVED.",
    "refused: submission frozen": "A submission cannot change once a run has used it.",
    "refused: agent proposal cannot auto-publish": "Proposals from agents never publish by themselves.",
    "refused: looser change cannot auto-publish": "Only stricter changes publish by themselves.",
    "refused: replay after decision": "The replay of a decided proposal never changes.",
    "refused: decided_at without a state change": "decided_at changes only with the state.",
    "refused: audit seq": "Audit entries are numbered 1, 2, 3, ... with no gaps.",
    "refused: audit prev": "An audit entry must link to the one before it.",
    "refused: audit actor": "The actor type does not match the account.",
    "refused: unknown reference": "A referenced record does not exist.",
    "refused: invalid value": "A value is outside its allowed set.",
    "refused: missing value": "A required value is missing.",
    "refused: constraint": "The database refused the change.",
}


class StoreError(Exception):
    """Any failure inside mcv.store."""


class Refused(StoreError):
    """The database (or the store) refused an action. `code` is stable; map it to 403 / exit 3."""

    def __init__(self, code: str, detail: str | None = None):
        self.code = code
        self.message = REFUSAL_MESSAGES.get(code, code)
        self.detail = detail
        self.audit_seq: int | None = None  # set when the refusal was logged as ACTION_REFUSED
        super().__init__(f"{code}: {self.message}" + (f" ({detail})" if detail else ""))


class Conflict(StoreError):
    """The same key arrived with different content (idempotency clash)."""


class StoreUnavailable(StoreError):
    """The database is locked, full or unreadable. Nothing was half-written."""


class NotFound(StoreError):
    """The requested record does not exist."""


def connect(db_path: Path | str) -> sqlite3.Connection:
    """Open a connection with the store's pragmas. Transactions are explicit (isolation_level=None)."""
    try:
        conn = sqlite3.connect(str(db_path), isolation_level=None, timeout=5.0)
    except sqlite3.Error as exc:
        raise translate(exc) from exc
    try:
        conn.row_factory = sqlite3.Row
        mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() != "wal":
            raise StoreUnavailable(f"cannot switch the database to WAL (mode is {mode})")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("PRAGMA busy_timeout=5000")
        # REPLACE conflict resolution then fires DELETE triggers too (defence beside the insert guards).
        conn.execute("PRAGMA recursive_triggers=ON")
        return conn
    except sqlite3.Error as exc:
        conn.close()
        raise translate(exc) from exc
    except BaseException:
        conn.close()
        raise


@contextmanager
def write_tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE … COMMIT; any exception rolls everything back and is re-raised."""
    try:
        conn.execute("BEGIN IMMEDIATE")
    except sqlite3.Error as exc:
        raise translate(exc) from exc
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException as exc:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass  # the transaction is already gone (e.g. COMMIT failed and SQLite rolled back)
        if isinstance(exc, sqlite3.Error):
            raise translate(exc) from exc
        raise


def translate(exc: sqlite3.Error) -> StoreError:
    """Turn a sqlite3 error into the store's own error, keeping trigger codes stable."""
    msg = str(exc)
    if isinstance(exc, sqlite3.IntegrityError):
        if msg.startswith(("append-only: ", "refused: ")):
            return Refused(msg)
        if msg.startswith("UNIQUE constraint failed: decisions.result_hash"):
            return Refused("refused: duplicate decision")
        if msg.startswith("UNIQUE constraint failed"):
            return Conflict(msg)
        if msg.startswith("FOREIGN KEY"):
            return Refused("refused: unknown reference", msg)
        if msg.startswith("CHECK constraint failed"):
            return Refused("refused: invalid value", msg)
        if msg.startswith("NOT NULL constraint failed"):
            return Refused("refused: missing value", msg)
        return Refused("refused: constraint", msg)
    low = msg.lower()
    if isinstance(exc, sqlite3.OperationalError) and any(
            w in low for w in ("locked", "busy", "disk", "full", "readonly", "unable to open", "i/o")):
        return StoreUnavailable(msg)
    return StoreError(msg)
