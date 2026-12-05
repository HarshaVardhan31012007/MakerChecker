"""Phase 2 metamorphic tests for the 6 validation invariants (Architecture v2, p. 55).

Invariants verified against mcv.core.engine.validate + mcv.adapters.load_inputs:
1. Shuffling the order of change events changes no verdict or result_hash.
2. Adding an unrelated request changes no other request's result.
3. Renaming a source column and updating its mapping gives identical results.
4. Adding an alias that nothing uses changes nothing.
5. Altering one requested value turns that field, and only that field, into VALUE_MISMATCH.
6. Removing one change event from a passing case turns that field, and only that field, into NOT_IMPLEMENTED.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import random
from dataclasses import replace
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.core.model import ChangeEvent, DocumentFile, Inputs, RequestRow
from mcv.rules.loader import load_strict_file
from mcv.rules.schema import parse as parse_ruleset

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DATA = REPO_ROOT / "docs" / "Data and FAQs"
SIMULATED = REPO_ROOT / "code" / "data" / "simulated"
RAW_RULESET = load_strict_file(REPO_ROOT / "code" / "config" / "ruleset.yaml")


def _baseline_inputs() -> Inputs:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    docs = tuple(
        DocumentFile(
            row.document_ref,
            hashlib.sha256((SIMULATED / row.document_ref).read_bytes()).hexdigest(),
        )
        for row in loaded.evidence
    )
    return Inputs(
        loaded.requests,
        loaded.change_events,
        loaded.evidence,
        loaded.input_fingerprint,
        docs,
    )


def _by_id(results: list[dict]) -> dict[str, dict]:
    return {case["request_id"]: case for case in results}


def _strip_hashes_and_sources(case: dict) -> dict:
    """Compare semantic verdict, summary, and field findings (ignoring ruleset/input hashes)."""
    return {
        "request_id": case["request_id"],
        "verdict": case["verdict"],
        "summary": case["summary"],
        "case_findings": [f["code"] for f in case["case_findings"]],
        "fields": [
            {
                "field": fld["field"],
                "result": fld["result"],
                "codes": [f["code"] for f in fld["findings"]],
            }
            for fld in case["fields"]
        ],
    }


def test_m1_shuffling_change_events_changes_no_verdict() -> None:
    base = _baseline_inputs()
    ruleset = parse_ruleset(RAW_RULESET)
    expected = _by_id(validate(base, ruleset))

    for seed in (1, 7, 42, 99):
        events = list(base.change_events)
        random.Random(seed).shuffle(events)
        shuffled_inputs = replace(base, change_events=tuple(events))
        actual = _by_id(validate(shuffled_inputs, ruleset))

        assert sorted(actual) == sorted(expected)
        for rid in expected:
            assert actual[rid] == expected[rid]


def test_m2_adding_unrelated_request_changes_no_other_result() -> None:
    base = _baseline_inputs()
    ruleset = parse_ruleset(RAW_RULESET)
    expected = _by_id(validate(base, ruleset))

    extra_req = RequestRow(
        line_id="999",
        request_id="REQ-9999",
        customer_id="CUST-9999",
        field_code="ACH_HOLD",
        field_label="ACH Hold",
        action="UPDATE",
        old_value="N",
        new_value="Y",
        data_type="BOOLEAN",
        required="1",
        second_approval="0",
        evidence_required="0",
        order="1",
        source_file="extra.csv",
        source_row=1,
    )
    extra_evt = ChangeEvent(
        event_id="999",
        request_id="REQ-9999",
        request_ref="Request-9999",
        customer_id="CUST-9999",
        field="ACH_HOLD",
        action="UPDATE",
        old_value="N",
        new_value="Y",
        at="2026-01-10T10:00:00Z",
        source_file="extra_log.csv",
        source_row=1,
    )
    augmented = replace(
        base,
        requests=base.requests + (extra_req,),
        change_events=base.change_events + (extra_evt,),
    )
    actual = _by_id(validate(augmented, ruleset))

    assert "REQ-9999" in actual
    assert actual["REQ-9999"]["verdict"] == "PASS"
    for rid, base_case in expected.items():
        assert _strip_hashes_and_sources(actual[rid]) == _strip_hashes_and_sources(base_case)


def test_m3_renaming_source_column_and_updating_mapping_gives_identical_results(
    tmp_path: Path,
) -> None:
    base = _baseline_inputs()
    expected = _by_id(validate(base, parse_ruleset(RAW_RULESET)))

    # Write REQ-1001..REQ-1005 requests to CSV with a renamed column:
    # 'requested_value' -> 'approved_target_val'
    renamed_req_csv = tmp_path / "renamed_requests.csv"
    with renamed_req_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "request_change_id",
                "request_id",
                "customer_id",
                "field_code",
                "field_label",
                "change_action",
                "current_value",
                "approved_target_val",
                "data_type",
                "is_required",
                "secondary_approval_required",
                "supporting_document_required",
                "sequence_number",
            ]
        )
        for r in base.requests:
            writer.writerow(
                [
                    r.line_id,
                    r.request_id,
                    r.customer_id,
                    r.field_code,
                    r.field_label,
                    r.action,
                    r.old_value,
                    r.new_value,
                    r.data_type,
                    r.required,
                    r.second_approval,
                    r.evidence_required,
                    r.order,
                ]
            )

    renamed_rules = copy.deepcopy(RAW_RULESET)
    renamed_rules["sources"]["request"]["file"] = "renamed_requests.csv"
    renamed_rules["sources"]["request"]["format"] = "csv"
    renamed_rules["sources"]["request"]["columns"]["new_value"] = "approved_target_val"

    reloaded = load_inputs(
        {
            "request": renamed_req_csv,
            "change_log": DOCS_DATA / "actual-changes-done.md",
            "evidence": SIMULATED / "evidence_register.csv",
        },
        renamed_rules["sources"],
    )
    reloaded = replace(reloaded, documents=base.documents)
    actual = _by_id(validate(reloaded, parse_ruleset(renamed_rules)))

    for rid, base_case in expected.items():
        assert _strip_hashes_and_sources(actual[rid]) == _strip_hashes_and_sources(base_case)


def test_m4_adding_unused_alias_changes_nothing() -> None:
    base = _baseline_inputs()
    expected = _by_id(validate(base, parse_ruleset(RAW_RULESET)))

    modified = copy.deepcopy(RAW_RULESET)
    modified["fields"]["settlement_routing"]["aliases"].append("Unused Legacy Routing Label")
    actual = _by_id(validate(base, parse_ruleset(modified)))

    for rid, base_case in expected.items():
        assert _strip_hashes_and_sources(actual[rid]) == _strip_hashes_and_sources(base_case)


def test_m5_altering_one_requested_value_turns_only_that_field_to_value_mismatch() -> None:
    base = _baseline_inputs()
    ruleset = parse_ruleset(RAW_RULESET)

    # Confirm REQ-1001 starts as PASS.
    before = _by_id(validate(base, ruleset))["REQ-1001"]
    assert before["verdict"] == "PASS"

    # Perturb REQ-1001's settlement_routing requested_value to a different valid ABA number.
    perturbed_reqs = tuple(
        replace(r, new_value="091000019")
        if (r.request_id == "REQ-1001" and r.field_code == "Settlement Rate")
        else r
        for r in base.requests
    )
    after = _by_id(validate(replace(base, requests=perturbed_reqs), ruleset))["REQ-1001"]

    assert after["verdict"] == "EXCEPTION"
    for fld in after["fields"]:
        if fld["field"] == "settlement_routing":
            assert fld["result"] == "EXCEPTION"
            assert [f["code"] for f in fld["findings"]] == ["VALUE_MISMATCH"]
        else:
            assert fld["result"] == "PASS"
            assert fld["findings"] == []


def test_m6_removing_one_change_event_turns_only_that_field_to_not_implemented() -> None:
    base = _baseline_inputs()
    ruleset = parse_ruleset(RAW_RULESET)

    # Confirm REQ-1001 starts as PASS.
    before = _by_id(validate(base, ruleset))["REQ-1001"]
    assert before["verdict"] == "PASS"

    # Remove REQ-1001's ACH_HOLD change event.
    reduced_events = tuple(
        ev
        for ev in base.change_events
        if not (ev.request_id == "REQ-1001" and ev.field == "ACH_HOLD")
    )
    assert len(reduced_events) == len(base.change_events) - 1

    after = _by_id(validate(replace(base, change_events=reduced_events), ruleset))["REQ-1001"]

    assert after["verdict"] == "EXCEPTION"
    for fld in after["fields"]:
        if fld["field"] == "ach_hold":
            assert fld["result"] == "EXCEPTION"
            assert [f["code"] for f in fld["findings"]] == ["NOT_IMPLEMENTED"]
        else:
            assert fld["result"] == "PASS"
            assert fld["findings"] == []
