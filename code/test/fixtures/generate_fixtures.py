#!/usr/bin/env python3
"""Data-lane generator (SYNTHETIC data only), aligned with Architecture-Maker-Checker-UC01-v2.pdf.
Writes:
  code/data/simulated/   seeded evidence register + simulated documents (REQ-1001..1005)
  code/test/fixtures/scenarios/  extra scenarios REQ-2001..2030 (CSV + JSON)
  code/test/fixtures/edge/       raw file-and-parsing edge fixtures + manifest

Scenario outputs (code/test/fixtures/scenarios/):
  - evidence_register_extra.csv   (evidence rows for the extra scenarios)
  - source_request_extra.csv      (REQ-2001..2030, exact source-request.md columns)
  - request_header_extra.csv      (REQ-2001..2030, exact request_header columns)
  - change_log_extra.csv          (REQ-2001..2030, exact actual-changes-done.md columns)
  - supplemental_controls.csv     (callback, signatory, ABA, ACH, email, SoD, rule-version, replay, intake)
  - expected_results_extra.csv    (expected verdicts & Architecture v2 reason codes)
  - evidence_scenarios.json       (combined JSON view for test loaders)

All data is synthetic (simulated_label='SIMULATED_TEST_DATA')."""
import csv
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).parent
CODE_DIR = HERE.parents[1]
SIM_DIR = CODE_DIR / "data" / "simulated"
DOCS_SUB = SIM_DIR / "docs"
EV_DIR = HERE / "scenarios"
EDGE_DIR = HERE / "edge"
OUT_FILE = EV_DIR / "evidence_scenarios.json"


def write_csv(path: pathlib.Path, rows: list[dict]):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def req_row(cid_num, rid, cust, fcode, flabel, old, new, dtype, sec=0, doc=1, action="UPDATE", seq=1):
    return {
        "request_change_id": cid_num,
        "request_id": rid,
        "customer_id": cust,
        "field_code": fcode,
        "field_label": flabel,
        "change_action": action,
        "current_value": old,
        "requested_value": new,
        "data_type": dtype,
        "is_required": 1,
        "secondary_approval_required": sec,
        "supporting_document_required": doc,
        "sequence_number": seq,
    }


def log_row(eid, rid, cust, col, old, new, ts, req_ref=None, action="CHANGE"):
    return {
        "audit_event_id": eid,
        "request_id": rid,
        "Request_id": req_ref or rid.replace("REQ-", "Request-"),
        "company_id": cust,
        "updated column": col,
        "action_type": action,
        "old_value": old,
        "new_value": new,
        "event_timestamp": ts,
    }


def ev_row(rid, line_id, doc_ref, dtype="SETTLEMENT_INSTRUCTION_LETTER", fmt="PDF",
           extracted="121000248", sig="Y", status="ACCEPTED", doc_cust=None,
           uat="2026-02-01T08:45:00Z", eat="2026-05-01T23:59:59Z", hash_ok=True):
    digest = sha(f"{doc_ref}:{rid}:{extracted}")
    return {
        "request_id": rid,
        "request_change_id": line_id,
        "document_ref": doc_ref,
        "sha256": digest if hash_ok else sha(f"TAMPERED:{doc_ref}"),
        "expected_sha256": digest,
        "document_type": dtype,
        "file_format": fmt,
        "extracted_value": extracted,
        "signature_verified": sig,
        "document_status": status,
        "doc_customer_id": doc_cust,
        "uploaded_at": uat,
        "expires_at": eat,
        "hash_verified": "Y" if hash_ok else "N",
        "synthetic_flag": "Y",
    }


def build_seeded_evidence_register():
    """Simulated evidence register for the 5 seeded requests in docs/Data and FAQs/
    (matches Architecture-Maker-Checker-UC01-v2.pdf 'evidence' source contract)."""
    DOCS_SUB.mkdir(parents=True, exist_ok=True)
    entries = [
        ("REQ-1001", 1, "DOC-2001_REQ-1001_settlement_instruction_letter.txt", "SETTLEMENT_INSTRUCTION_LETTER", "TXT", "121000248", "CUST-9001",
         "*** SYNTHETIC DOCUMENT - NOT REAL ***\nDocument: Settlement Instruction Change Letter\nRequest: REQ-1001\nCustomer: CUST-9001 (Example Bank)\nField: Setl Rt\nOld routing number: 011000015\nNew routing number: 121000248\nSigned by (synthetic): Authorized Signer 9001\nSignature verified: YES\n"),
        ("REQ-1002", 4, "DOC-2002_REQ-1002_settlement_instruction_letter.txt", "SETTLEMENT_INSTRUCTION_LETTER", "TXT", "121000248", "CUST-9002",
         "*** SYNTHETIC DOCUMENT - NOT REAL ***\nDocument: Settlement Instruction Change Letter\nRequest: REQ-1002\nCustomer: CUST-9002 (Example Bank)\nField: Setl Rt\nOld routing number: 011000015\nNew routing number: 121000248\nSigned by (synthetic): Authorized Signer 9002\nSignature verified: YES\n"),
        ("REQ-1003", 7, "DOC-2003_REQ-1003_settlement_instruction_letter.txt", "SETTLEMENT_INSTRUCTION_LETTER", "TXT", "121000248", "CUST-9003",
         "*** SYNTHETIC DOCUMENT - NOT REAL ***\nDocument: Settlement Instruction Change Letter\nRequest: REQ-1003\nCustomer: CUST-9003 (Example Bank)\nField: Setl Rt\nOld routing number: 011000015\nNew routing number: 121000248\nSigned by (synthetic): Authorized Signer 9003\nSignature verified: YES\n"),
        ("REQ-1004", 10, "DOC-2004_REQ-1004_delivery_preference_form.txt", "DELIVERY_PREFERENCE_FORM", "TXT", "Mail", "CUST-9004",
         "*** SYNTHETIC DOCUMENT - NOT REAL ***\nDocument: Customer Delivery Preference Form\nRequest: REQ-1004\nCustomer: CUST-9004\nDelivery method: Mail\nNOTE: no ACH hold authorisation or settlement change is included.\n"),
        # REQ-1005 deliberately absent -> EVIDENCE_MISSING
    ]
    rows = []
    for rid, lid, fname, dtype, fmt, val, cust, body in entries:
        fpath = DOCS_SUB / fname
        fpath.write_text(body)
        digest = sha(body)
        rows.append({
            "request_id": rid,
            "request_change_id": lid,
            "document_ref": f"docs/{fname}",
            "sha256": digest,
            "expected_sha256": digest,
            "document_type": dtype,
            "file_format": fmt,
            "extracted_value": val,
            "signature_verified": "Y",
            "document_status": "ACCEPTED",
            "doc_customer_id": cust,
            "uploaded_at": f"2026-01-0{int(rid[-1]) + 4}T09:45:00Z",
            "expires_at": "2026-06-30T23:59:59Z",
            "hash_verified": "Y",
            "synthetic_flag": "Y",
        })
    return rows


