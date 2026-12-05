"""Contracts (AGENTS.md 9): engine output validates; samples stay in sync; frozen fields never vanish."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.core.model import ChangeEvent, Inputs, RequestRow
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
CONTRACTS = ROOT / "code" / "contracts"
SCHEMAS = {p.name.removesuffix(".schema.json"): json.loads(p.read_text()) for p in CONTRACTS.glob("*.schema.json")}
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")

# Snapshot of every field each contract has ever required. Additions only: removing or renaming one fails.
FROZEN = {
    "field_result": ["contract_version", "field", "result", "checks_run", "findings", "expected", "actual", "steps", "labels"],
    "case_result": ["contract_version", "request_id", "customer_id", "verdict", "required_checkers", "summary", "fields",
                    "case_findings", "labels", "engine_version", "ruleset_version", "ruleset_hash", "input_hash"],
    "decision": ["contract_version", "run_id", "result_hash", "checker", "decision", "decided_at"],
    "audit_entry": ["seq", "at", "actor", "actor_type", "action", "object", "details_hash", "prev", "entry"],
    "proposal": ["proposal_id", "author", "base_ruleset_hash", "proposed_ruleset_hash", "changes", "direction", "state",
                 "created_at"],
}
OPTIONAL = {"case_result": ["run_id", "status", "ruleset_state", "engine_hash", "result_hash"],
            "proposal": ["replay", "reviewer"], "decision": ["note"], "field_result": ["evidence"]}


def check(value, schema, path="$"):
    """Validate the JSON Schema subset these contracts use."""
    if "$ref" in schema:
        return check(value, SCHEMAS[schema["$ref"]], path)
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        names = {"object": dict, "array": list, "string": str, "null": type(None)}
        ok = any((k == "integer" and isinstance(value, int) and not isinstance(value, bool)) or
                 (k in names and isinstance(value, names[k])) for k in kinds)
        assert ok, f"{path}: {value!r} is not {kinds}"
    if value is None:
        return
    if "const" in schema:
        assert value == schema["const"], path
    if "enum" in schema:
        assert value in schema["enum"], f"{path}: {value!r} not in {schema['enum']}"
    if isinstance(value, str):
        assert len(value) >= schema.get("minLength", 0), path
        if "pattern" in schema:
            assert re.search(schema["pattern"], value), f"{path}: {value!r} !~ {schema['pattern']}"
    if isinstance(value, int) and "minimum" in schema:
        assert value >= schema["minimum"], path
    if isinstance(value, dict):
        for key in schema.get("required", []):
            assert key in value, f"{path}: missing {key}"
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                check(value[key], sub, f"{path}.{key}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            check(item, schema["items"], f"{path}[{i}]")


def sample_cases():
    inputs = load_inputs({"default": ROOT / "docs/Data and FAQs",
                          "evidence": ROOT / "code/data/simulated/evidence_register.csv"}, RAW["sources"])
    return validate(inputs, parse(RAW))


def test_every_contract_has_a_schema():
    assert sorted(SCHEMAS) == sorted(FROZEN)


@pytest.mark.parametrize("name", sorted(FROZEN))
def test_frozen_fields_are_still_required(name):
    assert set(FROZEN[name]) <= set(SCHEMAS[name]["required"]), "a frozen field was removed or renamed"
    for key in FROZEN[name] + OPTIONAL.get(name, []):
        assert key in SCHEMAS[name]["properties"], key


def test_engine_output_validates_for_the_sample_cases():
    for case in sample_cases():
        check(case, SCHEMAS["case_result"])


def test_engine_output_validates_for_odd_cases():
    rows = (RequestRow("1", "R", "C", "ACH_HOLD", "ACH Hold", "UPDATE", "N", "Y"),
            RequestRow("2", "R", "C", "FAX", "FAX", "MODIFY", "", "1"))
    events = (ChangeEvent("1", "R", "X-2", "C", "ACH_HOLD", "BOGUS", "N", "Y", "t"),
              ChangeEvent("2", "Q", "", "D", "??", "UPDATE", "a", "b", "t"),
              ChangeEvent("3", "R", "", "OTHER", "ACH_HOLD", "UPDATE", "N", "Y", "t"))
    for case in validate(Inputs(rows, events, ()), parse(RAW)):
        check(case, SCHEMAS["case_result"])


def test_samples_match_the_engine():
    cases = {c["request_id"]: c for c in sample_cases()}
    if os.environ.get("MCV_WRITE_SAMPLES") == "1":    # regenerate: MCV_WRITE_SAMPLES=1 pytest this file
        for rid, case in cases.items():
            (CONTRACTS / "samples" / f"{rid}.json").write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n")
    files = sorted((CONTRACTS / "samples").glob("REQ-*.json"))
    assert [f.stem for f in files] == sorted(cases)
    for f in files:
        assert json.loads(f.read_text()) == cases[f.stem], f.name


def test_example_decision_audit_entry_and_proposal_validate():
    h = "sha256:" + "0" * 64
    check({"contract_version": 1, "run_id": "r-1", "result_hash": h, "checker": {"user": "u-1", "staff_id": "NAC905"},
           "decision": "INVESTIGATE", "note": "x", "decided_at": "2026-12-05T21:14:03Z"}, SCHEMAS["decision"])
    check({"seq": 1, "at": "2026-12-05T21:14:03Z", "actor": "u-1", "actor_type": "person", "action": "DECISION_RECORDED",
           "object": "REQ-1002", "details_hash": h, "prev": "genesis", "entry": "hmac:" + "1" * 64}, SCHEMAS["audit_entry"])
    check({"proposal_id": "P-1", "author": {"user": "u-1", "staff_id": "NAC950", "actor_type": "person"},
           "base_ruleset_hash": h, "proposed_ruleset_hash": h, "changes": [{"path": "policies.min_checkers", "from": "1",
           "to": "2", "direction": "STRICTER"}], "direction": "STRICTER", "state": "PROPOSED", "created_at": "t"},
          SCHEMAS["proposal"])
    with pytest.raises(AssertionError):
        check({"contract_version": 1}, SCHEMAS["decision"])
