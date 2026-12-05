"""Phase 2 tests for wide/paired layouts, Excel (.xlsx) reader, and suggest/ proposals."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from mcv.adapters import (
    InputRejected,
    load_inputs,
    parse_excel_rows,
    read_excel,
)
from mcv.core.engine import validate
from mcv.rules.loader import load_strict_file
from mcv.rules.schema import parse as parse_ruleset
from mcv.suggest import (
    draft_column_mapping_proposal,
    draft_proposals_from_results,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SIMULATED = REPO_ROOT / "code" / "data" / "simulated"
RAW_RULESET = load_strict_file(REPO_ROOT / "code" / "config" / "ruleset.yaml")


# ---------------------------------------------------------------------------
# Wide & paired-column layouts
# ---------------------------------------------------------------------------


def test_paired_layout_demaps_and_validates_through_core_engine(tmp_path: Path) -> None:
    paired_req = tmp_path / "req_paired.csv"
    paired_req.write_text(
        "request_id,customer_id,routing_old,routing_new,ach_old,ach_new\n"
        "REQ-7001,CUST-9701,011000015,121000248,N,Y\n",
        encoding="utf-8",
    )
    paired_log = tmp_path / "log_paired.csv"
    paired_log.write_text(
        "request_id,company_id,event_timestamp,routing_old,routing_new,ach_old,ach_new\n"
        "REQ-7001,CUST-9701,2026-03-01T10:00:00Z,0011000015,0121000248,N,Y\n",
        encoding="utf-8",
    )
    ev_csv = tmp_path / "ev.csv"
    ev_csv.write_text(
        "request_id,request_change_id,document_ref,sha256\n"
        "REQ-7001,1:Setl Rt,docs/DOC-7001.txt,"
        "c1902881778c7251c70bc20774b8d68b68a9cf2b8a3b2da5fb516c17089cf384\n",
        encoding="utf-8",
    )
    # The adapters fingerprint the documents they read, so the register's file must exist. This
    # hash is DOC-2001's, so the fixture uses that document's bytes.
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs" / "DOC-7001.txt").write_bytes(
        (Path(__file__).resolve().parents[2] / "data" / "simulated" / "docs"
         / "DOC-2001_REQ-1001_settlement_instruction_letter.txt").read_bytes())

    sources = {
        "request": {
            "format": "csv",
            "layout": "paired",
            "columns": {"request_id": "request_id", "customer_id": "customer_id"},
            "paired_columns": {
                "Setl Rt": {"old": "routing_old", "new": "routing_new"},
                "ACH_HOLD": {"old": "ach_old", "new": "ach_new"},
            },
            "ignore": [],
        },
        "change_log": {
            "format": "csv",
            "layout": "paired",
            "columns": {
                "request_id": "request_id",
                "customer_id": "company_id",
                "at": "event_timestamp",
            },
            "paired_columns": {
                "Setl Rt": ["routing_old", "routing_new"],
                "ACH_HOLD": ["ach_old", "ach_new"],
            },
            "ignore": [],
        },
        "evidence": {
            "format": "csv",
            "layout": "long",
            "columns": {
                "request_id": "request_id",
                "line_id": "request_change_id",
                "document_ref": "document_ref",
                "document_sha256": "sha256",
            },
            "ignore": [],
        },
    }

    inputs = load_inputs(
        {"request": paired_req, "change_log": paired_log, "evidence": ev_csv},
        sources,
    )
    assert len(inputs.requests) == 2
    assert len(inputs.change_events) == 2

    results = validate(inputs, parse_ruleset(RAW_RULESET))
    assert len(results) == 1
    assert results[0]["request_id"] == "REQ-7001"
    assert results[0]["verdict"] == "PASS"


def test_wide_layout_demaps_and_rejects_unmapped_columns(tmp_path: Path) -> None:
    wide_req = tmp_path / "req_wide.csv"
    wide_req.write_text(
        "request_id,customer_id,ACH_HOLD,DELIVERY_METHOD\n"
        "REQ-7002,CUST-9702,Y,Mail\n",
        encoding="utf-8",
    )
    wide_log = tmp_path / "log_wide.csv"
    wide_log.write_text(
        "request_id,company_id,event_timestamp,ACH_HOLD,DELIVERY_METHOD\n"
        "REQ-7002,CUST-9702,2026-03-02T10:00:00Z,Y,01\n",
        encoding="utf-8",
    )
    ev_csv = SIMULATED / "evidence_register.csv"

    sources = {
        "request": {
            "format": "csv",
            "layout": "wide",
            "columns": {"request_id": "request_id", "customer_id": "customer_id"},
            "field_columns": ["ACH_HOLD", "DELIVERY_METHOD"],
            "ignore": [],
        },
        "change_log": {
            "format": "csv",
            "layout": "wide",
            "columns": {
                "request_id": "request_id",
                "customer_id": "company_id",
                "at": "event_timestamp",
            },
            "field_columns": ["ACH_HOLD", "DELIVERY_METHOD"],
            "ignore": [],
        },
        "evidence": RAW_RULESET["sources"]["evidence"],
    }

    inputs = load_inputs(
        {"request": wide_req, "change_log": wide_log, "evidence": ev_csv},
        sources,
    )
    assert len(inputs.requests) == 2
    assert {r.field_code for r in inputs.requests} == {"ACH_HOLD", "DELIVERY_METHOD"}

    # Unmapped extra column in wide layout must be refused.
    bad_wide = tmp_path / "bad_wide.csv"
    bad_wide.write_text(
        "request_id,customer_id,ACH_HOLD,DELIVERY_METHOD,rogue_col\n"
        "REQ-7002,CUST-9702,Y,Mail,oops\n",
        encoding="utf-8",
    )
    with pytest.raises(InputRejected) as exc_info:
        load_inputs(
            {"request": bad_wide, "change_log": wide_log, "evidence": ev_csv},
            sources,
        )
    assert exc_info.value.reason == "unmapped_column"


# ---------------------------------------------------------------------------
# Strict Excel (.xlsx) reader
# ---------------------------------------------------------------------------


def test_excel_grid_flags_numeric_cells_and_rejects_xlsm(tmp_path: Path) -> None:
    grid = [
        ("request_id", "routing", "flag"),
        ("REQ-8001", 11000015, True),  # Excel dropped leading zero -> stored as int
        ("REQ-8002", 1.21e8, False),  # Excel scientific float
    ]
    res = parse_excel_rows(grid, source_name="feed.xlsx")
    assert len(res.table.rows) == 2
    assert res.table.rows[0]["routing"] == "11000015"
    assert res.table.rows[0]["flag"] == "true"
    assert len(res.numeric_cells) == 2
    assert res.numeric_cells[0] == (2, "routing", "11000015")

    # Macro-enabled .xlsm is explicitly refused.
    xlsm = tmp_path / "macros.xlsm"
    xlsm.write_bytes(b"PK\x03\x04fake")
    with pytest.raises(InputRejected) as xlsm_exc:
        read_excel(xlsm)
    assert xlsm_exc.value.reason == "unsupported_format"


# ---------------------------------------------------------------------------
# Suggest / rule-proposal generators
# ---------------------------------------------------------------------------


def test_suggest_drafts_zero_pad_code_table_and_column_mapping_but_never_evidence() -> None:
    fake_results = [
        {
            "request_id": "REQ-9001",
            "fields": [
                {
                    "field": "settlement_routing",
                    "findings": [{"code": "VALUE_MISMATCH"}],
                    "expected": {"raw": "011000015"},
                    "actual": {"raw": "0011000015"},
                },
                {
                    "field": "delivery_method",
                    "findings": [{"code": "UNKNOWN_VALUE"}],
                    "expected": {"raw": "Courier"},
                    "actual": {"raw": "05"},
                },
                {
                    "field": "settlement_routing",
                    "findings": [{"code": "EVIDENCE_MISSING"}],
                    "expected": {"raw": "121000248"},
                    "actual": {"raw": "121000248"},
                },
            ],
        }
    ]

    drafts = draft_proposals_from_results(fake_results)
    by_kind = {d.kind: d for d in drafts}

    assert set(by_kind) == {"zero_pad", "code_table_entry"}
    assert by_kind["zero_pad"].change == {"add_step": {"zero_pad": "9"}}
    assert by_kind["zero_pad"].requires_human_approval is True
    assert by_kind["code_table_entry"].change == {"code": "05", "meaning": "Courier"}

    # Missing evidence alone must NEVER generate a proposal.
    only_missing_ev = [
        {
            "request_id": "REQ-1005",
            "fields": [
                {
                    "field": "settlement_routing",
                    "findings": [{"code": "EVIDENCE_MISSING"}],
                    "expected": {"raw": "121000248"},
                    "actual": {"raw": "121000248"},
                }
            ],
        }
    ]
    assert draft_proposals_from_results(only_missing_ev) == []

    # Unmapped column proposal
    col_prop = draft_column_mapping_proposal(
        "customer_id_num",
        ["request_id", "customer_id", "old_value", "new_value"],
        source_key="request",
    )
    assert col_prop is not None
    assert col_prop.kind == "source_column_mapping"
    assert col_prop.change["standard_name"] == "customer_id"
