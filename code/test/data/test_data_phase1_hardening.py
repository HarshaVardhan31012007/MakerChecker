"""Phase 1 hardening & Core wiring verification tests for Data & Evidence lane."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcv import adapters
from mcv.adapters import (
    ChangeEvent,
    DocumentFile,
    EvidenceRow,
    HeaderRow,
    InputRejected,
    Inputs,
    RequestRow,
    read_delimited,
    read_json,
    read_jsonl,
    read_markdown_table,
    read_source_table,
)
from mcv.core import model as core_model
from mcv.rules.loader import load_strict_file
from mcv.rules.schema import parse as parse_ruleset_schema

REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_RULESET = REPO_ROOT / "code" / "config" / "ruleset.yaml"

_MINIMAL_SOURCE_SPEC = {
    "columns": {
        "request_id": "request_id",
        "customer_id": "customer_id",
        "value": "val",
    },
    "ignore": ["note"],
}


def test_adapters_wire_directly_to_core_model_types() -> None:
    assert Inputs is core_model.Inputs
    assert RequestRow is core_model.RequestRow
    assert ChangeEvent is core_model.ChangeEvent
    assert EvidenceRow is core_model.EvidenceRow
    assert HeaderRow is core_model.HeaderRow
    assert DocumentFile is core_model.DocumentFile
    assert adapters.Inputs is core_model.Inputs


def test_baseline_ruleset_passes_core_strict_schema() -> None:
    raw = load_strict_file(BASELINE_RULESET)
    typed = parse_ruleset_schema(raw)

    assert typed.schema_version == 1
    assert typed.ruleset_version == "2026-12-05.1"
    assert typed.match_key == ("request_id", "customer_id")
    assert {f.name for f in typed.fields} == {
        "settlement_routing",
        "delivery_method",
        "ach_hold",
    }
    assert typed.policies.old_value_must_match is True
    assert typed.policies.min_checkers == 1


def test_explicit_non_utf8_encoding_vs_strict_utf8_default(tmp_path: Path) -> None:
    latin1_file = tmp_path / "latin1.csv"
    # 'café' encoded in latin-1 (\xe9 is invalid UTF-8)
    latin1_file.write_bytes(b"request_id,customer_id,val\nREQ-1,CUST-1,caf\xe9\n")

    # Default strict UTF-8 refuses invalid bytes
    with pytest.raises(InputRejected) as utf8_exc:
        read_delimited(latin1_file)
    assert utf8_exc.value.reason == "invalid_encoding"

    # Explicit ruleset encoding='latin-1' succeeds
    table = read_delimited(latin1_file, encoding="latin-1")
    assert table.rows[0]["val"] == "café"

    # Unknown encoding name is refused cleanly
    with pytest.raises(InputRejected) as bogus_exc:
        read_delimited(latin1_file, encoding="no-such-encoding-xyz")
    assert bogus_exc.value.reason == "invalid_encoding"


@pytest.mark.parametrize("fmt", ["json", "jsonl"])
def test_json_and_jsonl_ragged_objects_rejected(tmp_path: Path, fmt: str) -> None:
    # Case 1: Row 2 omits a mapped column ('val')
    missing_path = tmp_path / f"ragged_missing.{fmt}"
    if fmt == "json":
        missing_path.write_text(
            '[{"request_id": "REQ-1", "customer_id": "CUST-1", "val": "01"},'
            ' {"request_id": "REQ-2", "customer_id": "CUST-2"}]',
            encoding="utf-8",
        )
    else:
        missing_path.write_text(
            '{"request_id": "REQ-1", "customer_id": "CUST-1", "val": "01"}\n'
            '{"request_id": "REQ-2", "customer_id": "CUST-2"}\n',
            encoding="utf-8",
        )

    with pytest.raises(InputRejected) as miss_exc:
        read_source_table(
            missing_path,
            {**_MINIMAL_SOURCE_SPEC, "format": fmt},
            source_key="request",
        )
    assert miss_exc.value.reason == "missing_mapped_column"

    # Case 2: Row 2 introduces an unmapped column ('rogue')
    extra_path = tmp_path / f"ragged_extra.{fmt}"
    if fmt == "json":
        extra_path.write_text(
            '[{"request_id": "REQ-1", "customer_id": "CUST-1", "val": "01"},'
            ' {"request_id": "REQ-2", "customer_id": "CUST-2", "val": "03", "rogue": "x"}]',
            encoding="utf-8",
        )
    else:
        extra_path.write_text(
            '{"request_id": "REQ-1", "customer_id": "CUST-1", "val": "01"}\n'
            '{"request_id": "REQ-2", "customer_id": "CUST-2", "val": "03", "rogue": "x"}\n',
            encoding="utf-8",
        )

    with pytest.raises(InputRejected) as extra_exc:
        read_source_table(
            extra_path,
            {**_MINIMAL_SOURCE_SPEC, "format": fmt},
            source_key="request",
        )
    assert extra_exc.value.reason == "unmapped_column"


def test_csv_tsv_delimiter_mismatch_rejected(tmp_path: Path) -> None:
    tsv_as_csv = tmp_path / "actually_tsv.csv"
    tsv_as_csv.write_text(
        "request_id\tcustomer_id\tval\nREQ-1\tCUST-1\t01\n",
        encoding="utf-8",
    )
    with pytest.raises(InputRejected) as csv_exc:
        read_source_table(
            tsv_as_csv,
            {**_MINIMAL_SOURCE_SPEC, "format": "csv"},
            source_key="request",
        )
    assert csv_exc.value.reason == "delimiter_mismatch"

    csv_as_tsv = tmp_path / "actually_csv.tsv"
    csv_as_tsv.write_text(
        "request_id,customer_id,val\nREQ-1,CUST-1,01\n",
        encoding="utf-8",
    )
    with pytest.raises(InputRejected) as tsv_exc:
        read_source_table(
            csv_as_tsv,
            {**_MINIMAL_SOURCE_SPEC, "format": "tsv"},
            source_key="request",
        )
    assert tsv_exc.value.reason == "delimiter_mismatch"


@pytest.mark.parametrize(("extension", "header"), [("tsv", "Name, formal"), ("csv", "Name\tformal")])
def test_quoted_single_column_header_keeps_literal_delimiter(tmp_path: Path, extension: str, header: str) -> None:
    source = tmp_path / f"quoted.{extension}"
    source.write_text(f'"{header}"\nSample\n', encoding="utf-8")

    table = read_delimited(source)

    assert table.headers == (header,)
    assert table.rows == ({header: "Sample"},)


@pytest.mark.parametrize(
    ("filename", "reader"),
    [
        ("empty.md", read_markdown_table),
        ("empty.csv", read_delimited),
        ("empty.tsv", read_delimited),
        ("empty.json", read_json),
        ("empty.jsonl", read_jsonl),
    ],
)
def test_zero_byte_files_rejected_across_all_readers(
    tmp_path: Path, filename: str, reader
) -> None:
    empty = tmp_path / filename
    empty.write_bytes(b"")
    with pytest.raises(InputRejected):
        reader(empty)


def test_directory_path_where_file_expected_rejected(tmp_path: Path) -> None:
    sub_dir = tmp_path / "not_a_file.csv"
    sub_dir.mkdir()
    with pytest.raises(InputRejected) as exc_info:
        read_delimited(sub_dir)
    assert exc_info.value.reason == "missing_file"