def build_scenarios():
    S = []

    def add(rid, key, category, stage, header, reqs, logs, evs, controls, verdict, codes, reason,
            min_checkers=1, ruleset_version="2026-12-05.1"):
        S.append({
            "scenario_id": rid,
            "scenario_key": key,
            "category": category,
            "stage": stage,
            "synthetic_flag": "Y",
            "request_header": header,
            "request_rows": reqs,
            "change_log_rows": logs,
            "evidence_rows": evs,
            "supplemental_controls": controls,
            "expected": {
                "verdict": verdict,
                "reason_codes": codes,
                "min_checkers": min_checkers,
                "ruleset_version": ruleset_version,
                "reason": reason,
            },
        })

    # === A. Core Architecture Reason Codes (8 codes without sample cases in docs/) ===
    add(
        "REQ-2001", "old-value-mismatch", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2001", "customer_id": "CUST-9101", "requestor_id": "NAC201", "approver_id": "NAC910", "approved_at": "2026-02-01T09:00:00Z"},
        [req_row(101, "REQ-2001", "CUST-9101", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(101, "REQ-2001", "CUST-9101", "Setl Rt", "099999999", "121000248", "2026-02-01T10:00:00Z")],
        [ev_row("REQ-2001", 101, "DOC-3001_REQ-2001.pdf", doc_cust="CUST-9101")],
        [], "EXCEPTION", ["OLD_VALUE_MISMATCH"],
        "Audit old_value (099999999) differs from request current_value (011000015) under old_value_must_match=true",
    )
    add(
        "REQ-2002", "invalid-format-aba-checksum", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2002", "customer_id": "CUST-9102", "requestor_id": "NAC202", "approver_id": "NAC911", "approved_at": "2026-02-02T09:00:00Z"},
        [req_row(102, "REQ-2002", "CUST-9102", "Settlement Rate", "Setl Rt", "011000015", "121000249", "NUMERIC")],
        [log_row(102, "REQ-2002", "CUST-9102", "Setl Rt", "011000015", "121000249", "2026-02-02T10:00:00Z")],
        [ev_row("REQ-2002", 102, "DOC-3002_REQ-2002.csv", fmt="CSV", extracted="121000249", doc_cust="CUST-9102")],
        [], "EXCEPTION", ["INVALID_FORMAT"],
        "Routing number 121000249 matches request but fails ABA 3-7-1 checksum",
    )
    add(
        "REQ-2003", "invalid-format-excel-scientific", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2003", "customer_id": "CUST-9103", "requestor_id": "NAC203", "approver_id": "NAC912", "approved_at": "2026-02-03T09:00:00Z"},
        [req_row(103, "REQ-2003", "CUST-9103", "Settlement Rate", "Setl Rt", "011000015", "1.21E+08", "NUMERIC")],
        [log_row(103, "REQ-2003", "CUST-9103", "Setl Rt", "011000015", "121000248", "2026-02-03T10:00:00Z")],
        [ev_row("REQ-2003", 103, "DOC-3003_REQ-2003.xlsx", fmt="XLSX", extracted="1.21E+08", doc_cust="CUST-9103")],
        [], "EXCEPTION", ["INVALID_FORMAT"],
        "Excel scientific notation (1.21E+08) cannot be trusted as routing number text",
    )
    add(
        "REQ-2004", "multiple-changes-conflicting", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2004", "customer_id": "CUST-9104", "requestor_id": "NAC204", "approver_id": "NAC913", "approved_at": "2026-02-04T09:00:00Z"},
        [req_row(104, "REQ-2004", "CUST-9104", "ACH_HOLD", "ACH Hold", "N", "Y", "BOOLEAN", doc=0)],
        [
            log_row(104, "REQ-2004", "CUST-9104", "ACH_HOLD", "N", "Y", "2026-02-04T10:00:00Z"),
            log_row(105, "REQ-2004", "CUST-9104", "ACH_HOLD", "Y", "N", "2026-02-04T10:01:00Z"),
        ],
        [], [], "EXCEPTION", ["MULTIPLE_CHANGES"],
        "ACH_HOLD changed twice (N->Y, then Y->N); engine never guesses which event counts",
    )
    add(
        "REQ-2005", "unknown-field-ambiguous-ml", "core_reason_code", "3_ADMIN_ML_ALIAS",
        {"request_id": "REQ-2005", "customer_id": "CUST-9105", "requestor_id": "NAC205", "approver_id": "NAC914", "approved_at": "2026-02-05T09:00:00Z"},
        [req_row(105, "REQ-2005", "CUST-9105", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(106, "REQ-2005", "CUST-9105", "Sett_Rtg_Code", "011000015", "121000248", "2026-02-05T10:00:00Z")],
        [ev_row("REQ-2005", 105, "DOC-3005_REQ-2005.pdf", doc_cust="CUST-9105")],
        [{"control_type": "ML_ALIAS_SUGGESTION", "status": "AMBIGUOUS_CANDIDATES", "detail": "Sett_Rtg_Code -> settlement_routing (0.54) vs settlement_account (0.51); Admin manual map required"}],
        "EXCEPTION", ["UNKNOWN_FIELD", "NOT_IMPLEMENTED"],
        "Unmapped column Sett_Rtg_Code raises UNKNOWN_FIELD (I3) and escalates close ML candidates to Admin",
    )
    add(
        "REQ-2006", "unknown-value-code-table", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2006", "customer_id": "CUST-9106", "requestor_id": "NAC206", "approver_id": "NAC915", "approved_at": "2026-02-06T09:00:00Z"},
        [req_row(106, "REQ-2006", "CUST-9106", "DELIVERY_METHOD", "Delivery Method", "Email", "Mail", "CODE", doc=0)],
        [log_row(107, "REQ-2006", "CUST-9106", "DELIVERY_METHOD", "03", "99", "2026-02-06T10:00:00Z")],
        [], [], "EXCEPTION", ["UNKNOWN_VALUE"],
        "Code 99 is not in delivery_codes table ({01: Mail, 03: Email})",
    )
    add(
        "REQ-2007", "unsupported-action", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2007", "customer_id": "CUST-9107", "requestor_id": "NAC207", "approver_id": "NAC916", "approved_at": "2026-02-07T09:00:00Z"},
        [req_row(107, "REQ-2007", "CUST-9107", "ACH_HOLD", "ACH Hold", "N", "Y", "BOOLEAN", doc=0, action="ARCHIVE")],
        [log_row(108, "REQ-2007", "CUST-9107", "ACH_HOLD", "N", "Y", "2026-02-07T10:00:00Z", action="ARCHIVE")],
        [], [], "EXCEPTION", ["UNSUPPORTED_ACTION"],
        "change_action ARCHIVE is outside supported actions (UPDATE, ADD, DELETE)",
    )
    add(
        "REQ-2008", "key-conflict-wrong-customer", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2008", "customer_id": "CUST-9108", "requestor_id": "NAC208", "approver_id": "NAC917", "approved_at": "2026-02-08T09:00:00Z"},
        [req_row(108, "REQ-2008", "CUST-9108", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(109, "REQ-2008", "CUST-9998", "Setl Rt", "011000015", "121000248", "2026-02-08T10:00:00Z")],
        [ev_row("REQ-2008", 108, "DOC-3008_REQ-2008.pdf", doc_cust="CUST-9108")],
        [], "EXCEPTION", ["KEY_CONFLICT"],
        "Audit company_id (CUST-9998) disagrees with request customer_id (CUST-9108); halted before field pairing",
    )
    add(
        "REQ-2009", "key-conflict-request-ref-mismatch", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2009", "customer_id": "CUST-9109", "requestor_id": "NAC209", "approver_id": "NAC918", "approved_at": "2026-02-09T09:00:00Z"},
        [req_row(109, "REQ-2009", "CUST-9109", "ACH_HOLD", "ACH Hold", "N", "Y", "BOOLEAN", doc=0)],
        [log_row(110, "REQ-2009", "CUST-9109", "ACH_HOLD", "N", "Y", "2026-02-09T10:00:00Z", req_ref="Request-9999")],
        [], [], "EXCEPTION", ["KEY_CONFLICT"],
        "Audit request_id (REQ-2009) and Request_id (Request-9999) disagree; event cannot be trusted",
    )
    add(
        "REQ-2010", "input-rejected-source-unreadable", "core_reason_code", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2010", "customer_id": "CUST-9110", "requestor_id": "NAC210", "approver_id": "NAC919", "approved_at": "2026-02-10T09:00:00Z"},
        [req_row(110, "REQ-2010", "CUST-9110", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [], [],
        [{"control_type": "SOURCE_READINESS_CHECK", "status": "SOURCE_UNREADABLE", "detail": "Audit feed header-only / unreadable; never guessed as NOT_IMPLEMENTED"}],
        "VALIDATION_INCOMPLETE", ["INPUT_REJECTED"],
        "Source feed unreadable or empty; run marked Validation incomplete so Checker retries",
    )

    # === B. Evidence Integrity, Multi-Format & Lifecycle ===
    add(
        "REQ-2011", "evidence-value-mismatch", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2011", "customer_id": "CUST-9111", "requestor_id": "NAC211", "approver_id": "NAC920", "approved_at": "2026-02-11T09:00:00Z"},
        [req_row(111, "REQ-2011", "CUST-9111", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(111, "REQ-2011", "CUST-9111", "Setl Rt", "011000015", "121000248", "2026-02-11T10:00:00Z")],
        [ev_row("REQ-2011", 111, "DOC-3011_REQ-2011.pdf", extracted="111000025", doc_cust="CUST-9111")],
        [], "EXCEPTION", ["EVIDENCE_MISSING", "VALUE_MISMATCH"],
        "Supporting letter states 111000025 while request and audit use 121000248",
    )
    add(
        "REQ-2012", "evidence-unsigned-rejected", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2012", "customer_id": "CUST-9112", "requestor_id": "NAC212", "approver_id": "NAC921", "approved_at": "2026-02-12T09:00:00Z"},
        [req_row(112, "REQ-2012", "CUST-9112", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(112, "REQ-2012", "CUST-9112", "Setl Rt", "011000015", "121000248", "2026-02-12T10:00:00Z")],
        [ev_row("REQ-2012", 112, "DOC-3012_REQ-2012.docx", fmt="DOCX", sig="N", status="REJECTED", doc_cust="CUST-9112")],
        [], "EXCEPTION", ["EVIDENCE_MISSING"],
        "Supporting DOCX document lacks verified signature and is REJECTED",
    )
    add(
        "REQ-2013", "evidence-sha256-tampered", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2013", "customer_id": "CUST-9113", "requestor_id": "NAC213", "approver_id": "NAC922", "approved_at": "2026-02-13T09:00:00Z"},
        [req_row(113, "REQ-2013", "CUST-9113", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(113, "REQ-2013", "CUST-9113", "Setl Rt", "011000015", "121000248", "2026-02-13T10:00:00Z")],
        [ev_row("REQ-2013", 113, "DOC-3013_REQ-2013.pdf", doc_cust="CUST-9113", hash_ok=False)],
        [], "EXCEPTION", ["EVIDENCE_MISSING"],
        "Stored evidence sha256 does not match upload-time digest (altered document)",
    )
    add(
        "REQ-2014", "evidence-expired", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2014", "customer_id": "CUST-9114", "requestor_id": "NAC214", "approver_id": "NAC923", "approved_at": "2026-02-14T09:00:00Z"},
        [req_row(114, "REQ-2014", "CUST-9114", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(114, "REQ-2014", "CUST-9114", "Setl Rt", "011000015", "121000248", "2026-02-14T10:00:00Z")],
        [ev_row("REQ-2014", 114, "DOC-3014_REQ-2014.pdf", doc_cust="CUST-9114", eat="2026-01-15T23:59:59Z")],
        [], "EXCEPTION", ["EVIDENCE_MISSING"],
        "Supporting document expired 2026-01-15 before request date 2026-02-14",
    )
    add(
        "REQ-2015", "evidence-wrong-customer", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2015", "customer_id": "CUST-9115", "requestor_id": "NAC215", "approver_id": "NAC924", "approved_at": "2026-02-15T09:00:00Z"},
        [req_row(115, "REQ-2015", "CUST-9115", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(115, "REQ-2015", "CUST-9115", "Setl Rt", "011000015", "121000248", "2026-02-15T10:00:00Z")],
        [ev_row("REQ-2015", 115, "DOC-3015_REQ-2015.xlsx", fmt="XLSX", doc_cust="CUST-9999")],
        [], "EXCEPTION", ["KEY_CONFLICT", "EVIDENCE_MISSING"],
        "Evidence document belongs to CUST-9999 instead of CUST-9115",
    )
    add(
        "REQ-2016", "evidence-wrong-doc-type", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2016", "customer_id": "CUST-9116", "requestor_id": "NAC216", "approver_id": "NAC925", "approved_at": "2026-02-16T09:00:00Z"},
        [req_row(116, "REQ-2016", "CUST-9116", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(116, "REQ-2016", "CUST-9116", "Setl Rt", "011000015", "121000248", "2026-02-16T10:00:00Z")],
        [ev_row("REQ-2016", 116, "DOC-3016_REQ-2016.pdf", dtype="DELIVERY_PREFERENCE_FORM", doc_cust="CUST-9116")],
        [], "EXCEPTION", ["EVIDENCE_MISSING"],
        "DELIVERY_PREFERENCE_FORM uploaded where SETTLEMENT_INSTRUCTION_LETTER is required",
    )
    add(
        "REQ-2017", "evidence-uploaded-after-impl", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2017", "customer_id": "CUST-9117", "requestor_id": "NAC217", "approver_id": "NAC926", "approved_at": "2026-02-17T09:00:00Z"},
        [req_row(117, "REQ-2017", "CUST-9117", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(117, "REQ-2017", "CUST-9117", "Setl Rt", "011000015", "121000248", "2026-02-17T10:00:00Z")],
        [ev_row("REQ-2017", 117, "DOC-3017_REQ-2017.pdf", doc_cust="CUST-9117", uat="2026-02-17T14:00:00Z")],
        [], "EXCEPTION", ["EVIDENCE_MISSING"],
        "Retroactive evidence uploaded at 14:00 after change was implemented at 10:00",
    )
    add(
        "REQ-2018", "evidence-unsupported-format-or-corrupt", "evidence_lifecycle", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2018", "customer_id": "CUST-9118", "requestor_id": "NAC218", "approver_id": "NAC927", "approved_at": "2026-02-18T09:00:00Z"},
        [req_row(118, "REQ-2018", "CUST-9118", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(118, "REQ-2018", "CUST-9118", "Setl Rt", "011000015", "121000248", "2026-02-18T10:00:00Z")],
        [ev_row("REQ-2018", 118, "DOC-3018_REQ-2018.zip", fmt="ZIP", extracted="", sig="N", status="REJECTED", doc_cust="CUST-9118")],
        [], "VALIDATION_INCOMPLETE", ["INPUT_REJECTED"],
        "Unsupported archive format ZIP rejected at ingestion (allowed: PDF, CSV, TSV, XLSX, DOCX, EML, JSON, JSONL, TXT)",
    )

    # === C. Banking Controls, SoD, Dual Checkers (I5) & Multi-Format Pass ===
    add(
        "REQ-2019", "segregation-of-duties-violation", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2019", "customer_id": "CUST-9119", "requestor_id": "NAC219", "approver_id": "NAC219", "approved_at": "2026-02-19T09:00:00Z"},
        [req_row(119, "REQ-2019", "CUST-9119", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(119, "REQ-2019", "CUST-9119", "Setl Rt", "011000015", "121000248", "2026-02-19T10:00:00Z")],
        [ev_row("REQ-2019", 119, "DOC-3019_REQ-2019.pdf", doc_cust="CUST-9119")],
        [{"control_type": "SEGREGATION_OF_DUTIES", "status": "VIOLATION", "detail": "requestor_id == approver_id (NAC219); application layer blocks self-approval"}],
        "EXCEPTION", ["KEY_CONFLICT"],
        "Requestor and approver are the same staff ID (NAC219)",
    )
    add(
        "REQ-2020", "secondary-approval-two-checkers-required", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2020", "customer_id": "CUST-9120", "requestor_id": "NAC220", "approver_id": "NAC928", "approved_at": "2026-02-20T09:00:00Z"},
        [req_row(120, "REQ-2020", "CUST-9120", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC", sec=1)],
        [log_row(120, "REQ-2020", "CUST-9120", "Setl Rt", "011000015", "121000248", "2026-02-20T10:00:00Z")],
        [ev_row("REQ-2020", 120, "DOC-3020_REQ-2020.pdf", doc_cust="CUST-9120")],
        [{"control_type": "SECONDARY_APPROVAL_MEMO", "status": "MISSING", "detail": "secondary_approval_required=1 raises min_checkers to 2 (I5) and requires secondary memo"}],
        "EXCEPTION", ["EVIDENCE_MISSING"],
        "secondary_approval_required=1 requires 2 distinct Checkers (I5) and secondary approval evidence",
        min_checkers=2,
    )
    add(
        "REQ-2021", "callback-and-signatory-failed", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2021", "customer_id": "CUST-9121", "requestor_id": "NAC221", "approver_id": "NAC929", "approved_at": "2026-02-21T09:00:00Z"},
        [req_row(121, "REQ-2021", "CUST-9121", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(121, "REQ-2021", "CUST-9121", "Setl Rt", "011000015", "121000248", "2026-02-21T10:00:00Z")],
        [ev_row("REQ-2021", 121, "DOC-3021_REQ-2021.pdf", doc_cust="CUST-9121")],
        [
            {"control_type": "CALLBACK_VERIFICATION_LOG", "status": "FAILED", "detail": "Customer did not confirm routing change on registered KYC phone"},
            {"control_type": "AUTHORIZED_SIGNATORY_LIST", "status": "REVOKED", "detail": "Signer SIG-4410 authority revoked 2026-01-20"},
        ],
        "EXCEPTION", ["EVIDENCE_MISSING"],
        "Mandatory KYC callback failed and document signer authority was revoked",
    )
    add(
        "REQ-2022", "ach-hold-lift-clearance-missing", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2022", "customer_id": "CUST-9122", "requestor_id": "NAC222", "approver_id": "NAC930", "approved_at": "2026-02-22T09:00:00Z"},
        [req_row(122, "REQ-2022", "CUST-9122", "ACH_HOLD", "ACH Hold", "Y", "N", "BOOLEAN", doc=1)],
        [log_row(122, "REQ-2022", "CUST-9122", "ACH_HOLD", "Y", "N", "2026-02-22T10:00:00Z")],
        [],
        [{"control_type": "ACH_RISK_CLEARANCE", "status": "MISSING", "detail": "No fraud/compliance clearance on file to lift ACH_HOLD (Y->N)"}],
        "EXCEPTION", ["EVIDENCE_MISSING"],
        "Lifting ACH_HOLD requires ACH_RISK_CLEARANCE evidence",
    )
    add(
        "REQ-2023", "email-unverified-domain", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2023", "customer_id": "CUST-9123", "requestor_id": "NAC223", "approver_id": "NAC931", "approved_at": "2026-02-23T09:00:00Z"},
        [req_row(123, "REQ-2023", "CUST-9123", "DELIVERY_METHOD", "Delivery Method", "Email", "Mail", "CODE", doc=1)],
        [log_row(123, "REQ-2023", "CUST-9123", "DELIVERY_METHOD", "03", "01", "2026-02-23T10:00:00Z")],
        [ev_row("REQ-2023", 123, "DOC-3023_REQ-2023.eml", dtype="CUSTOMER_REQUEST_EMAIL", fmt="EML", extracted="Mail", sig="N", status="REJECTED", doc_cust="CUST-9123")],
        [{"control_type": "EMAIL_DOMAIN_CHECK", "status": "DOMAIN_MISMATCH", "detail": "Email sent from unverified free webmail instead of KYC corporate domain"}],
        "EXCEPTION", ["EVIDENCE_MISSING"],
        "Customer request EML originates from unverified external domain",
    )
    add(
        "REQ-2024", "multi-format-high-risk-pass", "banking_controls", "2_CHECKER_VALIDATE",
        {"request_id": "REQ-2024", "customer_id": "CUST-9124", "requestor_id": "NAC224", "approver_id": "NAC932", "approved_at": "2026-02-24T09:00:00Z"},
        [req_row(124, "REQ-2024", "CUST-9124", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC", sec=1)],
        [log_row(124, "REQ-2024", "CUST-9124", "Setl Rt", "0011000015", "0121000248", "2026-02-24T10:00:00Z")],
        [ev_row("REQ-2024", 124, "DOC-3024_REQ-2024.xlsx", dtype="SETTLEMENT_INSTRUCTION_SHEET", fmt="XLSX", doc_cust="CUST-9124")],
        [
            {"control_type": "CALLBACK_VERIFICATION_LOG", "status": "VERIFIED", "detail": "KYC phone confirmed 121000248"},
            {"control_type": "AUTHORIZED_SIGNATORY_LIST", "status": "ACTIVE", "detail": "Signer SIG-8820 verified active"},
            {"control_type": "ABA_DIRECTORY_VERIFICATION", "status": "ACTIVE_ROUTING", "detail": "Fedwire/ACH participant active"},
            {"control_type": "SECONDARY_APPROVAL_MEMO", "status": "APPROVED", "detail": "Second Checker NAC990 approved"},
        ],
        "PASS", ["MATCH"],
        "High-risk XLSX settlement change passes all normalisation, evidence, and 2-Checker controls",
        min_checkers=2,
    )

    # === D. Rule Versioning, Retrospective Persistence & Stage 1-4 Governance ===
    add(
        "REQ-2025", "rule-prospective-grandfathered", "rule_governance", "3_ADMIN_RULE_REPLAY",
        {"request_id": "REQ-2025", "customer_id": "CUST-9125", "requestor_id": "NAC225", "approver_id": "NAC933", "approved_at": "2026-02-26T09:00:00Z"},
        [req_row(125, "REQ-2025", "CUST-9125", "DELIVERY_METHOD", "Delivery Method", "Email", "Mail", "CODE", doc=0)],
        [log_row(125, "REQ-2025", "CUST-9125", "DELIVERY_METHOD", "03", "01", "2026-02-26T10:00:00Z")],
        [],
        [{"control_type": "RULE_VERSION_SNAPSHOT", "status": "GRANDFATHERED", "detail": "Evaluated under 2026-12-05.1 before prospective 2026-12-06.1 (effective 2026-03-01); original PASS persists"}],
        "PASS", ["MATCH"],
        "Historical decision stays pinned to ruleset 2026-12-05.1 after prospective rule tightening",
    )
    add(
        "REQ-2026", "rule-retrospective-revalidation-preserved", "rule_governance", "3_ADMIN_RULE_REPLAY",
        {"request_id": "REQ-2026", "customer_id": "CUST-9126", "requestor_id": "NAC226", "approver_id": "NAC934", "approved_at": "2026-02-27T09:00:00Z"},
        [req_row(126, "REQ-2026", "CUST-9126", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(126, "REQ-2026", "CUST-9126", "Setl Rt", "011000015", "121000248", "2026-02-27T10:00:00Z")],
        [ev_row("REQ-2026", 126, "DOC-3026_REQ-2026.pdf", doc_cust="CUST-9126")],
        [{"control_type": "RETROSPECTIVE_REVALIDATION_LOG", "status": "REMEDIATION_REQUIRED", "detail": "Original 2026-12-05.1 PASS preserved; retrospective 2026-12-06.2 flags missing callback log"}],
        "EXCEPTION", ["EVIDENCE_MISSING"],
        "Original PASS persists in audit log while retrospective sweep appends remediation finding",
        ruleset_version="2026-12-06.2",
    )
    add(
        "REQ-2027", "unapproved-ruleset-decision-blocked", "rule_governance", "3_ADMIN_RULE_REPLAY",
        {"request_id": "REQ-2027", "customer_id": "CUST-9127", "requestor_id": "NAC227", "approver_id": "NAC935", "approved_at": "2026-03-01T09:00:00Z"},
        [req_row(127, "REQ-2027", "CUST-9127", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(127, "REQ-2027", "CUST-9127", "Setl Rt", "011000015", "121000248", "2026-03-01T10:00:00Z")],
        [ev_row("REQ-2027", 127, "DOC-3027_REQ-2027.pdf", doc_cust="CUST-9127")],
        [{"control_type": "RULE_CHANGE_APPROVAL", "status": "UNAPPROVED_RULESET", "detail": "Loosening rule edit lacks second-person approval; stamped UNAPPROVED RULESET and decisions disabled"}],
        "EXCEPTION", ["INPUT_REJECTED"],
        "Results under an edited, unapproved ruleset are stamped UNAPPROVED RULESET and nobody can decide on them",
        ruleset_version="2026-12-06.3-unapproved",
    )
    add(
        "REQ-2028", "rule-replay-regression-blocked", "rule_governance", "3_ADMIN_RULE_REPLAY",
        {"request_id": "REQ-2028", "customer_id": "CUST-9128", "requestor_id": "NAC228", "approver_id": "NAC936", "approved_at": "2026-03-02T09:00:00Z"},
        [req_row(128, "REQ-2028", "CUST-9128", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(128, "REQ-2028", "CUST-9128", "Setl Rt", "011000015", "091000019", "2026-03-02T10:00:00Z")],
        [ev_row("REQ-2028", 128, "DOC-3028_REQ-2028.pdf", doc_cust="CUST-9128")],
        [{"control_type": "RULE_REPLAY_GATE", "status": "REGRESSION_BLOCKED", "detail": "Proposed loosening rule flipped REQ-1002 mismatch to PASS in Rule Replay; second-person review rejected"}],
        "EXCEPTION", ["VALUE_MISMATCH"],
        "Rule Replay caught regression on real mismatch and blocked publication",
    )
    add(
        "REQ-2029", "maker-intake-rejected-and-handoff-integrity", "flow_integrity", "1_MAKER_INTAKE",
        {"request_id": "REQ-2029", "customer_id": "", "requestor_id": "NAC229", "approver_id": "NAC937", "approved_at": "2026-03-03T09:00:00Z"},
        [req_row(129, "REQ-2029", "", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [], [],
        [{"control_type": "MAKER_INTAKE_VALIDATION", "status": "REJECTED_AT_INTAKE", "detail": "Blank customer_id rejected by Maker Core; nothing edited on Maker's behalf"}],
        "REJECTED_AT_INTAKE", ["INPUT_REJECTED"],
        "Maker intake checks identifiers/required fields and returns exact errors without silently editing",
    )
    add(
        "REQ-2030", "checker-decision-note-and-fingerprint", "flow_integrity", "4_CHECKER_AUDIT_HISTORY",
        {"request_id": "REQ-2030", "customer_id": "CUST-9130", "requestor_id": "NAC230", "approver_id": "NAC938", "approved_at": "2026-03-04T09:00:00Z"},
        [req_row(130, "REQ-2030", "CUST-9130", "Settlement Rate", "Setl Rt", "011000015", "121000248", "NUMERIC")],
        [log_row(130, "REQ-2030", "CUST-9130", "Setl Rt", "011000015", "091000019", "2026-03-04T10:00:00Z")],
        [ev_row("REQ-2030", 130, "DOC-3030_REQ-2030.pdf", doc_cust="CUST-9130")],
        [{"control_type": "CHECKER_DECISION_AUDIT", "status": "NOTE_REQUIRED", "detail": "Approve on EXCEPTION blocked without mandatory justification note pinned to input fingerprint + ruleset version"}],
        "EXCEPTION", ["VALUE_MISMATCH"],
        "Checker decision must record a justification note tied to exact input fingerprint and ruleset version",
    )

    return S


def build_edge_fixtures():
    """Raw file-and-parsing edge fixtures for the strict readers and YAML loader."""
    EDGE_DIR.mkdir(parents=True, exist_ok=True)
    hdr = "request_change_id,request_id,customer_id,field_code,field_label,change_action,current_value,requested_value"
    row = "1,REQ-1001,CUST-9001,Settlement Rate,Setl Rt,UPDATE,011000015,121000248"
    files = {  # name: (bytes, expected, note)
        "csv_header_only.csv": (f"{hdr}\n".encode(), "VALIDATION_INCOMPLETE", "Header with no rows = failed feed, not 'nothing changed'"),
        "csv_invalid_utf8.csv": (f"{hdr}\n".encode() + b"1,REQ-1001,CUST-9001,Settlement Rate,Setl Rt,UPDATE,011000015,12\xff\xfe1000248\n", "VALIDATION_INCOMPLETE", "Invalid bytes: refuse, never replace characters"),
        "csv_wrong_cell_count.csv": (f"{hdr}\n{row},EXTRA\n".encode(), "VALIDATION_INCOMPLETE", "Row with wrong number of cells: refuse, never realign"),
        "csv_duplicate_column.csv": (f"{hdr},customer_id\n{row},CUST-9001\n".encode(), "VALIDATION_INCOMPLETE", "Duplicate column header (INPUT_REJECTED)"),
        "csv_unmapped_column.csv": (f"{hdr},surprise_col\n{row},x\n".encode(), "VALIDATION_INCOMPLETE", "Column neither mapped nor ignored (INPUT_REJECTED)"),
        "csv_missing_mapped_column.csv": ("request_change_id,request_id,customer_id\n1,REQ-1001,CUST-9001\n".encode(), "VALIDATION_INCOMPLETE", "Mapped column missing (INPUT_REJECTED)"),
        "csv_bom_crlf_quoted.csv": (b"\xef\xbb\xbf" + f' {hdr.split(",")[0]} ,'.encode() .replace(b" ", b"") + (",".join(hdr.split(",")[1:]) + '\r\n').encode() + b'1,REQ-1001,CUST-9001,Settlement Rate,"Setl Rt, quoted",UPDATE,011000015,121000248\r\n', "NORMAL", "BOM + CRLF + quoted comma: stripped while parsing, raw values kept"),
        "csv_excel_scientific.csv": (f"{hdr}\n1,REQ-1001,CUST-9001,Settlement Rate,Setl Rt,UPDATE,011000015,1.21E+08\n".encode(), "INVALID_FORMAT", "Excel scientific notation cannot be trusted"),
        "csv_excel_lost_leading_zero.csv": (f"{hdr}\n1,REQ-1001,CUST-9001,Settlement Rate,Setl Rt,UPDATE,11000015,121000248\n".encode(), "INVALID_FORMAT", "Leading zero lost by Excel (8 digits)"),
        "csv_case_differing_columns.csv": ("request_id,Request_id,customer_id\nREQ-1001,Request-1001,CUST-9001\n".encode(), "NORMAL", "Names differing only by case are matched exactly, never merged"),
        "md_wrong_cell_count.md": (b"| request_id | customer_id |\n|---|---|\n| REQ-1001 | CUST-9001 | extra |\n", "VALIDATION_INCOMPLETE", "Markdown row with wrong cell count"),
        "md_unescaped_pipe.md": (b"| request_id | field_label |\n|---|---|\n| REQ-1001 | Setl | Rt |\n", "VALIDATION_INCOMPLETE", "Unescaped pipe in a markdown cell"),
        "md_empty_table.md": (b"| request_id | customer_id |\n|---|---|\n", "VALIDATION_INCOMPLETE", "Markdown header with no rows"),
        "ruleset_anchor_alias.yaml": (b"schema_version: 1\nbase: &b\n  compare: exact\nfields:\n  a: *b\n", "RULESET_REFUSED", "YAML anchors/aliases refused"),
        "ruleset_duplicate_keys.yaml": (b"schema_version: 1\nschema_version: 2\n", "RULESET_REFUSED", "Duplicate keys refused"),
        "ruleset_type_tag.yaml": (b"schema_version: !!int '1'\nvalue: !!python/object:os.system 'x'\n", "RULESET_REFUSED", "Type tags refused"),
        "ruleset_strings_stay_text.yaml": (b"schema_version: 1\ncode_tables:\n  delivery_codes:\n    values: {01: Mail, 03: Email}\nflag: true\n", "NORMAL", "BaseLoader keeps 01 and true as text"),
    }
    manifest = []
    for name, (data, expected, note) in files.items():
        (EDGE_DIR / name).write_bytes(data)
        manifest.append({"file": name, "expected": expected, "note": note, "synthetic_flag": "Y"})
    write_csv(EDGE_DIR / "edge_manifest.csv", manifest)


def main():
    EV_DIR.mkdir(parents=True, exist_ok=True)
    SIM_DIR.mkdir(parents=True, exist_ok=True)
    seeded = build_seeded_evidence_register()
    scenarios = build_scenarios()

    # Emit CSV tables inside code/data/evidence/
    all_ev = list(seeded)
    sr, hd, cl, ctrl, exp = [], [], [], [], []
    ctrl_id = 0
    for s in scenarios:
        hd.append(s["request_header"])
        sr.extend(s["request_rows"])
        cl.extend(s["change_log_rows"])
        all_ev.extend(s["evidence_rows"])
        for c in s["supplemental_controls"]:
            ctrl_id += 1
            ctrl.append({
                "control_id": f"CTL-{4000 + ctrl_id}",
                "request_id": s["scenario_id"],
                "scenario_key": s["scenario_key"],
                "stage": s["stage"],
                "control_type": c["control_type"],
                "status": c["status"],
                "detail": c["detail"],
                "synthetic_flag": "Y",
            })
        exp.append({
            "request_id": s["scenario_id"],
            "scenario_key": s["scenario_key"],
            "category": s["category"],
            "stage": s["stage"],
            "expected_verdict": s["expected"]["verdict"],
            "reason_codes": "|".join(s["expected"]["reason_codes"]),
            "min_checkers": s["expected"]["min_checkers"],
            "ruleset_version": s["expected"]["ruleset_version"],
            "reason": s["expected"]["reason"],
            "synthetic_flag": "Y",
        })

    write_csv(SIM_DIR / "evidence_register.csv", seeded)
    write_csv(EV_DIR / "evidence_register_extra.csv", all_ev[len(seeded):])
    write_csv(EV_DIR / "source_request_extra.csv", sr)
    write_csv(EV_DIR / "request_header_extra.csv", hd)
    write_csv(EV_DIR / "change_log_extra.csv", cl)
    write_csv(EV_DIR / "supplemental_controls.csv", ctrl)
    write_csv(EV_DIR / "expected_results_extra.csv", exp)

    payload = {
        "schema_version": 1,
        "ruleset_version": "2026-12-05.1",
        "architecture_ref": "Architecture-Maker-Checker-UC01-v2.pdf",
        "simulated_label": "SIMULATED_TEST_DATA",
        "synthetic": True,
        "seeded_evidence_register": seeded,
        "scenarios": scenarios,
    }
    OUT_FILE.write_text(json.dumps(payload, indent=2) + "\n")
    build_edge_fixtures()
    codes = sorted({c for s in scenarios for c in s["expected"]["reason_codes"]})
    print(f"Generated: {len(seeded)} simulated register rows, {len(all_ev)-len(seeded)} extra evidence rows "
          f"{len(scenarios)} scenarios, {len(cl)} change-log events, {len(ctrl)} controls, {len(codes)} reason codes")


if __name__ == "__main__":
    main()
