"""HMAC audit chain: pure functions plus the head-file I/O.

The head file lives outside the database so that deleting the tail of the
audit table (or swapping the db) is detectable. No clock, no sqlite3 here:
rows arrive as mappings and timestamps are supplied by the caller.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
from pathlib import Path
from typing import Any, Iterable, Mapping, NamedTuple

__all__ = [
    "GENESIS",
    "AUDIT_ACTIONS",
    "RECORD_FIELDS",
    "canonical",
    "canonical_text",
    "sha256_of",
    "details_hash",
    "note_hash",
    "record",
    "compute_entry",
    "key_id",
    "HeadUnreadable",
    "read_head",
    "write_head",
    "VerifyReport",
    "verify_chain",
]

GENESIS = "genesis"

# Add-only: removing or renaming an action would orphan existing chain rows.
AUDIT_ACTIONS: frozenset[str] = frozenset({
    "SUBMITTED", "VALIDATION_RUN", "RESULT_OPENED", "DECISION_RECORDED", "ACTION_REFUSED",
    "RULE_PROPOSED", "RULE_REPLAYED", "RULE_APPROVED", "RULE_REJECTED",
    "RULE_AUTO_PUBLISHED", "RULE_REVERTED",
    "RULESET_IMPORTED", "RULESET_REFUSED",
    "SIGN_IN", "SIGN_OUT", "SIGN_IN_FAILED",
    "INPUT_LOADED", "AGENT_ACTION", "STARTUP", "SELFTEST", "CHAIN_VERIFIED",
    "USERS_SEEDED",
})

RECORD_FIELDS = ("seq", "at", "actor_id", "actor_type", "action", "object", "details_hash")


def canonical_text(obj: Any) -> str:
    """One stable JSON form, so hashes do not depend on dict order or spacing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def canonical(obj: Any) -> bytes:
    return canonical_text(obj).encode("utf-8")


def sha256_of(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical(obj)).hexdigest()


def details_hash(details: dict) -> str:
    return sha256_of(details)


def note_hash(note: str | None) -> str | None:
    """Hash free text so the chain can vouch for a note without storing it twice."""
    if note is None:
        return None
    return "sha256:" + hashlib.sha256(note.encode("utf-8")).hexdigest()


def record(seq, at, actor_id, actor_type, action, obj, details_hash) -> dict:
    return {
        "seq": seq, "at": at, "actor_id": actor_id, "actor_type": actor_type,
        "action": action, "object": obj, "details_hash": details_hash,
    }


def compute_entry(key: bytes, prev: str, rec: Mapping[str, Any]) -> str:
    """Chain link: binds this record to the previous entry; extra keys are ignored."""
    body = canonical({k: rec[k] for k in RECORD_FIELDS})
    return "hmac:" + hmac.new(key, prev.encode("utf-8") + body, hashlib.sha256).hexdigest()


def key_id(key: bytes) -> str:
    """Key fingerprint that lets us say "wrong key" without leaking the key."""
    return hmac.new(key, b"mcv audit key id v1", hashlib.sha256).hexdigest()[:16]


class HeadUnreadable(Exception):
    """The head file exists but cannot be trusted."""


def read_head(path) -> dict | None:
    p = Path(path)
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HeadUnreadable(f"cannot read: {exc.__class__.__name__}") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HeadUnreadable("not valid JSON") from exc
    if not isinstance(data, dict):
        raise HeadUnreadable("not a JSON object")
    seq = data.get("seq")
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
        raise HeadUnreadable("bad seq")
    if not isinstance(data.get("entry"), str):
        raise HeadUnreadable("bad entry")
    if "key_id" in data and not isinstance(data["key_id"], str):
        raise HeadUnreadable("bad key_id")
    return data


_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(str(path), threading.Lock())


def write_head(path, seq: int, entry: str, key_id: str) -> bool:
    """Atomically move the head forward; never backwards, so a late writer cannot win."""
    p = Path(path).resolve()
    with _lock_for(p):
        try:
            current = read_head(p)
        except HeadUnreadable:
            current = None
        if current is not None and current["seq"] >= seq:
            return False
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        data = canonical({"seq": seq, "entry": entry, "key_id": key_id})
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                view = memoryview(data)
                while view:
                    view = view[os.write(fd, view):]
                os.fsync(fd)
            finally:
                os.close(fd)
            os.chmod(tmp, 0o600)
            os.replace(tmp, p)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        try:
            dfd = os.open(p.parent, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except OSError:
            pass
        return True


class VerifyReport(NamedTuple):
    ok: bool
    checked: int
    problem: str | None


def verify_chain(rows: Iterable[Mapping[str, Any]], key: bytes, head: dict | None,
                 head_error: str | None = None) -> VerifyReport:
    """Walk the chain from genesis and cross-check it against the head file."""
    if head_error is not None:
        return VerifyReport(False, 0, "head unreadable: " + head_error)
    if head is not None and "key_id" in head and head["key_id"] != key_id(key):
        return VerifyReport(False, 0, "wrong key: the audit key does not match the head file")

    expected, prev, checked = 1, GENESIS, 0
    entries: list[str] = []
    for row in rows:
        seq = row["seq"]
        if type(seq) is not int or seq != expected:
            return VerifyReport(False, checked, f"gap: expected seq {expected}, found {seq}")
        if row["prev"] != prev:
            return VerifyReport(False, checked, f"altered entry: seq {seq} (prev link broken)")
        if compute_entry(key, prev, row) != row["entry"]:
            if checked == 0 and (head is None or "key_id" not in head):
                return VerifyReport(False, 0, "altered entry: seq 1 (or wrong key)")
            return VerifyReport(False, checked, f"altered entry: seq {seq}")
        checked += 1
        prev = row["entry"]
        entries.append(prev)
        expected += 1

    if head is None:
        if checked > 0:
            return VerifyReport(False, checked, "head missing: entries exist but the head file is missing")
        return VerifyReport(True, checked, None)
    hseq = head["seq"]
    if hseq > checked:
        return VerifyReport(False, checked, f"tail deleted: db ends at seq {checked}, head file says {hseq}")
    # A head behind the db is fine: a crash between COMMIT and the head write.
    want = GENESIS if hseq == 0 else entries[hseq - 1]
    if head["entry"] != want:
        return VerifyReport(False, checked, f"head mismatch: seq {hseq}")
    return VerifyReport(True, checked, None)
