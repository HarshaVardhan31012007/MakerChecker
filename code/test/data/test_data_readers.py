"""Phase 1 tests for mcv.adapters readers, load_inputs, and load_header."""

from __future__ import annotations

from dataclasses import fields as dc_fields
from pathlib import Path

import pytest

from mcv.adapters import (
    HeaderRow,
    InputRejected,
    Inputs,
    ReaderLimits,
    load_header,
    load_inputs,
    normalise_identifier,
    parse_delimited,
    parse_json,
    parse_jsonl,
    parse_markdown_table,
    read_delimited,
    read_json,
    read_jsonl,
    read_markdown_table,
)
from mcv.rules.loader import load_strict_file

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DATA_DIR = REPO_ROOT / "docs" / "Data and FAQs"
SIMULATED_DIR = REPO_ROOT / "code" / "data" / "simulated"
BASELINE_RULESET = REPO_ROOT / "code" / "config" / "ruleset.yaml"


def test_load_inputs_on_docs_and_simulated_evidence() -> None:
    ruleset = load_strict_file(BASELINE_RULESET)
    inputs = load_inputs(
        {
            "default": DOCS_DATA_DIR,
            "evidence": SIMULATED_DIR / "evidence_register.csv",
        },
        ruleset["sources"],
    )

    assert isinstance(inputs, Inputs)
    assert len(inputs.requests) == 14
    assert len(inputs.change_events) == 14
    assert len(inputs.evidence) == 4  # REQ-1005 intentionally omitted for EVIDENCE_MISSING
    assert len(inputs.input_fingerprint) == 64

    # Leading zeros preserved verbatim in raw strings.
    first_req = inputs.requests[0]
    assert first_req.line_id == "1"
    assert first_req.request_id == "REQ-1001"
    assert first_req.old_value == "011000015"
    assert first_req.new_value == "121000248"

    # Change log maps action CHANGE -> UPDATE and preserves case-distinct Request_id.
    first_evt = inputs.change_events[0]
    assert first_evt.request_id == "REQ-1001"
    assert first_evt.request_ref == "Request-1001"
    assert first_evt.action == "UPDATE"
    assert first_evt.old_value == "0011000015"
    assert first_evt.new_value == "0121000248"

    # Deterministic fingerprint on repeated load.
    inputs_again = load_inputs(
        {
            "default": DOCS_DATA_DIR,
            "evidence": SIMULATED_DIR / "evidence_register.csv",
        },
        ruleset["sources"],
    )
    assert inputs_again.input_fingerprint == inputs.input_fingerprint


def test_load_header_returns_id_columns_only() -> None:
    ruleset = load_strict_file(BASELINE_RULESET)
    headers = load_header(DOCS_DATA_DIR, ruleset["sources"])

    assert len(headers) == 5
    assert all(isinstance(row, HeaderRow) for row in headers)
    assert headers[0].request_id == "REQ-1001"
    assert headers[0].customer_id == "CUST-9001"
    assert headers[0].requestor == "NAC101"
    assert headers[0].approver == "NAC900"

    # Confirm no descriptive / non-ID columns leak onto HeaderRow.
    field_names = {f.name for f in dc_fields(HeaderRow)}
    assert "requestor_name" not in field_names
    assert "request_status" not in field_names
    assert "scenario_description" not in field_names


def test_markdown_escaped_pipe_passes_and_missing_separator_rejected() -> None:
    md_ok = """
# Sample
| request_id | field_label |
|---|---|
| REQ-1001 | Setl \\| Rt |
"""
    table = parse_markdown_table(md_ok, source_name="escaped.md")
    assert table.rows[0]["field_label"] == "Setl | Rt"

    md_no_sep = "| request_id | field_label |\n| REQ-1001 | Setl Rt |\n"
    with pytest.raises(InputRejected) as exc_info:
        parse_markdown_table(md_no_sep, source_name="no_sep.md")
    assert exc_info.value.reason == "invalid_separator_row"


def test_tsv_and_quoted_multiline_csv(tmp_path: Path) -> None:
    tsv_path = tmp_path / "sample.tsv"
    tsv_path.write_text("request_id\tcustomer_id\tvalue\nREQ-1\tCUST-1\t011000015\n", encoding="utf-8")
    table = read_delimited(tsv_path)
    assert table.headers == ("request_id", "customer_id", "value")
    assert table.rows[0]["value"] == "011000015"

    csv_multiline = 'request_id,note\r\nREQ-1,"line1\r\nline2, with comma"\r\n'
    parsed = parse_delimited(csv_multiline, delimiter=",")
    assert parsed.rows[0]["note"] == "line1\r\nline2, with comma"


