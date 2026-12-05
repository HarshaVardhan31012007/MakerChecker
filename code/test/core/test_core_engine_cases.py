"""Every reason code and the Core rows of the edge-case catalogue (AGENTS.md 9, 10), on synthetic input.

All rows here are TEST DATA built in code. When unsure the answer is an exception or INCOMPLETE,
never PASS.
"""

from __future__ import annotations

import copy
import random
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from mcv.core.engine import validate
from mcv.core.model import ChangeEvent, DocumentFile, EvidenceRow, Inputs, RequestRow
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")
RULESET = parse(RAW)
SHA = "a" * 64


def req(line, field="ACH_HOLD", label=None, old="N", new="Y", rid="REQ-1", cust="C-1", action="UPDATE",
        evidence="0", second="0", order=None):
    return RequestRow(str(line), rid, cust, field, label or field, action, old, new, "", "1", second, evidence,
                      order or str(line))


def ev(eid, field="ACH_HOLD", old="N", new="Y", rid="REQ-1", cust="C-1", action="UPDATE", ref=None,
       at=None):
    return ChangeEvent(str(eid), rid, ref if ref is not None else rid.replace("REQ", "Request"), cust, field, action,
                       old, new, at or f"2026-01-01T10:{int(eid):02d}:00Z")


def routing_req(line=1, new="121000248", old="011000015", **kw):
    return req(line, "Settlement Rate", "Setl Rt", old=old, new=new, evidence="1", **kw)


def routing_ev(eid=1, new="121000248", old="011000015", **kw):
    return ev(eid, "Setl Rt", old=old, new=new, **kw)


def doc(line=1, rid="REQ-1", ref=None, sha=SHA):
    return EvidenceRow(rid, str(line), ref or f"DOC-{rid}-{line}", sha)


def run(requests=(), events=(), evidence=(), documents=None, ruleset=RULESET):
    docs = None if documents is None else tuple(documents)
    return validate(Inputs(tuple(requests), tuple(events), tuple(evidence), "", docs), ruleset)


def one(**kw):
    (case,) = run(**kw)
    return case


def field(case, name):
    (found,) = [f for f in case["fields"] if f["field"] == name]
    return found


def codes(item):
    return sorted(f["code"] for f in item["findings"])


def case_codes(case):
    return sorted(f["code"] for f in case["case_findings"])


def test_clean_case_passes():
    case = one(requests=[req(1)], events=[ev(1)])
    assert case["verdict"] == "PASS" and field(case, "ach_hold")["result"] == "PASS"


# --- the eight codes without a sample case ------------------------------------------------------

def test_old_value_mismatch():
    case = one(requests=[req(1, old="N")], events=[ev(1, old="Y", new="Y")])
    assert codes(field(case, "ach_hold")) == ["OLD_VALUE_MISMATCH"] and case["verdict"] == "EXCEPTION"


def test_old_value_check_can_be_switched_off_by_the_ruleset():
    raw = copy.deepcopy(RAW)
    raw["policies"]["old_value_must_match"] = "false"
    case = one(requests=[req(1, old="N")], events=[ev(1, old="Y")], ruleset=parse(raw))
    assert case["verdict"] == "PASS" and "old_value" not in field(case, "ach_hold")["checks_run"]


def test_invalid_format_on_the_actual_side():
    case = one(requests=[routing_req()], events=[routing_ev(new="121000249")], evidence=[doc()])
    f = field(case, "settlement_routing")
    assert codes(f) == ["INVALID_FORMAT", "VALUE_MISMATCH"]
    assert [x["side"] for x in f["findings"] if x["code"] == "INVALID_FORMAT"] == ["actual"]


def test_invalid_format_on_the_expected_side_flags_the_approval():
    case = one(requests=[routing_req(new="121000249")], events=[routing_ev(new="121000249")], evidence=[doc()])
    f = field(case, "settlement_routing")
    assert codes(f) == ["INVALID_FORMAT", "INVALID_FORMAT"]
    assert sorted(x["side"] for x in f["findings"]) == ["actual", "expected"]


@pytest.mark.parametrize("value", ["1.21E+08", "１２１000248", "1121000248"])
def test_excel_and_unicode_and_surplus_digits_are_invalid_format(value):
    case = one(requests=[routing_req()], events=[routing_ev(new=value)], evidence=[doc()])
    assert "INVALID_FORMAT" in codes(field(case, "settlement_routing")) and case["verdict"] == "EXCEPTION"


