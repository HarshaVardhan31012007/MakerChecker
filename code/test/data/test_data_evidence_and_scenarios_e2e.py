"""End-to-end tests running simulated evidence and REQ-2001..REQ-2009 through Core."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.core.model import DocumentFile, Inputs
from mcv.rules.loader import load_strict_file
from mcv.rules.schema import parse as parse_ruleset

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DATA = REPO_ROOT / "docs" / "Data and FAQs"
SIMULATED = REPO_ROOT / "code" / "data" / "simulated"
SCENARIOS = REPO_ROOT / "code" / "test" / "fixtures" / "scenarios"
RAW_RULESET = load_strict_file(REPO_ROOT / "code" / "config" / "ruleset.yaml")


def _all_codes(case: dict) -> set[str]:
    found = {f["code"] for f in case["case_findings"]}
    for fld in case["fields"]:
        for f in fld["findings"]:
            found.add(f["code"])
    return found


def test_simulated_evidence_docs_match_register_sha256_and_omit_req_1005() -> None:
    with (SIMULATED / "evidence_register.csv").open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    assert len(rows) == 4
    req_ids = {r["request_id"] for r in rows}
    assert req_ids == {"REQ-1001", "REQ-1002", "REQ-1003", "REQ-1004"}
    assert "REQ-1005" not in req_ids

    for row in rows:
        assert row["synthetic_flag"] == "Y"
        doc_path = SIMULATED / row["document_ref"]
        assert doc_path.is_file(), f"Missing simulated stub doc: {doc_path}"
        actual_sha = hashlib.sha256(doc_path.read_bytes()).hexdigest()
        assert actual_sha == row["sha256"] == row["expected_sha256"]


def test_evidence_document_tampering_or_absence_flips_req_1001_to_evidence_missing() -> None:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    ruleset = parse_ruleset(RAW_RULESET)

    valid_docs = tuple(
        DocumentFile(
            row.document_ref,
            hashlib.sha256((SIMULATED / row.document_ref).read_bytes()).hexdigest(),
        )
        for row in loaded.evidence
    )
    ok_cases = {c["request_id"]: c for c in validate(replace(loaded, documents=valid_docs), ruleset)}
    assert ok_cases["REQ-1001"]["verdict"] == "PASS"

    # Tamper with DOC-2001's SHA-256 -> REQ-1001 must flip to EXCEPTION (EVIDENCE_MISSING).
    tampered_docs = tuple(
        DocumentFile(d.document_ref, "0" * 64) if "REQ-1001" in d.document_ref else d
        for d in valid_docs
    )
    tampered_cases = {
        c["request_id"]: c for c in validate(replace(loaded, documents=tampered_docs), ruleset)
    }
    assert tampered_cases["REQ-1001"]["verdict"] == "EXCEPTION"
    assert "EVIDENCE_MISSING" in _all_codes(tampered_cases["REQ-1001"])

    # Omit DOC-2001 from documents tuple -> REQ-1001 must also flip to EVIDENCE_MISSING.
    missing_doc = tuple(d for d in valid_docs if "REQ-1001" not in d.document_ref)
    missing_cases = {
        c["request_id"]: c for c in validate(replace(loaded, documents=missing_doc), ruleset)
    }
    assert missing_cases["REQ-1001"]["verdict"] == "EXCEPTION"
    assert "EVIDENCE_MISSING" in _all_codes(missing_cases["REQ-1001"])


@pytest.mark.parametrize(
    ("request_id", "expected_code"),
    [
        ("REQ-2001", "OLD_VALUE_MISMATCH"),
        ("REQ-2002", "INVALID_FORMAT"),
        ("REQ-2003", "INVALID_FORMAT"),
        ("REQ-2004", "MULTIPLE_CHANGES"),
        ("REQ-2005", "UNKNOWN_FIELD"),
        ("REQ-2006", "UNKNOWN_VALUE"),
        ("REQ-2007", "UNSUPPORTED_ACTION"),
        ("REQ-2008", "KEY_CONFLICT"),
        ("REQ-2009", "KEY_CONFLICT"),
    ],
)
def test_uncovered_reason_code_scenarios_validated_end_to_end_by_core(
    request_id: str, expected_code: str
) -> None:
    csv_sources = {
        key: {**spec, "format": "csv"} for key, spec in RAW_RULESET["sources"].items()
    }
    loaded = load_inputs(
        {
            "request": SCENARIOS / "source_request_extra.csv",
            "change_log": SCENARIOS / "change_log_extra.csv",
            "evidence": SCENARIOS / "evidence_register_extra.csv",
        },
        csv_sources,
    )
    # Run through the real Core validation engine.
    cases = {c["request_id"]: c for c in validate(loaded, parse_ruleset(RAW_RULESET))}

    case = cases[request_id]
    assert case["verdict"] == "EXCEPTION"
    assert expected_code in _all_codes(case), (
        f"Expected {expected_code} in {request_id}, got {_all_codes(case)}"
    )


def test_evidence_refuses_path_traversal_and_malformed_sha256() -> None:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    ruleset = parse_ruleset(RAW_RULESET)

    # 1. Path traversal in document_ref -> refused -> EVIDENCE_MISSING
    traversal_ev = tuple(
        replace(e, document_ref="../../etc/passwd") if e.request_id == "REQ-1001" else e
        for e in loaded.evidence
    )
    c1 = {c["request_id"]: c for c in validate(replace(loaded, evidence=traversal_ev), ruleset)}
    assert c1["REQ-1001"]["verdict"] == "EXCEPTION"
    assert "EVIDENCE_MISSING" in _all_codes(c1["REQ-1001"])

    # 2. Malformed / non-SHA-256 hash in register -> refused -> EVIDENCE_MISSING
    bad_sha_ev = tuple(
        replace(e, document_sha256="not-a-sha256") if e.request_id == "REQ-1001" else e
        for e in loaded.evidence
    )
    c2 = {c["request_id"]: c for c in validate(replace(loaded, evidence=bad_sha_ev), ruleset)}
    assert c2["REQ-1001"]["verdict"] == "EXCEPTION"
    assert "EVIDENCE_MISSING" in _all_codes(c2["REQ-1001"])


def test_evidence_wrong_line_id_does_not_satisfy_settlement_routing() -> None:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    ruleset = parse_ruleset(RAW_RULESET)

    # Re-assign REQ-1001's evidence from line_id='1' (settlement_routing) to line_id='2' (delivery_method).
    wrong_line_ev = tuple(
        replace(e, line_id="2") if e.request_id == "REQ-1001" else e
        for e in loaded.evidence
    )
    cases = {
        c["request_id"]: c for c in validate(replace(loaded, evidence=wrong_line_ev), ruleset)
    }
    assert cases["REQ-1001"]["verdict"] == "EXCEPTION"
    assert "EVIDENCE_MISSING" in _all_codes(cases["REQ-1001"])


def test_evidence_stricter_wins_and_unverified_documents_label() -> None:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    ruleset = parse_ruleset(RAW_RULESET)

    # load_inputs now fingerprints the register's documents, so its result counts as checked.
    assert loaded.documents is not None
    checked = {c["request_id"]: c for c in validate(loaded, ruleset)}
    routing_fld = next(f for f in checked["REQ-1001"]["fields"] if f["field"] == "settlement_routing")
    assert "UNVERIFIED: document files not checked" not in routing_fld["labels"]

    # Unverified label when Inputs.documents is not supplied (None: register trusted, files unchecked).
    no_docs_cases = {c["request_id"]: c for c in validate(replace(loaded, documents=None), ruleset)}
    routing_fld = next(
        f for f in no_docs_cases["REQ-1001"]["fields"] if f["field"] == "settlement_routing"
    )
    assert "UNVERIFIED: document files not checked" in routing_fld["labels"]

    # Request says supporting_document_required='0' on REQ-1005 settlement_routing,
    # but ruleset has evidence_required=True -> stricter wins -> still EVIDENCE_MISSING.
    zero_flag_reqs = tuple(
        replace(r, evidence_required="0")
        if (r.request_id == "REQ-1005" and r.field_code == "Settlement Rate")
        else r
        for r in loaded.requests
    )
    zero_cases = {
        c["request_id"]: c for c in validate(replace(loaded, requests=zero_flag_reqs), ruleset)
    }
    assert "EVIDENCE_MISSING" in _all_codes(zero_cases["REQ-1005"])

    # Ambiguous supporting_document_required='MAYBE' on ach_hold (where ruleset has evidence_required=False)
    # must fail safe and require evidence -> EVIDENCE_MISSING.
    ambiguous_reqs = tuple(
        replace(r, evidence_required="MAYBE")
        if (r.request_id == "REQ-1001" and r.field_code == "ACH_HOLD")
        else r
        for r in loaded.requests
    )
    ambig_cases = {
        c["request_id"]: c for c in validate(replace(loaded, requests=ambiguous_reqs), ruleset)
    }
    ach_fld = next(f for f in ambig_cases["REQ-1001"]["fields"] if f["field"] == "ach_hold")
    assert ach_fld["result"] == "EXCEPTION"
    assert [f["code"] for f in ach_fld["findings"]] == ["EVIDENCE_MISSING"]


@pytest.mark.parametrize(("request_id", "reason"), [
    ("REQ-2011", "routing_value_mismatch"),
    ("REQ-2012", "signature_unverified"),
    ("REQ-2014", "document_expired"),
    ("REQ-2015", "wrong_customer"),
    ("REQ-2016", "wrong_document_type"),
    ("REQ-2017", "late_upload"),
])
def test_document_policy_scenario(request_id, reason):
    raw = load_strict_file(REPO_ROOT / "code/config/ruleset-evidence.yaml")
    sources = {key: {**spec, "format": "csv"} for key, spec in raw["sources"].items()}
    inputs = load_inputs({
        "request": SCENARIOS / "source_request_extra.csv",
        "change_log": SCENARIOS / "change_log_extra.csv",
        "evidence": SCENARIOS / "evidence_register_extra.csv",
    }, sources)
    # Scenario files supply register metadata only. Hold file integrity constant
    # so the failing metadata rule must independently account for the exception.
    docs = tuple(DocumentFile(e.document_ref, e.document_sha256) for e in inputs.evidence)
    cases = {c["request_id"]: c for c in validate(replace(inputs, documents=docs), parse_ruleset(raw))}
    case = cases[request_id]
    assert case["verdict"] == "EXCEPTION"
    findings = [f for field in case["fields"] for f in field["findings"]]
    assert any(f["code"] == "EVIDENCE_MISSING" and reason in f["detail"] for f in findings)
    secondary = {"REQ-2011": "VALUE_MISMATCH", "REQ-2015": "KEY_CONFLICT"}
    if request_id in secondary:
        assert any(f["code"] == secondary[request_id] and f["rule"] == f"evidence.{reason}" for f in findings)


def test_document_policy_accepts_known_good_routing_letter():
    raw = load_strict_file(REPO_ROOT / "code/config/ruleset-evidence.yaml")
    inputs = load_inputs({"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"}, raw["sources"])
    cases = {c["request_id"]: c for c in validate(inputs, parse_ruleset(raw))}
    assert cases["REQ-1001"]["verdict"] == "PASS"


def test_corrected_evidence_policy_replay():
    paths = {key: SCENARIOS / file for key, file in (
        ("request", "source_request_extra.csv"), ("change_log", "change_log_extra.csv"),
        ("evidence", "evidence_register_extra.csv"))}
    for name in ("ruleset.yaml", "ruleset-evidence.yaml"):
        raw = load_strict_file(REPO_ROOT / "code/config" / name)
        inputs = load_inputs(paths, {k: {**v, "format": "csv"} for k, v in raw["sources"].items()})
        docs = tuple(DocumentFile(e.document_ref, e.document_sha256) for e in inputs.evidence)
        cases = {c["request_id"]: c for c in validate(replace(inputs, documents=docs), parse_ruleset(raw))}
        assert cases["REQ-2024"]["verdict"] == "PASS"
        if name == "ruleset.yaml":
            assert all(cases[k]["verdict"] == "PASS" for k in ("REQ-2018", "REQ-2023"))
            continue
        assert cases["REQ-2018"]["verdict"] == "INCOMPLETE"
        assert _all_codes(cases["REQ-2018"]) == {"INPUT_REJECTED"}
        assert cases["REQ-2023"]["verdict"] == "EXCEPTION"
        assert any("sender_domain_unverified" in f.get("detail", "")
                   for field in cases["REQ-2023"]["fields"] for f in field["findings"])