def test_json_and_jsonl_dotted_paths_and_rejections(tmp_path: Path) -> None:
    json_text = '[{"request_id": "REQ-1", "customer": {"id": "CUST-1"}, "val": "03"}]'

    # Without dotted path mapping, nested object is refused.
    with pytest.raises(InputRejected) as exc_info:
        parse_json(json_text, source_name="nested.json")
    assert exc_info.value.reason == "nested_object_forbidden"

    # With dotted path mapping, nested object flattens cleanly.
    table = parse_json(
        json_text,
        allowed_dotted_paths=["customer.id"],
        source_name="nested.json",
    )
    assert table.headers == ("request_id", "customer.id", "val")
    assert table.rows[0]["customer.id"] == "CUST-1"
    assert table.rows[0]["val"] == "03"

    # Duplicate keys in JSON and JSONL are refused.
    with pytest.raises(InputRejected) as dup_json:
        parse_json('[{"a": "1", "a": "2"}]', source_name="dup.json")
    assert dup_json.value.reason == "duplicate_key"

    jsonl_path = tmp_path / "events.jsonl"
    jsonl_path.write_text(
        '{"request_id": "REQ-1", "val": "01"}\n{"request_id": "REQ-2", "val": "03"}\n',
        encoding="utf-8",
    )
    jsonl_table = read_jsonl(jsonl_path)
    assert len(jsonl_table.rows) == 2
    assert jsonl_table.rows[1]["val"] == "03"

    with pytest.raises(InputRejected) as dup_jsonl:
        parse_jsonl('{"a": "1", "a": "2"}\n', source_name="dup.jsonl")
    assert dup_jsonl.value.reason == "duplicate_key"

    # Empty JSON array rejected.
    with pytest.raises(InputRejected) as empty_json:
        parse_json("[]", source_name="empty.json")
    assert empty_json.value.reason == "empty_table"


def test_uniform_limits_enforced_across_readers(tmp_path: Path) -> None:
    tight = ReaderLimits(max_file_bytes=64, max_rows=2, max_cell_length=10, max_json_depth=2)

    big_file = tmp_path / "big.csv"
    big_file.write_text("a,b\n" + ("1234567890,1234567890\n" * 5), encoding="utf-8")
    with pytest.raises(InputRejected) as size_exc:
        read_delimited(big_file, limits=tight)
    assert size_exc.value.reason == "file_size_limit_exceeded"

    with pytest.raises(InputRejected) as row_exc:
        parse_delimited("a,b\n1,2\n3,4\n5,6\n", limits=tight)
    assert row_exc.value.reason == "row_limit_exceeded"

    with pytest.raises(InputRejected) as cell_exc:
        parse_delimited("a,b\n1,01234567890\n", limits=tight)
    assert cell_exc.value.reason == "cell_length_limit_exceeded"

    with pytest.raises(InputRejected) as depth_exc:
        parse_json('[{"a": {"b": {"c": "1"}}}]', allowed_dotted_paths=["a.b.c"], limits=tight)
    assert depth_exc.value.reason == "nesting_depth_exceeded"


def test_missing_file_unsupported_format_and_duplicate_line_id(tmp_path: Path) -> None:
    ruleset = load_strict_file(BASELINE_RULESET)

    # Missing file -> InputRejected
    with pytest.raises(InputRejected) as missing_exc:
        load_inputs(tmp_path, ruleset["sources"])
    assert missing_exc.value.reason == "missing_file"

    # Unsupported format (.zip) -> InputRejected
    zip_file = tmp_path / "archive.zip"
    zip_file.write_bytes(b"PK\x03\x04fake")
    bad_sources = dict(ruleset["sources"])
    bad_sources["evidence"] = {
        "file": str(zip_file),
        "columns": ruleset["sources"]["evidence"]["columns"],
    }
    with pytest.raises(InputRejected) as fmt_exc:
        load_inputs(
            {"default": DOCS_DATA_DIR, "evidence": zip_file},
            bad_sources,
        )
    assert fmt_exc.value.reason == "unsupported_format"

    # Duplicate request_change_id (line_id) -> InputRejected
    dup_req = tmp_path / "dup_req.csv"
    dup_req.write_text(
        "request_change_id,request_id,customer_id,field_code,field_label,"
        "change_action,current_value,requested_value,data_type,is_required,"
        "secondary_approval_required,supporting_document_required,sequence_number\n"
        "1,REQ-1,CUST-1,ACH_HOLD,ACH Hold,UPDATE,N,Y,BOOLEAN,1,0,0,1\n"
        "1,REQ-1,CUST-1,ACH_HOLD,ACH Hold,UPDATE,N,Y,BOOLEAN,1,0,0,2\n",
        encoding="utf-8",
    )
    dup_sources = dict(ruleset["sources"])
    dup_sources["request"] = {
        **ruleset["sources"]["request"],
        "format": "csv",
    }
    with pytest.raises(InputRejected) as dup_exc:
        load_inputs(
            {
                "request": dup_req,
                "change_log": DOCS_DATA_DIR / "actual-changes-done.md",
                "evidence": SIMULATED_DIR / "evidence_register.csv",
            },
            dup_sources,
        )
    assert dup_exc.value.reason == "duplicate_line_id"


def test_normalise_identifier_strips_invisibles_but_keeps_homoglyphs() -> None:
    assert normalise_identifier("\u200bREQ-1001\u00a0") == "REQ-1001"
    # Cyrillic 'а' (\u0430) must NOT be silently folded to Latin 'a'.
    cyrillic = "Settlement R\u0430te"
    assert normalise_identifier(cyrillic) == cyrillic
    assert normalise_identifier(cyrillic) != "Settlement Rate"
