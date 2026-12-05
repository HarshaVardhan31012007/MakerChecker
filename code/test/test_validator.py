import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import validator


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.requests = validator.read_table(validator.DATA / "source-request.md", validator.REQUEST_COLUMNS)
        self.events = validator.read_table(validator.DATA / "actual-changes-done.md", validator.AUDIT_COLUMNS)
        self.rules = json.loads(validator.RULES.read_text(encoding="utf-8"))
        self.evidence = json.loads(validator.EVIDENCE.read_text(encoding="utf-8"))["records"]

    def results(self):
        result = validator.validate(self.requests, self.events, self.rules, self.evidence)
        return {row["request_id"]: row for row in result["requests"]}

    def test_seeded_cases_match_answer_key(self):
        scenarios = {
            "clean-match": set(), "field-mismatch": {"field_mismatch"},
            "missing-implementation": {"missing_implementation"},
            "unauthorized-change": {"unauthorized_change"}, "missing-evidence": {"missing_evidence"},
        }
        answer_key = validator.read_table(validator.DATA / "expected-results.md", {"request_id", "scenario_key"})
        results = self.results()
        self.assertEqual(set(results), {row["request_id"] for row in answer_key})
        for row in answer_key:
            with self.subTest(request=row["request_id"]):
                result = results[row["request_id"]]
                expected = scenarios[row["scenario_key"]]
                self.assertEqual(result["verdict"], "EXCEPTION" if expected else "PASS")
                self.assertEqual({item["code"] for item in result["findings"] if item["status"] == "EXCEPTION"}, expected)

    def test_config_change_preserves_raw_values(self):
        self.rules["fields"]["settlement_routing"]["comparison"] = "exact"
        results = self.results()
        finding = next(item for item in results["REQ-1001"]["findings"] if item["field"] == "settlement_routing")
        self.assertEqual((finding["code"], finding["expected"], finding["actual"]),
                         ("field_mismatch", "121000248", "0121000248"))
        self.assertEqual(results["REQ-1002"]["verdict"], "EXCEPTION")

    def test_wrong_customer_is_an_exception(self):
        self.events[0]["company_id"] = "CUST-OTHER"
        self.assertIn("wrong_customer", {item["code"] for item in self.results()["REQ-1001"]["findings"]})

    def test_duplicate_audit_candidate_is_ambiguous(self):
        duplicate = copy.copy(self.events[0])
        duplicate["audit_event_id"] = "extra"
        self.events.append(duplicate)
        self.assertIn("ambiguous_match", {item["code"] for item in self.results()["REQ-1001"]["findings"]})

    def test_evidence_requires_matching_scope_and_acceptable_metadata(self):
        original = self.evidence[0].copy()
        for changed, value, code in (
            ("customer_id", "OTHER", "missing_evidence"),
            ("request_id", "OTHER", "missing_evidence"),
            ("field", "ach_hold", "missing_evidence"),
            ("document_type", "general_note", "wrong_evidence_type"),
            ("status", "revoked", "unacceptable_evidence"),
            ("source", "unknown_register", "unacceptable_evidence"),
        ):
            with self.subTest(changed=changed):
                self.evidence[0] = {**original, changed: value}
                result = self.results()["REQ-1001"]
                self.assertEqual(result["verdict"], "EXCEPTION")
                self.assertEqual([item["code"] for item in result["findings"] if item["status"] == "EXCEPTION"], [code])

    def test_all_configured_documents_are_required(self):
        self.rules["fields"]["settlement_routing"]["evidence_requirements"].append(
            {"document_type": "secondary_approval", "allowed_statuses": ["verified"]}
        )
        self.assertEqual(self.results()["REQ-1001"]["verdict"], "EXCEPTION")
        self.evidence.append({**self.evidence[0], "reference": "SIM-SECOND", "document_type": "secondary_approval"})
        result = self.results()["REQ-1001"]
        self.assertEqual(result["verdict"], "PASS")
        settlement = next(item for item in result["findings"] if item["field"] == "settlement_routing")
        self.assertEqual(settlement["evidence_references"], ["SIM-001", "SIM-SECOND"])

    def test_invalid_evidence_policy_is_rejected(self):
        self.rules["fields"]["settlement_routing"]["evidence_requirements"][0]["allowed_statuses"] = "verified"
        with self.assertRaisesRegex(ValueError, "allowed_statuses"):
            self.results()

    def test_cli_reports_unavailable_audit_as_incomplete(self):
        command = [sys.executable, validator.__file__, "--audit", str(validator.DATA / "absent.md")]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Validation incomplete", result.stderr)
        self.assertEqual(result.stdout, "")
