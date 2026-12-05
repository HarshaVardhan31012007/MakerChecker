"""Parametrized Phase 1 tests covering all 17 edge fixtures in edge_manifest.csv."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from mcv.adapters import (
    InputRejected,
    read_delimited,
    read_markdown_table,
    validate_table_against_source,
)
from mcv.rules.loader import RulesetRefused, load_strict_file

REPO_ROOT = Path(__file__).resolve().parents[3]
EDGE_DIR = REPO_ROOT / "code" / "test" / "fixtures" / "edge"
MANIFEST_PATH = EDGE_DIR / "edge_manifest.csv"

# Minimal request source spec matching the columns used by the CSV edge fixtures.
_EDGE_REQUEST_SOURCE_SPEC = {
    "columns": {
        "line_id": "request_change_id",
        "request_id": "request_id",
        "customer_id": "customer_id",
        "field": ["field_code", "field_label"],
        "action": "change_action",
        "old_value": "current_value",
        "new_value": "requested_value",
    },
    "ignore": [],
}

_CASE_DIFF_SOURCE_SPEC = {
    "columns": {
        "request_id": "request_id",
        "request_ref": "Request_id",
        "customer_id": "customer_id",
    },
    "ignore": [],
}


def _load_manifest() -> list[dict[str, str]]:
    with MANIFEST_PATH.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


MANIFEST_ROWS = _load_manifest()


def test_edge_manifest_has_all_17_synthetic_fixtures() -> None:
    assert len(MANIFEST_ROWS) == 17
    for entry in MANIFEST_ROWS:
        assert entry["synthetic_flag"] == "Y"
        assert (EDGE_DIR / entry["file"]).is_file()


@pytest.mark.parametrize(
    "entry",
    MANIFEST_ROWS,
    ids=[row["file"] for row in MANIFEST_ROWS],
)
def test_edge_fixture_behaviour(entry: dict[str, str]) -> None:
    filename = entry["file"]
    expected = entry["expected"]
    path = EDGE_DIR / filename

    # --- YAML ruleset fixtures ---
    if filename.endswith(".yaml"):
        if expected == "RULESET_REFUSED":
            with pytest.raises(RulesetRefused):
                load_strict_file(path)
        elif expected == "NORMAL":
            parsed = load_strict_file(path)
            assert parsed["code_tables"]["delivery_codes"]["values"] == {
                "01": "Mail",
                "03": "Email",
            }
            assert parsed["flag"] == "true"
            assert isinstance(parsed["flag"], str)
        else:  # pragma: no cover
            pytest.fail(f"Unexpected YAML expected value: {expected}")
        return

    # --- Markdown fixtures ---
    if filename.endswith(".md"):
        assert expected == "VALIDATION_INCOMPLETE"
        with pytest.raises(InputRejected):
            read_markdown_table(path)
        return

    # --- CSV fixtures ---
    assert filename.endswith(".csv")
    if expected == "VALIDATION_INCOMPLETE":
        with pytest.raises(InputRejected):
            table = read_delimited(path)
            validate_table_against_source(
                table, _EDGE_REQUEST_SOURCE_SPEC, source_key="request"
            )
    elif expected == "NORMAL":
        table = read_delimited(path)
        if filename == "csv_bom_crlf_quoted.csv":
            validate_table_against_source(
                table, _EDGE_REQUEST_SOURCE_SPEC, source_key="request"
            )
            assert table.headers[0] == "request_change_id"  # BOM stripped cleanly
            assert table.rows[0]["field_label"] == "Setl Rt, quoted"
            assert table.rows[0]["current_value"] == "011000015"
        elif filename == "csv_case_differing_columns.csv":
            validate_table_against_source(
                table, _CASE_DIFF_SOURCE_SPEC, source_key="change_log"
            )
            assert "request_id" in table.headers
            assert "Request_id" in table.headers
            assert table.rows[0]["request_id"] == "REQ-1001"
            assert table.rows[0]["Request_id"] == "Request-1001"
        else:  # pragma: no cover
            pytest.fail(f"Unhandled NORMAL CSV fixture: {filename}")
    elif expected == "INVALID_FORMAT":
        # Adapters must preserve raw Excel-corrupted text verbatim so the core
        # flags INVALID_FORMAT instead of silently fixing or coercing it.
        table = read_delimited(path)
        validate_table_against_source(
            table, _EDGE_REQUEST_SOURCE_SPEC, source_key="request"
        )
        if filename == "csv_excel_scientific.csv":
            assert table.rows[0]["requested_value"] == "1.21E+08"
        elif filename == "csv_excel_lost_leading_zero.csv":
            assert table.rows[0]["current_value"] == "11000015"
            assert len(table.rows[0]["current_value"]) == 8
        else:  # pragma: no cover
            pytest.fail(f"Unhandled INVALID_FORMAT CSV fixture: {filename}")
    else:  # pragma: no cover
        pytest.fail(f"Unexpected expected outcome {expected!r} for {filename}")