def test_multiple_changes_for_one_field():
    case = one(requests=[req(1)], events=[ev(1, new="N"), ev(2, old="N", new="Y")])
    f = field(case, "ach_hold")
    assert "MULTIPLE_CHANGES" in codes(f) and case["verdict"] == "EXCEPTION"
    assert "identical" not in f["findings"][0]["detail"]


def test_identical_event_sent_twice_is_multiple_changes_noting_identical_rows():
    case = one(requests=[req(1)], events=[ev(1), ev(1)])
    (multi,) = [x for x in field(case, "ach_hold")["findings"] if x["code"] == "MULTIPLE_CHANGES"]
    assert "identical" in multi["detail"]


def test_changed_and_changed_back_is_multiple_changes():
    case = one(requests=[req(1)], events=[ev(1, old="N", new="Y"), ev(2, old="Y", new="N"), ev(3, old="N", new="Y")])
    assert "MULTIPLE_CHANGES" in codes(field(case, "ach_hold"))


def test_two_request_rows_for_one_field():
    case = one(requests=[req(1), req(2)], events=[ev(1)])
    assert "MULTIPLE_CHANGES" in codes(field(case, "ach_hold")) and case["verdict"] == "EXCEPTION"


def test_unknown_field_in_the_log():
    case = one(requests=[req(1)], events=[ev(1), ev(2, field="FAX_NUMBER", old="1", new="2")])
    f = field(case, "FAX_NUMBER")
    assert codes(f) == ["UNKNOWN_FIELD"] and f["expected"] is None and case["verdict"] == "EXCEPTION"
    assert case["summary"]["unrequested"] == 1


def test_unknown_field_in_the_request():
    case = one(requests=[req(1), req(2, field="FAX_NUMBER")], events=[ev(1)])
    assert codes(field(case, "FAX_NUMBER")) == ["UNKNOWN_FIELD"] and case["verdict"] == "EXCEPTION"


def test_look_alike_letters_never_map():
    case = one(requests=[req(1)], events=[ev(1, field="АCH_HOLD")])        # Cyrillic А
    assert case["verdict"] == "EXCEPTION"
    assert codes(field(case, "АCH_HOLD")) == ["UNKNOWN_FIELD"]
    assert codes(field(case, "ach_hold")) == ["NOT_IMPLEMENTED"]


def test_invisible_characters_in_names_are_removed():
    case = one(requests=[req(1)], events=[ev(1, field="​ACH_HOLD ")])
    assert case["verdict"] == "PASS"


@pytest.mark.parametrize("code", ["02", "Fax", "mail", ""])
def test_unknown_value(code):
    case = one(requests=[req(1, "DELIVERY_METHOD", old="Email", new="Mail")],
               events=[ev(1, "DELIVERY_METHOD", old="03", new=code)])
    assert "UNKNOWN_VALUE" in codes(field(case, "delivery_method")) and case["verdict"] == "EXCEPTION"


def test_code_already_in_words_is_ok():
    case = one(requests=[req(1, "DELIVERY_METHOD", old="Email", new="Mail")],
               events=[ev(1, "DELIVERY_METHOD", old="Email", new="Mail")])
    assert case["verdict"] == "PASS"


@pytest.mark.parametrize("action", ["CHANGE", "MODIFY", "update", ""])
def test_unsupported_action_in_the_log(action):
    case = one(requests=[req(1)], events=[ev(1, action=action)])
    assert "UNSUPPORTED_ACTION" in codes(field(case, "ach_hold")) and case["verdict"] == "EXCEPTION"


def test_unsupported_action_in_the_request():
    case = one(requests=[req(1, action="REPLACE")], events=[ev(1)])
    assert "UNSUPPORTED_ACTION" in codes(field(case, "ach_hold"))


def test_action_differs_between_request_and_log():
    case = one(requests=[req(1, action="UPDATE")], events=[ev(1, action="DELETE", new="")])
    assert "UNSUPPORTED_ACTION" in codes(field(case, "ach_hold"))


