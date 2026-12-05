"""The store's small interface. The app service (mcv.app) is its only caller.

Rules kept here:
- Every write runs in one BEGIN IMMEDIATE transaction and appends its audit_log row in that same
  transaction. The head file is written after COMMIT.
- The store never reads the clock: every write takes `at` (ISO 8601 UTC, ending in Z).
- The HMAC key comes in as bytes; the store never reads keys or environment variables.
- A refusal that reaches the database is raised as Refused(code) and logged as ACTION_REFUSED
  in its own transaction, so the attempt is on record even though the action was rolled back.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import audit
from .audit import VerifyReport
from .db import Conflict, NotFound, Refused, StoreError, SCHEMA_PATH, connect, translate, write_tx

__all__ = ["Store", "VerifyReport"]

SCHEMA_VERSION = 1
MIN_KEY_BYTES = 32

_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z")
_FIELD_ACTIONS = ("UPDATE", "ADD", "DELETE")
_PROPOSAL_STATES = ("PROPOSED", "APPROVED", "REJECTED", "AUTO_PUBLISHED", "REVERTED")
_STATE_AUDIT = {
    "PROPOSED": "RULE_PROPOSED",  # never reached: the state trigger refuses moving back to PROPOSED
    "APPROVED": "RULE_APPROVED",
    "REJECTED": "RULE_REJECTED",
    "AUTO_PUBLISHED": "RULE_AUTO_PUBLISHED",
    "REVERTED": "RULE_REVERTED",
}
_USER_IDENTITY = ("user_id", "username", "staff_id", "role", "actor_type")
_SUBMISSION_KEYS = ("request_id", "customer_id", "submitted_by", "requestor_staff_id", "approver_staff_id",
                    "snapshot_hash")


# ---------------------------------------------------------------------------- small helpers

def _check_at(at: Any) -> str:
    if not isinstance(at, str) or not _AT.fullmatch(at):
        raise ValueError(f"`at` must be an ISO 8601 UTC timestamp ending in Z, got {at!r}")
    return at


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _raw(value: Any, name: str) -> str | None:
    """Raw values stay text exactly as given; numbers would lose leading zeros, so they are refused."""
    if value is None or isinstance(value, str):
        return value
    raise ValueError(f"{name} must be a string or None, got {type(value).__name__}")


def _flag(value: Any, name: str) -> int:
    if isinstance(value, bool) or (isinstance(value, int) and value in (0, 1)):
        return int(value)
    if isinstance(value, str) and value in ("0", "1"):
        return int(value)
    raise ValueError(f"{name} must be 0 or 1, got {value!r}")


def _actor(actor: Mapping[str, Any] | None) -> tuple[str | None, str]:
    """(actor_id, actor_type) for the audit row; None means the system."""
    if actor is None:
        return None, "system"
    if not isinstance(actor, Mapping):
        raise ValueError("actor must be a mapping or None")
    uid = actor.get("user_id", actor.get("user"))
    typ = actor.get("actor_type") or ("person" if uid else "system")
    if typ == "system":
        if uid:
            raise ValueError("a system actor has no user_id")
        return None, "system"
    if typ not in ("person", "agent"):
        raise ValueError(f"unknown actor_type {typ!r}")
    return _text(uid, "actor.user_id"), typ


def _ruleset_parts(ruleset: Any) -> tuple[str, str, str, str]:
    """(ruleset_hash, ruleset_version, schema_version, canonical_json) of a ruleset mapping."""
    if not isinstance(ruleset, Mapping) or not ruleset:
        raise ValueError("ruleset must be a non-empty mapping")
    ruleset = dict(ruleset)
    for key in ("ruleset_version", "schema_version"):
        if ruleset.get(key) in (None, ""):
            raise ValueError(f"ruleset has no {key}")
    return (audit.sha256_of(ruleset), str(ruleset["ruleset_version"]), str(ruleset["schema_version"]),
            audit.canonical_text(ruleset))


def _row(row: sqlite3.Row | None) -> dict | None:
    return None if row is None else dict(row)


class _Tx:
    """What a write transaction produced that matters after COMMIT."""

    __slots__ = ("head",)

    def __init__(self) -> None:
        self.head: tuple[int, str] | None = None


# ---------------------------------------------------------------------------- the store

class Store:
    def __init__(self, db_path: Path, audit_key: bytes, head_path: Path):
        if not isinstance(audit_key, (bytes, bytearray)) or len(audit_key) < MIN_KEY_BYTES:
            raise ValueError(f"audit_key must be at least {MIN_KEY_BYTES} bytes")
        self.db_path = Path(db_path)
        self.head_path = Path(head_path)
        self._key = bytes(audit_key)
        self._key_id = audit.key_id(self._key)
        self.last_head_error: str | None = None

    # -- plumbing -----------------------------------------------------------------------

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = connect(self.db_path)
        try:
            yield conn
        except sqlite3.Error as exc:
            raise translate(exc) from exc
        finally:
            conn.close()

    def _write(self, body: Callable[[sqlite3.Connection, _Tx], Any], *, actor: Mapping | None,
               attempted: str, obj: str, at: str) -> Any:
        """Run `body` in one write transaction; log a refusal; move the head file after COMMIT."""
        _check_at(at)
        tx = _Tx()
        try:
            with self._connect() as conn, write_tx(conn):
                result = body(conn, tx)
        except Refused as refused:
            self._log_refusal(refused, actor, attempted, obj, at)
            raise
        self._move_head(tx)
        return result

    def _move_head(self, tx: _Tx) -> None:
        if tx.head is None:
            return
        try:
            audit.write_head(self.head_path, tx.head[0], tx.head[1], self._key_id)
            self.last_head_error = None
        except OSError as exc:
            # The transaction is committed; a head that lags is reported by verify() only if the tail
            # later disappears. Keep the reason for /health instead of failing a committed action.
            self.last_head_error = f"{exc.__class__.__name__}: {exc}"

    def _log_refusal(self, refused: Refused, actor: Mapping | None, attempted: str, obj: str, at: str) -> None:
        details = {"code": refused.code, "attempted": attempted, "layer": "store"}
        attempts: list[tuple[Mapping | None, dict]] = [(actor, details)]
        if actor is not None:  # the actor itself may be what was refused; then log as the system
            claimed = actor.get("user_id", actor.get("user")) if isinstance(actor, Mapping) else None
            attempts.append((None, {**details, "claimed_actor": claimed}))
        for who, info in attempts:
            tx = _Tx()
            try:
                with self._connect() as conn, write_tx(conn):
                    refused.audit_seq = self._append(conn, tx, who, "ACTION_REFUSED", obj, info, at)
            except (StoreError, ValueError):
                continue
            self._move_head(tx)
            return

    def _append(self, conn: sqlite3.Connection, tx: _Tx, actor: Mapping | None, action: str, obj: str,
                details: Mapping[str, Any], at: str) -> int:
        """Append one chained audit row inside the caller's transaction; returns its seq."""
        if action not in audit.AUDIT_ACTIONS:
            raise ValueError(f"unknown audit action {action!r}")
        _text(obj, "audit object")
        _check_at(at)
        if not isinstance(details, Mapping):
            raise ValueError("audit details must be a mapping")
        actor_id, actor_type = _actor(actor)
        last = conn.execute("SELECT seq, entry FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
        seq, prev = (last["seq"] + 1, last["entry"]) if last else (1, audit.GENESIS)
        rec = audit.record(seq, at, actor_id, actor_type, action, obj, audit.details_hash(dict(details)))
        entry = audit.compute_entry(self._key, prev, rec)
        conn.execute(
            "INSERT INTO audit_log (seq, at, actor_id, actor_type, action, object, details_hash, prev, entry) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (seq, at, actor_id, actor_type, action, obj, rec["details_hash"], prev, entry))
        tx.head = (seq, entry)
        return seq

    @staticmethod
    def _active_hash(conn: sqlite3.Connection) -> str | None:
        row = conn.execute("SELECT ruleset_hash FROM ruleset_activations "
                           "ORDER BY activation_id DESC LIMIT 1").fetchone()
        return row["ruleset_hash"] if row else None

    def _restrict_files(self) -> None:
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(self.db_path) + suffix)
            try:
                os.chmod(path, 0o600)
            except FileNotFoundError:
                pass

    # -- schema --------------------------------------------------------------------------

    def migrate(self) -> None:
        """Create tables, triggers and indexes. Idempotent; safe on every start."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        script = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._connect() as conn:
            try:
                conn.executescript("BEGIN IMMEDIATE;\n" + script + "\nPRAGMA user_version = 1;\nCOMMIT;\n")
            except sqlite3.Error:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
        self._restrict_files()

    # -- users ---------------------------------------------------------------------------

    def seed_users(self, users: list[dict], at: str) -> None:
        """First start: add the seeded accounts. Re-seeding the same accounts is a no-op.

        Accounts are compared by identity (id, username, staff ID, role, type), not password hash,
        because a salted hash differs on every start.
        """
        rows = []
        for u in users:
            row = {k: u.get(k) for k in _USER_IDENTITY}
            row["actor_type"] = row["actor_type"] or "person"
            for k in ("user_id", "username", "staff_id", "role"):
                _text(row[k], f"user.{k}")
            row["password_hash"] = _text(u.get("password_hash"), "user.password_hash")
            rows.append(row)

        def body(conn, tx):
            added = []
            for row in rows:
                existing = conn.execute("SELECT * FROM users WHERE user_id = ? OR username = ? OR staff_id = ?",
                                        (row["user_id"], row["username"], row["staff_id"])).fetchall()
                if existing:
                    if len(existing) == 1 and all(existing[0][k] == row[k] for k in _USER_IDENTITY):
                        continue
                    raise Conflict(f"user {row['user_id']} differs from the account already seeded")
                conn.execute("INSERT INTO users (user_id, username, staff_id, role, actor_type, password_hash, "
                             "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (row["user_id"], row["username"], row["staff_id"], row["role"], row["actor_type"],
                              row["password_hash"], at))
                added.append({k: row[k] for k in _USER_IDENTITY})
            if added:
                self._append(conn, tx, None, "USERS_SEEDED", "users", {"users": added}, at)

        self._write(body, actor=None, attempted="USERS_SEEDED", obj="users", at=at)

    def get_user(self, *, user_id: str | None = None, username: str | None = None) -> dict | None:
        if (user_id is None) == (username is None):
            raise ValueError("give exactly one of user_id or username")
        with self._connect() as conn:
            if user_id is not None:
                row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            else:
                row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return _row(row)

    # -- Maker intake ----------------------------------------------------------------------

    def save_submission(self, sub: dict, fields: list[dict], actor: dict, at: str) -> tuple[dict, bool]:
        """Idempotent on submission_id: same content returns (existing, False); different raises Conflict."""
        actor_id, _ = _actor(actor)
        row = {
            "submission_id": _text(sub.get("submission_id"), "submission_id"),
            "request_id": _text(sub.get("request_id"), "request_id"),
            "customer_id": _text(sub.get("customer_id"), "customer_id"),
            "submitted_by": _text(sub.get("submitted_by") or actor_id, "submitted_by"),
            "requestor_staff_id": _text(sub.get("requestor_staff_id"), "requestor_staff_id"),
            "approver_staff_id": _text(sub.get("approver_staff_id"), "approver_staff_id"),
        }
        lines = [self._snapshot_line(f) for f in fields or []]
        if not lines:
            raise ValueError("a submission needs at least one field record")
        if len({ln["line_id"] for ln in lines}) != len(lines):
            raise ValueError("duplicate line_id in submission")
        lines.sort(key=lambda ln: ln["line_id"])
        row["snapshot_hash"] = audit.sha256_of(lines)
        if sub.get("snapshot_hash") not in (None, row["snapshot_hash"]):
            raise ValueError("snapshot_hash does not match the field records")

        def body(conn, tx):
            if actor_id != row["submitted_by"]:
                raise Refused("refused: actor mismatch")
            old = conn.execute("SELECT * FROM submissions WHERE submission_id = ?",
                               (row["submission_id"],)).fetchone()
            if old is not None:
                if any(old[k] != row[k] for k in _SUBMISSION_KEYS):
                    raise Conflict(f"submission {row['submission_id']} already exists with different content")
                return self._submission(conn, row["submission_id"]), False
            conn.execute("INSERT INTO submissions (submission_id, request_id, customer_id, submitted_by, "
                         "requestor_staff_id, approver_staff_id, snapshot_hash, created_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (row["submission_id"], row["request_id"], row["customer_id"], row["submitted_by"],
                          row["requestor_staff_id"], row["approver_staff_id"], row["snapshot_hash"], at))
            conn.executemany("INSERT INTO snapshot_fields (submission_id, line_id, field, action, old_value_raw, "
                             "new_value_raw, evidence_required, second_approval, source_row) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             [(row["submission_id"], ln["line_id"], ln["field"], ln["action"], ln["old_value_raw"],
                               ln["new_value_raw"], ln["evidence_required"], ln["second_approval"],
                               ln["source_row"]) for ln in lines])
            self._append(conn, tx, actor, "SUBMITTED", row["request_id"],
                         {"submission_id": row["submission_id"], "snapshot_hash": row["snapshot_hash"],
                          "lines": len(lines)}, at)
            return self._submission(conn, row["submission_id"]), True

        return self._write(body, actor=actor, attempted="SUBMITTED", obj=row["request_id"], at=at)

    @staticmethod
    def _snapshot_line(f: Mapping[str, Any]) -> dict:
        if not isinstance(f, Mapping):
            raise ValueError("each field record must be a mapping")
        line_id = f.get("line_id")
        if isinstance(line_id, int) and not isinstance(line_id, bool):
            line_id = str(line_id)
        action = f.get("action")
        if action not in _FIELD_ACTIONS:
            raise ValueError(f"field action must be one of {_FIELD_ACTIONS}, got {action!r}")
        return {
            "line_id": _text(line_id, "line_id"),
            "field": _text(f.get("field"), "field"),
            "action": action,
            "old_value_raw": _raw(f.get("old_value_raw"), "old_value_raw"),
            "new_value_raw": _raw(f.get("new_value_raw"), "new_value_raw"),
            "evidence_required": _flag(f.get("evidence_required"), "evidence_required"),
            "second_approval": _flag(f.get("second_approval"), "second_approval"),
            "source_row": _text(f.get("source_row"), "source_row"),
        }

    @staticmethod
    def _submission(conn: sqlite3.Connection, submission_id: str) -> dict:
        sub = dict(conn.execute("SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)).fetchone())
        sub["fields"] = [dict(r) for r in conn.execute(
            "SELECT * FROM snapshot_fields WHERE submission_id = ? ORDER BY line_id", (submission_id,))]
        return sub

    # -- rulesets ---------------------------------------------------------------------------

    def import_baseline(self, ruleset: dict, approval_record: dict, actor: dict | None, at: str) -> None:
        """First start: store the baseline with its two-person approval record and activate it."""
        rh, version, schema_version, canon = _ruleset_parts(ruleset)
        approvers = approval_record.get("approvers") if isinstance(approval_record, Mapping) else None
        if not isinstance(approvers, list) or len(approvers) < 2:
            raise ValueError("the baseline needs its approval record with at least two approvers")
        actor_id, _ = _actor(actor)

        def body(conn, tx):
            old = conn.execute("SELECT ruleset_hash FROM rulesets WHERE proposal_id IS NULL").fetchone()
            if old is not None:
                if old["ruleset_hash"] == rh:
                    return
                raise Refused("refused: baseline exists")
            conn.execute("INSERT INTO rulesets (ruleset_hash, ruleset_version, schema_version, canonical_json, "
                         "proposal_id, approved_by, approval_record, created_at) "
                         "VALUES (?, ?, ?, ?, NULL, NULL, ?, ?)",
                         (rh, version, schema_version, canon, audit.canonical_text(dict(approval_record)), at))
            conn.execute("INSERT INTO ruleset_activations (ruleset_hash, reason, actor_id, at) "
                         "VALUES (?, 'BASELINE_IMPORT', ?, ?)", (rh, actor_id, at))
            self._append(conn, tx, actor, "RULESET_IMPORTED", rh,
                         {"ruleset_version": version, "approval_record_hash": audit.sha256_of(dict(approval_record))},
                         at)

        self._write(body, actor=actor, attempted="RULESET_IMPORTED", obj=rh, at=at)

    def publish_ruleset(self, ruleset: dict, proposal_id: str | None, approved_by: str | None, reason: str,
                        actor: dict, at: str) -> None:
        """Activate a proposal's ruleset: APPROVED by a second person, or AUTO_PUBLISHED (stricter only).

        Also moves the proposal from PROPOSED to the matching state in the same transaction, so a crash
        never leaves an approved proposal unpublished. A proposal already moved by set_proposal_state
        to the same state (and reviewer) is accepted.
        """
        if reason not in ("APPROVED", "AUTO_PUBLISHED"):
            raise ValueError("publish reason must be APPROVED or AUTO_PUBLISHED")
        _text(proposal_id, "proposal_id")
        if reason == "APPROVED":
            _text(approved_by, "approved_by")
        elif approved_by is not None:
            raise ValueError("an auto-published ruleset has no approver")
        rh, version, schema_version, canon = _ruleset_parts(ruleset)
        actor_id, _ = _actor(actor)

        def body(conn, tx):
            if approved_by is not None and actor_id != approved_by:
                raise Refused("refused: actor mismatch")
            p = conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
            if p is None:
                raise NotFound(f"no proposal {proposal_id}")
            if p["proposed_ruleset_hash"] != rh:
                raise Refused("refused: ruleset differs from proposal")
            if p["base_ruleset_hash"] != self._active_hash(conn):
                raise Refused("refused: stale proposal")
            if p["state"] == "PROPOSED":
                conn.execute("UPDATE proposals SET state = ?, reviewer_id = ?, decided_at = ? WHERE proposal_id = ?",
                             (reason, approved_by, at, proposal_id))
            elif not (p["state"] == reason and p["reviewer_id"] == approved_by):
                raise Refused("refused: proposal state")
            if conn.execute("SELECT 1 FROM rulesets WHERE ruleset_hash = ?", (rh,)).fetchone() is None:
                conn.execute("INSERT INTO rulesets (ruleset_hash, ruleset_version, schema_version, canonical_json, "
                             "proposal_id, approved_by, approval_record, created_at) "
                             "VALUES (?, ?, ?, ?, ?, ?, NULL, ?)",
                             (rh, version, schema_version, canon, proposal_id, approved_by, at))
            conn.execute("INSERT INTO ruleset_activations (ruleset_hash, reason, actor_id, at) VALUES (?, ?, ?, ?)",
                         (rh, reason, actor_id, at))
            self._append(conn, tx, actor, _STATE_AUDIT[reason], proposal_id,
                         {"ruleset_hash": rh, "ruleset_version": version, "reason": reason,
                          "approved_by": approved_by}, at)

        self._write(body, actor=actor, attempted=_STATE_AUDIT[reason], obj=proposal_id, at=at)

    def revert_ruleset(self, actor: dict, at: str) -> str:
        """Reactivate the last human-approved ruleset (or the baseline); returns its hash.

        The ruleset being left has its proposal marked REVERTED, and REVERTED proposals are never a
        target, so repeated reverts walk back in time instead of bouncing between two rulesets.
        """
        actor_id, _ = _actor(actor)

        def body(conn, tx):
            current = self._active_hash(conn)
            if current is None:
                raise NotFound("no active ruleset")
            target = None
            for row in conn.execute(
                    "SELECT a.ruleset_hash, r.proposal_id, r.approved_by, p.state "
                    "FROM ruleset_activations a JOIN rulesets r ON r.ruleset_hash = a.ruleset_hash "
                    "LEFT JOIN proposals p ON p.proposal_id = r.proposal_id "
                    "ORDER BY a.activation_id DESC").fetchall():
                if row["ruleset_hash"] == current:
                    continue
                if row["proposal_id"] is None or (row["approved_by"] is not None and row["state"] != "REVERTED"):
                    target = row["ruleset_hash"]
                    break
            if target is None:
                raise Refused("refused: nothing to revert")
            left = conn.execute("SELECT p.proposal_id, p.state FROM rulesets r JOIN proposals p "
                                "ON p.proposal_id = r.proposal_id WHERE r.ruleset_hash = ?", (current,)).fetchone()
            if left is not None and left["state"] in ("APPROVED", "AUTO_PUBLISHED"):
                conn.execute("UPDATE proposals SET state = 'REVERTED', decided_at = ? WHERE proposal_id = ?",
                             (at, left["proposal_id"]))
            conn.execute("INSERT INTO ruleset_activations (ruleset_hash, reason, actor_id, at) "
                         "VALUES (?, 'REVERTED', ?, ?)", (target, actor_id, at))
            self._append(conn, tx, actor, "RULE_REVERTED", target,
                         {"from": current, "to": target,
                          "proposal_id": left["proposal_id"] if left is not None else None}, at)
            return target

        return self._write(body, actor=actor, attempted="RULE_REVERTED", obj="ruleset", at=at)

    def active_ruleset(self) -> dict:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT a.activation_id, a.reason, a.actor_id, a.at, r.* "
                "FROM ruleset_activations a JOIN rulesets r ON r.ruleset_hash = a.ruleset_hash "
                "ORDER BY a.activation_id DESC LIMIT 1").fetchone()
        if row is None:
            raise NotFound("no active ruleset")
        out = dict(row)
        out["ruleset"] = json.loads(out["canonical_json"])
        out["approval_record"] = (json.loads(out["approval_record"])
                                  if out["approval_record"] is not None else None)
        return out

    # -- proposals ----------------------------------------------------------------------------

    def save_proposal(self, proposal: dict, actor: dict, at: str) -> None:
        author = proposal.get("author") if isinstance(proposal.get("author"), Mapping) else {}
        pid = _text(proposal.get("proposal_id"), "proposal_id")
        author_id = _text(proposal.get("author_id") or author.get("user"), "author_id")
        author_type = proposal.get("author_type") or author.get("actor_type") or "person"
        base = _text(proposal.get("base_ruleset_hash"), "base_ruleset_hash")
        proposed = proposal.get("proposed")
        if not isinstance(proposed, Mapping) or not proposed:
            raise ValueError("proposal needs the proposed ruleset as a mapping")
        changes = proposal.get("changes", [])
        if not isinstance(changes, list):
            raise ValueError("changes must be a list of {path, from, to}")
        direction = proposal.get("direction")
        if direction not in ("STRICTER", "LOOSER"):
            raise ValueError("direction must be STRICTER or LOOSER")
        proposed_hash = audit.sha256_of(dict(proposed))
        if proposal.get("proposed_ruleset_hash") not in (None, proposed_hash):
            raise ValueError("proposed_ruleset_hash does not match the proposed ruleset")
        replay = proposal.get("replay")
        actor_id, _ = _actor(actor)

        def body(conn, tx):
            if actor_id != author_id:
                raise Refused("refused: actor mismatch")
            if conn.execute("SELECT 1 FROM proposals WHERE proposal_id = ?", (pid,)).fetchone() is not None:
                raise Conflict(f"proposal {pid} already exists")
            conn.execute("INSERT INTO proposals (proposal_id, author_id, author_type, base_ruleset_hash, "
                         "proposed_ruleset_hash, proposed_json, changes_json, direction, replay_json, state, "
                         "reviewer_id, created_at, decided_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PROPOSED', NULL, ?, NULL)",
                         (pid, author_id, author_type, base, proposed_hash, audit.canonical_text(dict(proposed)),
                          audit.canonical_text(changes), direction,
                          audit.canonical_text(replay) if replay is not None else None, at))
            self._append(conn, tx, actor, "RULE_PROPOSED", pid,
                         {"base_ruleset_hash": base, "proposed_ruleset_hash": proposed_hash,
                          "direction": direction, "changes_hash": audit.sha256_of(changes)}, at)

        self._write(body, actor=actor, attempted="RULE_PROPOSED", obj=pid, at=at)

    def set_proposal_state(self, proposal_id: str, state: str, reviewer_id: str | None, actor: dict | None,
                           at: str) -> None:
        """Move a proposal forward. The database refuses backward moves, self-review and agent approvals."""
        _text(proposal_id, "proposal_id")
        if state not in _PROPOSAL_STATES:
            raise ValueError(f"state must be one of {_PROPOSAL_STATES}")
        actor_id, _ = _actor(actor)

        def body(conn, tx):
            if reviewer_id is not None and actor_id != reviewer_id:
                raise Refused("refused: actor mismatch")
            if conn.execute("SELECT 1 FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone() is None:
                raise NotFound(f"no proposal {proposal_id}")
            conn.execute("UPDATE proposals SET state = ?, reviewer_id = COALESCE(?, reviewer_id), decided_at = ? "
                         "WHERE proposal_id = ?", (state, reviewer_id, at, proposal_id))
            self._append(conn, tx, actor, _STATE_AUDIT[state], proposal_id,
                         {"state": state, "reviewer_id": reviewer_id}, at)

        self._write(body, actor=actor, attempted=_STATE_AUDIT[state], obj=proposal_id, at=at)

    def save_replay(self, proposal_id: str, replay: dict, actor: dict | None, at: str) -> None:
        """Store the Rule Replay diff on a proposal that is still PROPOSED."""
        _text(proposal_id, "proposal_id")
        if not isinstance(replay, Mapping):
            raise ValueError("replay must be a mapping")
        replay_json = audit.canonical_text(dict(replay))

        def body(conn, tx):
            cur = conn.execute("UPDATE proposals SET replay_json = ? WHERE proposal_id = ?", (replay_json, proposal_id))
            if cur.rowcount == 0:
                raise NotFound(f"no proposal {proposal_id}")
            self._append(conn, tx, actor, "RULE_REPLAYED", proposal_id,
                         {"replay_hash": audit.sha256_of(dict(replay))}, at)

        self._write(body, actor=actor, attempted="RULE_REPLAYED", obj=proposal_id, at=at)

    # -- runs and results ------------------------------------------------------------------------

    def save_run(self, run: dict, results: list[dict], actor: dict, at: str) -> None:
        """Insert a run, its results and findings; for APPROVED runs, point each case at its new result."""
        actor_id, _ = _actor(actor)
        r = {k: run.get(k) for k in ("run_id", "submission_id", "ruleset_hash", "ruleset_state", "proposal_id",
                                     "engine_version", "engine_hash", "input_hash", "started_by")}
        for k in ("run_id", "ruleset_hash", "engine_version", "engine_hash", "input_hash"):
            _text(r[k], f"run.{k}")
        if r["ruleset_state"] not in ("APPROVED", "UNAPPROVED"):
            raise ValueError("run.ruleset_state must be APPROVED or UNAPPROVED")
        r["started_by"] = _text(r["started_by"] or actor_id, "run.started_by")
        prepared = [self._prepare_result(body, r) for body in results]
        if len({p["request_id"] for p in prepared}) != len(prepared):
            raise ValueError("one result per case per run")

        def body(conn, tx):
            if actor_id != r["started_by"]:
                raise Refused("refused: actor mismatch")
            conn.execute("INSERT INTO runs (run_id, submission_id, ruleset_hash, ruleset_state, proposal_id, "
                         "engine_version, engine_hash, input_hash, started_by, started_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (r["run_id"], r["submission_id"], r["ruleset_hash"], r["ruleset_state"], r["proposal_id"],
                          r["engine_version"], r["engine_hash"], r["input_hash"], r["started_by"], at))
            for p in prepared:
                conn.execute("INSERT INTO results (result_hash, run_id, request_id, verdict, required_checkers, "
                             "summary_json, labels_json, body_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (p["result_hash"], r["run_id"], p["request_id"], p["verdict"], p["required_checkers"],
                              p["summary_json"], p["labels_json"], p["body_json"], at))
                conn.executemany("INSERT INTO findings (result_hash, field, code, rule, expected_raw, expected_norm, "
                                 "actual_raw, actual_norm, expected_source, actual_source) "
                                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", p["findings"])
                if r["ruleset_state"] == "APPROVED":
                    self._point_case(conn, p, at)
            self._append(conn, tx, actor, "VALIDATION_RUN", r["run_id"],
                         {"run_id": r["run_id"], "submission_id": r["submission_id"],
                          "ruleset_hash": r["ruleset_hash"], "ruleset_state": r["ruleset_state"],
                          "proposal_id": r["proposal_id"], "engine_hash": r["engine_hash"],
                          "input_hash": r["input_hash"],
                          "results": [{"request_id": p["request_id"], "result_hash": p["result_hash"],
                                       "verdict": p["verdict"]} for p in prepared]}, at)

        self._write(body, actor=actor, attempted="VALIDATION_RUN", obj=r["run_id"], at=at)

    @staticmethod
    def _prepare_result(body: Any, run: dict) -> dict:
        """Check a CaseResult against its run and flatten it into rows. Never trusts the body's labels."""
        if not isinstance(body, Mapping):
            raise ValueError("each result must be a CaseResult mapping")
        body = dict(body)
        if body.get("run_id", run["run_id"]) != run["run_id"]:
            raise ValueError("result.run_id differs from its run")
        for key in ("ruleset_state", "ruleset_hash", "engine_hash"):
            if key in body and body[key] != run[key]:
                raise ValueError(f"result.{key} differs from its run")
        verdict = body.get("verdict")
        if verdict not in ("PASS", "EXCEPTION", "INCOMPLETE"):
            raise ValueError(f"unknown verdict {verdict!r}")
        required = body.get("required_checkers")
        if not isinstance(required, int) or isinstance(required, bool) or required < 1:
            raise ValueError("required_checkers must be an integer >= 1")
        rh = _text(body.get("result_hash"), "result_hash")
        findings = []
        for f in body.get("fields") or []:
            exp, act = f.get("expected") or {}, f.get("actual") or {}
            for fd in f.get("findings") or []:
                findings.append(Store._finding_row(rh, _text(f.get("field"), "field"), fd, exp, act))
        for fd in body.get("case_findings") or []:
            findings.append(Store._finding_row(rh, None, fd, fd.get("expected") or {}, fd.get("actual") or {}))
        # I4: PASS if and only if there is no finding at all
        if verdict == "PASS" and findings:
            raise ValueError("a PASS result cannot carry findings")
        if verdict == "EXCEPTION" and not findings:
            raise ValueError("an EXCEPTION result needs at least one finding")
        customer = body.get("customer_id")
        if run["ruleset_state"] == "APPROVED":
            _text(customer, "result.customer_id")
        return {
            "result_hash": rh, "request_id": _text(body.get("request_id"), "request_id"),
            "customer_id": customer, "verdict": verdict, "required_checkers": required,
            "summary_json": audit.canonical_text(body.get("summary") or {}),
            "labels_json": audit.canonical_text(body.get("labels") or []),
            "body_json": audit.canonical_text(body), "findings": findings,
        }

    @staticmethod
    def _finding_row(rh: str, field: str | None, fd: Mapping, exp: Mapping, act: Mapping) -> tuple:
        code = _text(fd.get("code"), "finding.code")
        if code == "MATCH":
            raise ValueError("MATCH is never a finding")
        return (rh, field, code, _text(fd.get("rule"), "finding.rule"),
                exp.get("raw"), exp.get("normalised"), act.get("raw"), act.get("normalised"),
                exp.get("source"), act.get("source"))

    @staticmethod
    def _point_case(conn: sqlite3.Connection, p: dict, at: str) -> None:
        case = conn.execute("SELECT customer_id FROM cases WHERE request_id = ?", (p["request_id"],)).fetchone()
        if case is None:
            conn.execute("INSERT INTO cases (request_id, customer_id, latest_result_hash, status, updated_at) "
                         "VALUES (?, ?, ?, 'PENDING', ?)", (p["request_id"], p["customer_id"], p["result_hash"], at))
            return
        if case["customer_id"] != p["customer_id"]:
            raise Refused("refused: customer mismatch")
        conn.execute("UPDATE cases SET latest_result_hash = ?, status = 'PENDING', updated_at = ? WHERE request_id = ?",
                     (p["result_hash"], at, p["request_id"]))

    def get_result(self, result_hash: str) -> dict | None:
        """A stored result with its run, findings, decisions, and whether it is superseded or a preview."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT x.*, r.ruleset_state, r.ruleset_hash, r.submission_id, r.proposal_id, r.engine_version, "
                "r.engine_hash, r.input_hash, c.latest_result_hash, c.status AS live_status "
                "FROM results x JOIN runs r ON r.run_id = x.run_id "
                "LEFT JOIN cases c ON c.request_id = x.request_id WHERE x.result_hash = ?",
                (result_hash,)).fetchone()
            if row is None:
                return None
            findings = [dict(f) for f in conn.execute(
                "SELECT * FROM findings WHERE result_hash = ? ORDER BY finding_id", (result_hash,))]
            decisions = [dict(d) for d in conn.execute(
                "SELECT decision_id, checker_id, checker_staff_id, decision, note, audit_seq, decided_at "
                "FROM decisions WHERE result_hash = ? ORDER BY decision_id", (result_hash,))]
        out = dict(row)
        latest, live_status = out.pop("latest_result_hash"), out.pop("live_status")
        preview = out["ruleset_state"] == "UNAPPROVED"
        superseded = not preview and latest != result_hash
        out.update(
            preview=preview, superseded=superseded,
            case_status=None if preview else ("SUPERSEDED" if superseded else live_status),
            summary=json.loads(out.pop("summary_json")), labels=json.loads(out.pop("labels_json")),
            body=json.loads(out.pop("body_json")), findings=findings, decisions=decisions,
        )
        return out

    def list_cases(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.request_id, c.customer_id, c.latest_result_hash, c.status, c.updated_at, "
                "x.run_id, x.verdict, x.required_checkers, "
                "(SELECT COUNT(DISTINCT upper(d.checker_staff_id)) FROM decisions d "
                " WHERE d.result_hash = c.latest_result_hash AND d.decision = 'APPROVE') AS approvals "
                "FROM cases c JOIN results x ON x.result_hash = c.latest_result_hash "
                "ORDER BY c.request_id").fetchall()
        return [dict(r) for r in rows]

    # -- decisions ----------------------------------------------------------------------------------

    def record_decision(self, decision: dict, actor: dict, at: str) -> str:
        """One transaction: audit row, then the decision row (with audit_seq), then the case status.

        Returns the new case status: INVESTIGATE as soon as one Checker chooses it; APPROVED once
        required_checkers different staff IDs approve; otherwise PENDING.
        """
        rh = _text(decision.get("result_hash"), "result_hash")
        choice = decision.get("decision")
        if choice not in ("APPROVE", "INVESTIGATE"):
            raise ValueError("decision must be APPROVE or INVESTIGATE")
        note = decision.get("note")
        if note is not None and not isinstance(note, str):
            raise ValueError("note must be a string or None")
        actor_id, _ = _actor(actor)
        checker_id = decision.get("checker_id") or actor_id
        obj = self._request_of(rh) or rh

        def body(conn, tx):
            if actor_id is None or checker_id != actor_id:
                raise Refused("refused: actor mismatch")
            staff = decision.get("checker_staff_id")
            if staff is None:
                user = conn.execute("SELECT staff_id FROM users WHERE user_id = ?", (checker_id,)).fetchone()
                staff = user["staff_id"] if user is not None else None
            seq = self._append(conn, tx, actor, "DECISION_RECORDED", obj,
                               {"result_hash": rh, "decision": choice, "checker_staff_id": staff,
                                "note_hash": audit.note_hash(note)}, at)
            conn.execute("INSERT INTO decisions (result_hash, checker_id, checker_staff_id, decision, note, "
                         "audit_seq, decided_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (rh, checker_id, staff, choice, note, seq, at))
            return self._set_case_status(conn, rh, choice, at)

        return self._write(body, actor=actor, attempted="DECISION_RECORDED", obj=obj, at=at)

    def _set_case_status(self, conn: sqlite3.Connection, result_hash: str, choice: str, at: str) -> str:
        row = conn.execute(
            "SELECT x.required_checkers, "
            "(SELECT COUNT(DISTINCT upper(d.checker_staff_id)) FROM decisions d "
            " WHERE d.result_hash = x.result_hash AND d.decision = 'APPROVE') AS approvals, "
            "EXISTS (SELECT 1 FROM decisions d WHERE d.result_hash = x.result_hash "
            "        AND d.decision = 'INVESTIGATE') AS investigated "
            "FROM results x WHERE x.result_hash = ?", (result_hash,)).fetchone()
        # One Investigate decides the case, whichever decision arrived last.
        if choice == "INVESTIGATE" or row["investigated"]:
            status = "INVESTIGATE"
        else:
            status = "APPROVED" if row["approvals"] >= row["required_checkers"] else "PENDING"
        conn.execute("UPDATE cases SET status = ?, updated_at = ? WHERE latest_result_hash = ?",
                     (status, at, result_hash))
        return status

    def _request_of(self, result_hash: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT request_id FROM results WHERE result_hash = ?", (result_hash,)).fetchone()
        return row["request_id"] if row else None

    # -- audit ----------------------------------------------------------------------------------

    def append_audit(self, actor: dict | None, action: str, obj: str, details: dict, at: str) -> int:
        """Append an audit entry on its own (sign-in, result opened, startup, ...). Returns its seq."""
        if action not in audit.AUDIT_ACTIONS:
            raise ValueError(f"unknown audit action {action!r}")
        _text(obj, "audit object")
        _check_at(at)
        return self._write(lambda conn, tx: self._append(conn, tx, actor, action, obj, details, at),
                           actor=actor, attempted=action, obj=obj, at=at)

    def verify(self) -> VerifyReport:
        """Recompute the whole chain and compare its end with the trusted head file.

        The head is read before the rows: writers move the head only after COMMIT, so a concurrent
        write can leave the DB ahead of the head (fine) but never behind it (a false alarm).
        """
        head, head_error = None, None
        try:
            head = audit.read_head(self.head_path)
        except audit.HeadUnreadable as exc:
            head_error = str(exc)
        with self._connect() as conn:
            rows = conn.execute("SELECT seq, at, actor_id, actor_type, action, object, details_hash, prev, entry "
                                "FROM audit_log ORDER BY seq").fetchall()
        return audit.verify_chain(rows, self._key, head, head_error)

    def chain_head(self) -> tuple[int, str]:
        with self._connect() as conn:
            row = conn.execute("SELECT seq, entry FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
        return (row["seq"], row["entry"]) if row else (0, audit.GENESIS)
