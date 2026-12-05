import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import handoff
import validator


class HandoffTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "reviews.sqlite3"
        self.key = os.urandom(32)
        self.requests = validator.DATA / "source-request.md"
        self.audit = validator.DATA / "actual-changes-done.md"

    def make(self, request_id="REQ-1001"):
        return handoff.seal_request(self.requests, request_id, self.key)

    def receive(self, package, *, key=None, audit=None):
        return handoff.receive_handoff(package, key or self.key, self.db,
                                      audit or self.audit, validator.RULES, validator.EVIDENCE)

    def test_all_five_cases_match_direct_validator(self):
        direct = validator.run(self.requests, self.audit, validator.RULES, validator.EVIDENCE)
        self.assertEqual(len(direct["requests"]), 5)
        for request in direct["requests"]:
            with self.subTest(request=request["request_id"]):
                package = self.make(request["request_id"])
                self.assertEqual(self.receive(package)["requests"], [request])

    def test_demap_round_trip_preserves_original_rows(self):
        package = self.make()
        self.assertNotIn("REQ-1001", json.dumps(package))
        self.assertNotEqual(package["nonce"], self.make()["nonce"])
        decoded = handoff.open_handoff(package, self.key)
        original = validator.read_table(self.requests, validator.REQUEST_COLUMNS)
        self.assertEqual(decoded["field_records"], [row for row in original if row["request_id"] == "REQ-1001"])

    def test_wrong_key_modified_ciphertext_and_modified_id_fail_before_receipt(self):
        package = self.make()
        ciphertext = handoff.decode(package["ciphertext"])
        tampered = handoff.encode(bytes([ciphertext[0] ^ 1]) + ciphertext[1:])
        for modified, key in (
            (package, os.urandom(32)),
            ({**package, "ciphertext": tampered}, self.key),
            ({**package, "handoff_id": str(uuid4())}, self.key),
        ):
            with self.subTest(package=modified["handoff_id"]):
                with self.assertRaisesRegex(ValueError, "authentication failed"):
                    self.receive(modified, key=key)
        self.assertFalse(self.db.exists())

    def test_failed_audit_read_can_be_retried_and_successful_retry_reuses_report(self):
        package = self.make()
        missing_audit = self.folder / "missing-audit.md"
        with self.assertRaises(FileNotFoundError):
            self.receive(package, audit=missing_audit)
        report = self.receive(package)
        self.assertEqual(self.receive(package, audit=missing_audit), report)
        with closing(sqlite3.connect(self.db)) as database:
            count = database.execute("SELECT count(*) FROM received_handoffs").fetchone()[0]
        self.assertEqual(count, 1)

    def test_concurrent_receipts_return_one_stored_report(self):
        package = self.make()
        with ThreadPoolExecutor(max_workers=2) as executor:
            reports = list(executor.map(self.receive, [package, package]))
        self.assertEqual(reports[0], reports[1])
        with closing(sqlite3.connect(self.db)) as database:
            self.assertEqual(database.execute("SELECT count(*) FROM received_handoffs").fetchone()[0], 1)

    def test_make_and_check_cli(self):
        package_path = self.folder / "request.json"
        command = [sys.executable, handoff.__file__]
        env = {**os.environ, handoff.KEY_ENV: handoff.encode(self.key)}
        maker_command = [*command, "make", "REQ-1005", "--output", str(package_path)]
        made = subprocess.run(maker_command, env=env, capture_output=True, text=True, check=True)
        checked = subprocess.run([*command, "check", str(package_path), "--db", str(self.db)],
                                 env=env, capture_output=True, text=True, check=True)
        report = json.loads(checked.stdout)
        self.assertEqual(report["handoff_id"], made.stdout.strip())
        self.assertEqual(report["requests"][0]["verdict"], "EXCEPTION")
        self.assertIn("missing_evidence", {item["code"] for item in report["requests"][0]["findings"]})