def test_add_and_delete_semantics():
    assert one(requests=[req(1, action="ADD", old="")], events=[ev(1, action="ADD", old="")])["verdict"] == "PASS"
    bad_add = one(requests=[req(1, action="ADD", old="")], events=[ev(1, action="ADD", old="N")])
    assert "UNSUPPORTED_ACTION" in codes(field(bad_add, "ach_hold"))
    assert one(requests=[req(1, action="DELETE", new="")], events=[ev(1, action="DELETE", new="")])["verdict"] == "PASS"
    bad_delete = one(requests=[req(1, action="DELETE", new="")], events=[ev(1, action="DELETE", new="Y")])
    assert "UNSUPPORTED_ACTION" in codes(field(bad_delete, "ach_hold"))


def test_delete_checks_the_old_value():
    # A DELETE removes a value; if the system's starting value is not the one the request named,
    # something else was deleted. Never PASS.
    case = one(requests=[req(1, action="DELETE", old="N", new="")], events=[ev(1, action="DELETE", old="Y", new="")])
    f = field(case, "ach_hold")
    assert codes(f) == ["OLD_VALUE_MISMATCH"] and "old_value" in f["checks_run"]
    assert case["verdict"] == "EXCEPTION"


def test_clean_delete_counts_as_matched():
    case = one(requests=[req(1, action="DELETE", new="")], events=[ev(1, action="DELETE", new="")])
    assert case["verdict"] == "PASS" and case["summary"]["matched"] == 1


def test_key_conflict_wrong_customer_is_not_paired():
    case = one(requests=[req(1)], events=[ev(1, cust="C-2")])
    assert case_codes(case) == ["KEY_CONFLICT"] and case["verdict"] == "EXCEPTION"
    assert codes(field(case, "ach_hold")) == ["NOT_IMPLEMENTED"]


def test_key_conflict_request_reference_number_differs():
    case = one(requests=[req(1)], events=[ev(1, ref="Request-2")])
    assert case_codes(case) == ["KEY_CONFLICT"] and case["verdict"] == "EXCEPTION"


def test_request_reference_with_the_same_number_is_fine():
    assert one(requests=[req(1)], events=[ev(1, ref="Request-0001")])["verdict"] == "PASS"
    assert one(requests=[req(1)], events=[ev(1, ref="")])["verdict"] == "PASS"


def test_key_conflict_request_lines_name_two_customers():
    case = one(requests=[req(1), req(2, "DELIVERY_METHOD", old="Email", new="Mail", cust="C-9")],
               events=[ev(1), ev(2, "DELIVERY_METHOD", old="03", new="01")])
    assert "KEY_CONFLICT" in case_codes(case)


def test_input_rejected_when_code_and_label_name_different_fields():
    case = one(requests=[req(1, field="ACH_HOLD", label="Delivery Method")], events=[ev(1)])
    assert case["verdict"] == "INCOMPLETE" and case_codes(case) == ["INPUT_REJECTED"]


def test_input_rejected_when_a_line_id_repeats():
    case = one(requests=[req(1), req(1, "DELIVERY_METHOD", old="Email", new="Mail")], events=[ev(1)])
    assert case["verdict"] == "INCOMPLETE"


def test_input_rejected_when_an_event_id_names_two_different_events():
    case = one(requests=[req(1)], events=[ev(1), ev(1, new="N")])
    assert case["verdict"] == "INCOMPLETE"


# --- matching -----------------------------------------------------------------------------------

def test_request_with_no_events():
    case = one(requests=[req(1), req(2, "DELIVERY_METHOD", old="Email", new="Mail")])
    assert [codes(f) for f in case["fields"]] == [["NOT_IMPLEMENTED"], ["NOT_IMPLEMENTED"]]


def test_events_for_an_unknown_request_are_never_dropped():
    cases = run(requests=[req(1)], events=[ev(1), ev(2, rid="REQ-9", cust="C-9")])
    unknown = {c["request_id"]: c for c in cases}["REQ-9"]
    assert unknown["verdict"] == "EXCEPTION" and codes(field(unknown, "ach_hold")) == ["UNREQUESTED_CHANGE"]
    assert any("UNKNOWN REQUEST" in label for label in unknown["labels"])


