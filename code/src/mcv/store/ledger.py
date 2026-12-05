"""Transactional application records and keyed audit verification.

The ledger the current app service (mcv.app.service) runs on. It moved here unchanged from
mcv/store/__init__.py so it can sit beside the spec store in mcv.store.store; mcv.store still
exports it as Store. Moving the service onto mcv.store.store.Store is a separate change.
"""

from contextlib import closing, contextmanager
from base64 import b64decode, b64encode
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import secrets
import sqlite3
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class IntegrityError(ValueError):
    pass


def plain(value):
    def convert(obj):
        if is_dataclass(obj) and not isinstance(obj, type):
            return asdict(obj)
        if hasattr(obj, "model_dump"):
            return obj.model_dump(mode="json")
        raise TypeError(f"Unsupported application record type: {type(obj).__name__}")

    return json.loads(json.dumps(value, default=convert, allow_nan=False))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    seq INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
    record_id TEXT NOT NULL UNIQUE REFERENCES records(id), record_hash TEXT NOT NULL,
    previous TEXT NOT NULL, seal TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS records_no_update BEFORE UPDATE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS records_no_delete BEFORE DELETE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
"""


class Store:
    def __init__(self, path, key):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("Audit requires a key of at least 32 bytes from Core")
        self.path, self.key = path, key
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as connection:
            connection.executescript(_SCHEMA)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA recursive_triggers=ON")
        return connection

    @contextmanager
    def transaction(self, *, write=False):
        with closing(self.connect()) as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield Ledger(connection, self.key)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise


class Ledger:
    def __init__(self, connection, key):
        self.connection, self.key = connection, key
        self.cipher = AESGCM(hmac.digest(key, b"mcv/ledger/aes-256-gcm/v1", "sha256"))
        self.entries, self.head = self._load()

    def _seal(self, entry):
        return hmac.new(self.key, canonical(entry).encode(), hashlib.sha256).hexdigest()

    def _load(self):
        entries, head = [], ""
        rows = self.connection.execute(
            "SELECT audit.*, records.body FROM audit LEFT JOIN records ON records.id = audit.record_id ORDER BY seq"
        )
        for row in rows:
            entry = dict(row)
            body, seal = entry.pop("body"), entry.pop("seal")
            try:
                if isinstance(body, str) and body.startswith("gcm1:"):
                    packet = b64decode(body[5:], validate=True)
                    body = self.cipher.decrypt(packet[:12], packet[12:], entry["record_id"].encode())
                payload = json.loads(body)
                valid = (entry["seq"] == len(entries) + 1 and entry["previous"] == head
                         and entry["record_hash"] == digest(payload)
                         and hmac.compare_digest(seal, self._seal(entry)))
            except (InvalidTag, TypeError, ValueError):
                valid = False
            if not valid:
                raise IntegrityError(f"Audit verification failed at entry {entry['seq']}")
            entries.append({**entry, "body": payload})
            head = seal
        count = self.connection.execute("SELECT count(*) FROM records").fetchone()[0]
        if count != len(entries):
            raise IntegrityError("Application records do not match the audit ledger")
        return entries, head

    def append(self, action, actor, body):
        record_id = str(uuid4())
        entry = {"seq": len(self.entries) + 1, "at": utc_now(), "actor": actor,
                 "action": action, "record_id": record_id, "record_hash": digest(body), "previous": self.head}
        nonce = secrets.token_bytes(12)
        ciphertext = self.cipher.encrypt(nonce, canonical(body).encode(), record_id.encode())
        stored = "gcm1:" + b64encode(nonce + ciphertext).decode("ascii")
        self.connection.execute("INSERT INTO records VALUES (?, ?)", (record_id, stored))
        seal = self._seal(entry)
        self.connection.execute(
            "INSERT INTO audit VALUES (:seq, :at, :actor, :action, :record_id, :record_hash, :previous, :seal)",
            {**entry, "seal": seal},
        )
        self.entries.append({**entry, "body": body})
        self.head = seal
        return record_id

    def events(self, action):
        return [entry for entry in self.entries if entry["action"] == action]

    def record(self, action, record_id):
        for entry in reversed(self.entries):
            if entry["record_id"] == record_id and entry["action"] == action:
                return entry
        raise KeyError(record_id)

    def verify(self, expected_head=None):
        if expected_head is not None and not hmac.compare_digest(expected_head, self.head):
            raise IntegrityError("Audit head differs from the supplied checkpoint")
        return {"ok": True, "entries": len(self.entries), "head": self.head}
