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