def test_unrequested_change_with_no_effect_is_still_reported():
    case = one(requests=[req(1)], events=[ev(1), ev(2, "DELIVERY_METHOD", old="01", new="01")])
    f = field(case, "delivery_method")
    assert codes(f) == ["UNREQUESTED_CHANGE"] and "no effect" in f["findings"][0]["detail"]


def test_request_for_the_value_it_already_has_still_needs_an_event():
    case = one(requests=[req(1, old="Y", new="Y")])
    assert codes(field(case, "ach_hold")) == ["NOT_IMPLEMENTED"]


def test_event_order_never_changes_the_verdict():
    requests = [req(1), req(2, "DELIVERY_METHOD", old="Email", new="Mail"), routing_req(3)]
    events = [ev(1), ev(2, "DELIVERY_METHOD", old="03", new="01"), routing_ev(3), ev(4, "ACH_HOLD", old="Y", new="N")]
    base = run(requests, events, [doc(3)])
    for seed in range(5):
        shuffled = events[:]
        random.Random(seed).shuffle(shuffled)
        assert run(requests, shuffled, [doc(3)]) == base


def test_an_unrelated_request_changes_no_other_result():
    alone = run([req(1)], [ev(1)])
    both = run([req(1), req(1, rid="REQ-2", cust="C-2")], [ev(1), ev(1, rid="REQ-2", cust="C-2", new="N")])
    assert {c["request_id"]: c for c in both}["REQ-1"] == alone[0]


# --- values -------------------------------------------------------------------------------------

def test_case_differs_without_a_case_step_is_value_mismatch():
    raw = copy.deepcopy(RAW)
    raw["fields"]["ach_hold"]["normalise"] = ["trim"]
    case = one(requests=[req(1)], events=[ev(1, new="y")], ruleset=parse(raw))
    assert codes(field(case, "ach_hold")) == ["VALUE_MISMATCH"]
    assert one(requests=[req(1)], events=[ev(1, new="y")])["verdict"] == "PASS"     # baseline has `upper`


def test_spaces_and_dashes_inside_a_routing_number():
    case = one(requests=[routing_req()], events=[routing_ev(new="121-000-248", old="011 000 015")], evidence=[doc()])
    assert case["verdict"] == "PASS"


def test_changing_one_requested_value_affects_only_that_field():
    requests = [req(1), req(2, "DELIVERY_METHOD", old="Email", new="Mail")]
    events = [ev(1), ev(2, "DELIVERY_METHOD", old="03", new="01")]
    case = one(requests=[req(1), replace(requests[1], new_value="Email")], events=events)
    assert codes(field(case, "delivery_method")) == ["VALUE_MISMATCH"] and codes(field(case, "ach_hold")) == []


@settings(max_examples=200, database=None)
@given(st.text(min_size=1, max_size=20))
def test_a_random_unknown_field_never_passes(name):
    case = one(requests=[req(1)], events=[ev(1), ev(2, field=name, old="a", new="b")])
    known = {"ACH_HOLD", "ACH Hold", "DELIVERY_METHOD", "Delivery Method", "Settlement Rate", "Setl Rt"}
    if name.strip("​‌‍⁠﻿᠎  \t\r\n\x0b\x0c\x1c\x1d\x1e\x1f\x85  "
                  "              　") \
            not in known:
        assert case["verdict"] == "EXCEPTION"


# --- evidence -----------------------------------------------------------------------------------

def test_evidence_linked_to_the_wrong_line_is_missing():
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc(line=2)])
    assert codes(field(case, "settlement_routing")) == ["EVIDENCE_MISSING"]


def test_evidence_linked_to_the_wrong_request_is_missing():
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc(rid="REQ-2")])
    assert codes(field(case, "settlement_routing")) == ["EVIDENCE_MISSING"]


@pytest.mark.parametrize("ref", ["../secret.txt", "/etc/passwd", "http://x/doc", "a\\b", "docs/../x", "./x", " "])
def test_unsafe_document_reference_is_refused(ref):
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc(ref=ref)])
    f = field(case, "settlement_routing")
    assert codes(f) == ["EVIDENCE_MISSING"] and f["evidence"][0]["status"] == "refused"


def test_register_fingerprint_must_be_a_sha256():
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc(sha="not-a-hash")])
    assert codes(field(case, "settlement_routing")) == ["EVIDENCE_MISSING"]


