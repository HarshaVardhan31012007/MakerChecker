"""Package an approved request and validate it through an encrypted handoff."""

import argparse
import base64
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import validator


KEY_ENV = "MAKER_CHECKER_HANDOFF_KEY"
VERSION = 1
NONCE_BYTES = 12


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def encode(data):
    return base64.b64encode(data).decode("ascii")


def decode(value):
    return base64.b64decode(value, validate=True)


def cipher_for(key):
    if len(key) != 32:
        raise ValueError("Handoff requires a 32-byte key")
    return AESGCM(key)


def check_snapshot(snapshot):
    rows = snapshot["field_records"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Handoff has no approved field records")
    change_ids = set()
    for row in rows:
        if (not isinstance(row, dict) or not validator.REQUEST_COLUMNS <= row.keys()
                or any(not isinstance(value, str) for value in row.values())
                or any(not row[name].strip() for name in validator.REQUEST_COLUMNS)):
            raise ValueError("Handoff has an invalid approved field record")
        if row["request_id"] != snapshot["request_id"] or row["customer_id"] != snapshot["customer_id"]:
            raise ValueError("Handoff mixes request or customer identities")
        if row["request_change_id"] in change_ids:
            raise ValueError("Handoff has duplicate request change IDs")
        change_ids.add(row["request_change_id"])


def seal_request(request_path, request_id, key):
    rows = [row for row in validator.read_table(request_path, validator.REQUEST_COLUMNS)
            if row["request_id"] == request_id]
    if not rows:
        raise ValueError("Approved request was not found")
    snapshot = {"request_id": request_id, "customer_id": rows[0]["customer_id"],
                "request_source": request_path.name, "field_records": rows}
    check_snapshot(snapshot)
    header = {"version": VERSION, "handoff_id": str(uuid4())}
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = cipher_for(key).encrypt(nonce, json_bytes(snapshot), json_bytes(header))
    return {**header, "nonce": encode(nonce), "ciphertext": encode(ciphertext)}


def open_handoff(envelope, key):
    try:
        header = {"version": envelope["version"], "handoff_id": envelope["handoff_id"]}
        if type(header["version"]) is not int or header["version"] != VERSION:
            raise ValueError("Unsupported handoff version")
        if str(UUID(header["handoff_id"])) != header["handoff_id"]:
            raise ValueError("Invalid handoff ID")
        nonce, ciphertext = decode(envelope["nonce"]), decode(envelope["ciphertext"])
        if len(nonce) != NONCE_BYTES:
            raise ValueError("Invalid handoff nonce")
        plaintext = cipher_for(key).decrypt(nonce, ciphertext, json_bytes(header))
        snapshot = json.loads(plaintext)
        check_snapshot(snapshot)
    except InvalidTag as error:
        raise ValueError("Handoff authentication failed") from error
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Invalid handoff package") from error
    return snapshot


def receive_handoff(envelope, key, db_path, audit_path, rules_path, evidence_path):
    snapshot = open_handoff(envelope, key)
    handoff_id = envelope["handoff_id"]
    fingerprint = sha256(json_bytes(envelope)).hexdigest()
    with closing(sqlite3.connect(db_path)) as database, database:
        database.execute("""CREATE TABLE IF NOT EXISTS received_handoffs (
            handoff_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, report TEXT NOT NULL
        )""")
        # Serialize receipt and storage so concurrent retries reuse the first completed report.
        database.execute("BEGIN IMMEDIATE")
        existing = database.execute(
            "SELECT fingerprint, report FROM received_handoffs WHERE handoff_id = ?", (handoff_id,)
        ).fetchone()
        if existing:
            if existing[0] != fingerprint:
                raise ValueError("Handoff ID already belongs to a different package")
            return json.loads(existing[1])

        events = validator.read_table(audit_path, validator.AUDIT_COLUMNS)
        # Keep all events for this request ID, including events with a wrong customer ID.
        events = [event for event in events if event["request_id"] == snapshot["request_id"]]
        rules = json.loads(rules_path.read_text(encoding="utf-8-sig"))
        evidence = json.loads(evidence_path.read_text(encoding="utf-8-sig"))["records"]
        report = validator.validate(snapshot["field_records"], events, rules, evidence)
        report.update(handoff_id=handoff_id, request_source=snapshot["request_source"], audit_source=audit_path.name)
        database.execute("INSERT INTO received_handoffs VALUES (?, ?, ?)",
                         (handoff_id, fingerprint, json_bytes(report).decode("utf-8")))
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("generate-key", help="Print a fresh base64 demo key; capture it into the environment")
    maker = commands.add_parser("make", help="Create an encrypted request package")
    maker.add_argument("request_id")
    maker.add_argument("--output", type=Path, required=True)
    maker.add_argument("--requests", type=Path, default=validator.DATA / "source-request.md")
    checker = commands.add_parser("check", help="Validate an encrypted request package")
    checker.add_argument("package", type=Path)
    checker.add_argument("--db", type=Path, required=True)
    checker.add_argument("--audit", type=Path, default=validator.DATA / "actual-changes-done.md")
    checker.add_argument("--rules", type=Path, default=validator.RULES)
    checker.add_argument("--evidence", type=Path, default=validator.EVIDENCE)
    args = parser.parse_args()
    if args.command == "generate-key":
        print(encode(AESGCM.generate_key(bit_length=256)))
        return
    try:
        key = decode(os.environ.get(KEY_ENV, ""))
        if len(key) != 32:
            raise ValueError(f"Set {KEY_ENV} to a base64-encoded 32-byte key")
        if args.command == "make":
            package = seal_request(args.requests, args.request_id, key)
            with args.output.open("x", encoding="utf-8") as output:
                json.dump(package, output, indent=2)
            print(package["handoff_id"])
        else:
            package = json.loads(args.package.read_text(encoding="utf-8-sig"))
            report = receive_handoff(package, key, args.db, args.audit, args.rules, args.evidence)
            print(json.dumps(report, indent=2))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"Handoff incomplete: {error}\n")


if __name__ == "__main__":
    main()
