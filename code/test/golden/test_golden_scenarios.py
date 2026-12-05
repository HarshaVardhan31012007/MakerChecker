"""The five seeded scenarios (AGENTS.md 3.6). Expectations are written here by hand.

Never derived from expected-results.md. Inputs come through the Data lane's adapters, the baseline
ruleset through the strict loader and schema, exactly as the app runs them.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.core.model import DocumentFile, Inputs
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs" / "Data and FAQs"
SIMULATED = ROOT / "code" / "data" / "simulated"
RAW_RULESET = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def inputs(*, documents=True):
    loaded = load_inputs({"default": DATA, "evidence": SIMULATED / "evidence_register.csv"}, RAW_RULESET["sources"])
    if not documents:
        return Inputs(loaded.requests, loaded.change_events, loaded.evidence, loaded.input_fingerprint, None)
    docs = tuple(DocumentFile(row.document_ref, hashlib.sha256((SIMULATED / row.document_ref).read_bytes()).hexdigest())
                 for row in loaded.evidence)
    return Inputs(loaded.requests, loaded.change_events, loaded.evidence, loaded.input_fingerprint, docs)


def run(raw=None, **kw):
    return {case["request_id"]: case for case in validate(inputs(**kw), parse(raw or RAW_RULESET))}


@pytest.fixture(scope="module")
def cases():
    return run()


def field(case, name):
    (found,) = [f for f in case["fields"] if f["field"] == name]
    return found


def codes(item):
    return [f["code"] for f in item["findings"]]


# --- the table in AGENTS.md 3.6 ------------------------------------------------------------------------

GOLDEN = {
    "REQ-1001": ("PASS", None, None, (3, 3, 0, 0, 1)),
    "REQ-1002": ("EXCEPTION", "settlement_routing", "VALUE_MISMATCH", (3, 2, 1, 0, 1)),
    "REQ-1003": ("EXCEPTION", "settlement_routing", "NOT_IMPLEMENTED", (3, 2, 1, 0, 1)),
    "REQ-1004": ("EXCEPTION", "settlement_routing", "UNREQUESTED_CHANGE", (2, 2, 1, 1, 0)),
    "REQ-1005": ("EXCEPTION", "settlement_routing", "EVIDENCE_MISSING", (3, 3, 1, 0, 0)),
}


def test_exactly_the_five_cases(cases):
    assert sorted(cases) == sorted(GOLDEN)


@pytest.mark.parametrize("request_id", sorted(GOLDEN))
def test_verdict_findings_and_summary(cases, request_id):
    verdict, bad_field, code, summary = GOLDEN[request_id]
    case = cases[request_id]
    assert case["verdict"] == verdict
    assert case["case_findings"] == []
    for f in case["fields"]:
        if f["field"] == bad_field:
            assert codes(f) == [code] and f["result"] == "EXCEPTION"
        else:
            assert codes(f) == [] and f["result"] == "PASS", (f["field"], f["findings"])
    s = case["summary"]
    assert (s["requested"], s["matched"], s["exceptions"], s["unrequested"], s["documents"]) == summary
    assert case["required_checkers"] == 1
    assert case["customer_id"] == "CUST-" + str(9000 + int(request_id[-1]))


def test_req_1001_routing_matches_only_after_zero_pad(cases):
    f = field(cases["REQ-1001"], "settlement_routing")
    assert f["expected"]["raw"] == "121000248" and f["expected"]["normalised"] == "121000248"
    assert f["actual"]["raw"] == "0121000248" and f["actual"]["normalised"] == "121000248"
    assert f["expected"]["source"] == "request_change_id 1" and f["actual"]["source"] == "audit_event_id 1"
    assert f["expected"]["old"] == {"raw": "011000015", "normalised": "011000015"}
    assert f["actual"]["old"] == {"raw": "0011000015", "normalised": "011000015"}
    assert f["steps"] == ["trim", "digits_only", "zero_pad 9"]
    assert f["checks_run"] == ["value", "old_value", "format", "evidence"]
    assert f["evidence"][0]["document_ref"].endswith("REQ-1001_settlement_instruction_letter.txt")


def test_req_1001_delivery_codes_are_labelled_inferred(cases):
    f = field(cases["REQ-1001"], "delivery_method")
    assert f["actual"]["raw"] == "01" and f["actual"]["normalised"] == "Mail"
    assert f["actual"]["old"] == {"raw": "03", "normalised": "Email"}
    assert "INFERRED: delivery_codes" in f["labels"]
    assert "INFERRED: delivery_codes" in cases["REQ-1001"]["labels"]
    assert field(cases["REQ-1001"], "delivery_method")["checks_run"] == ["value", "old_value"]


def test_req_1002_explains_expected_and_actual(cases):
    f = field(cases["REQ-1002"], "settlement_routing")
    assert f["expected"]["raw"] == "121000248" and f["expected"]["source"] == "request_change_id 4"
    assert f["actual"]["raw"] == "091000019" and f["actual"]["source"] == "audit_event_id 4"
    (finding,) = f["findings"]
    assert finding["rule"] == "settlement_routing.compare"
    assert finding["reason"] == "Entered value does not match the approved value"


def test_req_1003_missing_change_reports_only_not_implemented(cases):
    f = field(cases["REQ-1003"], "settlement_routing")
    assert f["actual"] is None and f["expected"]["source"] == "request_change_id 7"
    assert codes(f) == ["NOT_IMPLEMENTED"]                 # evidence not reported separately


def test_req_1004_unrequested_change_has_no_expected_side(cases):
    f = field(cases["REQ-1004"], "settlement_routing")
    assert f["expected"] is None
    assert f["actual"]["source"] == "audit_event_id 11" and f["actual"]["raw"] == "0121000248"
    assert [g["field"] for g in cases["REQ-1004"]["fields"]] == ["delivery_method", "ach_hold", "settlement_routing"]


def test_req_1005_value_matches_but_evidence_missing(cases):
    f = field(cases["REQ-1005"], "settlement_routing")
    assert f["actual"]["normalised"] == f["expected"]["normalised"] == "121000248"
    assert f["evidence"] == []
    assert f["findings"][0]["rule"] == "settlement_routing.evidence_required"


def test_no_old_value_mismatch_on_sample_data(cases):
    assert all("OLD_VALUE_MISMATCH" not in codes(f) for c in cases.values() for f in c["fields"])


def test_case_results_carry_provenance(cases):
    for case in cases.values():
        assert case["contract_version"] == 1
        assert case["engine_version"] == "1.0.0"
        assert case["ruleset_version"] == "2026-12-05.1"
        assert case["ruleset_hash"].startswith("sha256:") and len(case["ruleset_hash"]) == 71
        assert case["input_hash"].startswith("sha256:") and len(case["input_hash"]) == 71
    assert len({c["input_hash"] for c in cases.values()}) == 5


def test_results_are_json_and_deterministic(cases):
    again = run()
    assert json.dumps(cases, sort_keys=True) == json.dumps(again, sort_keys=True)


def test_without_document_files_the_register_is_trusted_and_labelled():
    cases = run(documents=False)
    assert cases["REQ-1001"]["verdict"] == "PASS"
    assert "UNVERIFIED: document files not checked" in field(cases["REQ-1001"], "settlement_routing")["labels"]
    assert "UNVERIFIED: document files not checked" not in field(run()["REQ-1001"], "settlement_routing")["labels"]


def test_evidence_source_marked_simulated_is_labelled():
    raw = copy.deepcopy(RAW_RULESET)
    raw["sources"]["evidence"]["status"] = "simulated"
    case = run(raw)["REQ-1001"]
    assert "SIMULATED: evidence register" in field(case, "settlement_routing")["labels"]
    assert "SIMULATED: evidence register" in case["labels"]
    assert "SIMULATED: evidence register" not in field(case, "ach_hold")["labels"]


def test_altered_document_is_evidence_missing():
    loaded = inputs()
    altered = tuple(DocumentFile(d.document_ref, "0" * 64) if "REQ-1001" in d.document_ref else d
                    for d in loaded.documents)
    out = {c["request_id"]: c for c in validate(Inputs(loaded.requests, loaded.change_events, loaded.evidence,
                                                       loaded.input_fingerprint, altered), parse(RAW_RULESET))}
    f = field(out["REQ-1001"], "settlement_routing")
    assert out["REQ-1001"]["verdict"] == "EXCEPTION" and codes(f) == ["EVIDENCE_MISSING"]
    assert "altered" in f["findings"][0]["detail"]


# --- requirement 14: change one rule in config, rerun, see different behaviour ---------------------

def test_removing_zero_pad_flips_req_1001_with_exact_findings():
    raw = copy.deepcopy(RAW_RULESET)
    raw["fields"]["settlement_routing"]["normalise"] = ["trim", "digits_only"]
    cases = run(raw)
    case = cases["REQ-1001"]
    assert case["verdict"] == "EXCEPTION"
    f = field(case, "settlement_routing")
    assert sorted(codes(f)) == ["INVALID_FORMAT", "OLD_VALUE_MISMATCH", "VALUE_MISMATCH"]
    (bad_format,) = [x for x in f["findings"] if x["code"] == "INVALID_FORMAT"]
    assert bad_format["side"] == "actual"
    assert f["actual"]["normalised"] == "0121000248" and f["expected"]["normalised"] == "121000248"
    # the replay shows other cases gaining findings too (a person judges that)
    assert "OLD_VALUE_MISMATCH" in codes(field(cases["REQ-1005"], "settlement_routing"))
    assert case["ruleset_hash"] != run()["REQ-1001"]["ruleset_hash"]