def test_two_documents_for_one_field_ok_if_one_is_valid_and_both_listed():
    case = one(requests=[routing_req()], events=[routing_ev()],
               evidence=[doc(ref="DOC-A"), doc(ref="DOC-B")], documents=[DocumentFile("DOC-B", SHA)])
    f = field(case, "settlement_routing")
    assert codes(f) == [] and [d["status"] for d in f["evidence"]] == ["altered", "valid"]


def test_document_file_missing_when_files_are_checked():
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc()],
               documents=[DocumentFile("OTHER", SHA)])
    f = field(case, "settlement_routing")
    assert codes(f) == ["EVIDENCE_MISSING"] and "not found" in f["findings"][0]["detail"]


def test_documents_checked_and_none_found_is_evidence_missing():
    # An empty list of fingerprints means the files were checked and none was found:
    # the register is not trusted then. Only "not checked" (None) falls back to the register.
    case = one(requests=[routing_req()], events=[routing_ev()], evidence=[doc()], documents=[])
    f = field(case, "settlement_routing")
    assert codes(f) == ["EVIDENCE_MISSING"] and "not found" in f["findings"][0]["detail"]
    assert "UNVERIFIED: document files not checked" not in f["labels"]


def test_documents_not_checked_trusts_the_register_and_says_so():
    f = field(one(requests=[routing_req()], events=[routing_ev()], evidence=[doc()]), "settlement_routing")
    assert codes(f) == [] and "UNVERIFIED: document files not checked" in f["labels"]


def test_request_can_ask_for_evidence_the_ruleset_does_not():
    case = one(requests=[req(1, evidence="1")], events=[ev(1)])
    f = field(case, "ach_hold")
    assert codes(f) == ["EVIDENCE_MISSING"] and f["findings"][0]["rule"] == "request.evidence_required"


def test_ruleset_cannot_waive_evidence_the_request_asks_for():
    raw = copy.deepcopy(RAW)
    raw["fields"]["settlement_routing"]["evidence_required"] = "false"
    case = one(requests=[routing_req()], events=[routing_ev()], ruleset=parse(raw))
    assert codes(field(case, "settlement_routing")) == ["EVIDENCE_MISSING"]


@pytest.mark.parametrize("flag", ["2", "maybe", "Y", "TRUE"])
def test_unrecognised_evidence_flag_counts_as_required(flag):
    case = one(requests=[req(1, evidence=flag)], events=[ev(1)])
    assert codes(field(case, "ach_hold")) == ["EVIDENCE_MISSING"]


# --- checkers (I5) ------------------------------------------------------------------------------

@pytest.mark.parametrize("flag, expected", [("0", 1), ("1", 2), ("?", 2), ("", 1)])
def test_second_approval_raises_required_checkers(flag, expected):
    assert one(requests=[req(1, second=flag)], events=[ev(1)])["required_checkers"] == expected


def test_ruleset_min_checkers_applies_and_can_only_add():
    raw = copy.deepcopy(RAW)
    raw["policies"]["min_checkers"] = "3"
    assert one(requests=[req(1, second="1")], events=[ev(1)], ruleset=parse(raw))["required_checkers"] == 3


# --- contract shape -----------------------------------------------------------------------------

def test_pass_if_and_only_if_no_findings_and_match_never_a_finding():
    cases = run([req(1), routing_req(2), req(3, "DELIVERY_METHOD", old="Email", new="Mail")],
                [ev(1), routing_ev(2, new="091000019"), ev(3, "FAX", old="1", new="2")], [doc(2)])
    for case in cases:
        for f in case["fields"]:
            assert (f["result"] == "PASS") == (not f["findings"])
            assert all(x["code"] != "MATCH" for x in f["findings"])
            assert all(x["reason"] and x["rule"] for x in f["findings"])


def test_messages_reword_reasons():
    raw = copy.deepcopy(RAW)
    raw["messages"] = {"VALUE_MISMATCH": "Different from the approval"}
    case = one(requests=[req(1)], events=[ev(1, new="N")], ruleset=parse(raw))
    assert field(case, "ach_hold")["findings"][0]["reason"] == "Different from the approval"


def test_engine_refuses_unparsed_rulesets():
    with pytest.raises(TypeError):
        validate(Inputs((), (), ()), RAW)
