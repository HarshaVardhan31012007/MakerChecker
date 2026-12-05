"""Strict JSON (array of objects) and JSON Lines (.jsonl) readers.

Rules enforced (Architecture-Maker-Checker-UC01-v2.pdf, pp. 17, 23, 32):
- Duplicate keys are rejected at every nesting level.
- Non-standard constants (NaN, Infinity) are rejected.
- Nested objects are refused unless the ruleset maps a dotted path such as
  ``customer.id`` (supplied via ``allowed_dotted_paths``).
- Arrays inside cell values are refused.
- Empty arrays / empty files are refused as failed feeds.
- Uniform size, row, column, cell-length, and nesting-depth limits apply.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import (
    RawTable,
    check_cell_length,
    decode_strict_bytes,
    validate_headers,
)


def _make_no_duplicate_hook(source_name: str, row_number: int | None):
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise InputRejected(
                    f"Duplicate JSON key {key!r} in {source_name}",
                    source=source_name,
                    reason="duplicate_key",
                    row=row_number,
                    column=key,
                )
            obj[key] = value
        return obj

    return _hook


def _reject_constant(source_name: str, row_number: int | None):
    def _handler(token: str) -> Any:
        raise InputRejected(
            f"Non-standard JSON constant {token!r} in {source_name}",
            source=source_name,
            reason="invalid_json_constant",
            row=row_number,
        )

    return _handler


def _check_json_depth(
    obj: Any,
    *,
    limits: ReaderLimits,
    source_name: str,
    row_number: int | None,
    _depth: int = 0,
) -> None:
    if isinstance(obj, (dict, list)):
        next_depth = _depth + 1
        if next_depth > limits.max_json_depth:
            raise InputRejected(
                f"JSON nesting depth exceeds limit ({limits.max_json_depth}) in {source_name}",
                source=source_name,
                reason="nesting_depth_exceeded",
                row=row_number,
            )
        if isinstance(obj, dict):
            for val in obj.values():
                _check_json_depth(
                    val,
                    limits=limits,
                    source_name=source_name,
                    row_number=row_number,
                    _depth=next_depth,
                )
        else:
            for item in obj:
                _check_json_depth(
                    item,
                    limits=limits,
                    source_name=source_name,
                    row_number=row_number,
                    _depth=next_depth,
                )


def _scalar_to_str(
    value: Any,
    *,
    limits: ReaderLimits,
    source_name: str,
    row_number: int,
    column: str,
) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (str, int, float)):
        text = value if isinstance(value, str) else str(value)
    else:
        raise InputRejected(
            f"Unsupported JSON value type {type(value).__name__} for {column!r} "
            f"at row {row_number} in {source_name}",
            source=source_name,
            reason="unsupported_value_type",
            row=row_number,
            column=column,
        )
    return check_cell_length(
        text,
        limits=limits,
        source_name=source_name,
        row_number=row_number,
        column=column,
    )


def _flatten_record(
    record: dict[str, Any],
    *,
    allowed_prefixes: set[str],
    limits: ReaderLimits,
    source_name: str,
    row_number: int,
    prefix: str = "",
) -> dict[str, str]:
    flat: dict[str, str] = {}
    for raw_key, value in record.items():
        key = raw_key.strip()
        if not key:
            raise InputRejected(
                f"Empty JSON key at row {row_number} in {source_name}",
                source=source_name,
                reason="empty_header_name",
                row=row_number,
            )
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            if full_key not in allowed_prefixes:
                raise InputRejected(
                    f"Nested JSON object {full_key!r} at row {row_number} in {source_name} "
                    "is forbidden unless mapped by a dotted path in the ruleset",
                    source=source_name,
                    reason="nested_object_forbidden",
                    row=row_number,
                    column=full_key,
                )
            if not value:
                raise InputRejected(
                    f"Empty nested JSON object {full_key!r} at row {row_number} in {source_name}",
                    source=source_name,
                    reason="nested_object_forbidden",
                    row=row_number,
                    column=full_key,
                )
            nested = _flatten_record(
                value,
                allowed_prefixes=allowed_prefixes,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                prefix=full_key,
            )
            flat.update(nested)
        elif isinstance(value, list):
            raise InputRejected(
                f"JSON array value for {full_key!r} at row {row_number} in {source_name} is forbidden",
                source=source_name,
                reason="array_value_forbidden",
                row=row_number,
                column=full_key,
            )
        else:
            flat[full_key] = _scalar_to_str(
                value,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                column=full_key,
            )
    return flat


def _compute_allowed_prefixes(allowed_dotted_paths: Iterable[str] | None) -> set[str]:
    prefixes: set[str] = set()
    if not allowed_dotted_paths:
        return prefixes
    for path in allowed_dotted_paths:
        parts = path.split(".")
        for i in range(1, len(parts)):
            prefixes.add(".".join(parts[:i]))
    return prefixes


def _records_to_table(
    records: list[dict[str, Any]],
    *,
    allowed_dotted_paths: Iterable[str] | None,
    limits: ReaderLimits,
    source_name: str,
) -> RawTable:
    if not records:
        raise InputRejected(
            f"JSON source {source_name} contains zero records",
            source=source_name,
            reason="empty_table",
        )

    allowed_prefixes = _compute_allowed_prefixes(allowed_dotted_paths)
    header_order: list[str] = []
    header_set: set[str] = set()
    rows: list[dict[str, str]] = []

    for row_number, rec in enumerate(records, start=1):
        if len(rows) >= limits.max_rows:
            raise InputRejected(
                f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                source=source_name,
                reason="row_limit_exceeded",
                row=row_number,
            )
        if not isinstance(rec, dict):
            raise InputRejected(
                f"JSON record at index {row_number} in {source_name} must be an object",
                source=source_name,
                reason="invalid_json_record",
                row=row_number,
            )
        flat = _flatten_record(
            rec,
            allowed_prefixes=allowed_prefixes,
            limits=limits,
            source_name=source_name,
            row_number=row_number,
        )
        for key in flat:
            if key not in header_set:
                header_set.add(key)
                header_order.append(key)
        rows.append(flat)

    headers = validate_headers(header_order, limits=limits, source_name=source_name)
    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def parse_json(
    text: str,
    *,
    allowed_dotted_paths: Iterable[str] | None = None,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<json>",
) -> RawTable:
    """Parse a JSON array-of-objects string strictly into a RawTable."""
    if not text.strip():
        raise InputRejected(
            f"JSON source {source_name} is empty",
            source=source_name,
            reason="empty_file",
        )
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_make_no_duplicate_hook(source_name, None),
            parse_constant=_reject_constant(source_name, None),
        )
    except InputRejected:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        raise InputRejected(
            f"Malformed JSON in {source_name}: {exc}",
            source=source_name,
            reason="malformed_json",
        ) from exc

    _check_json_depth(parsed, limits=limits, source_name=source_name, row_number=None)
    if not isinstance(parsed, list):
        raise InputRejected(
            f"JSON source {source_name} must be a top-level array of objects",
            source=source_name,
            reason="invalid_json_root",
        )
    return _records_to_table(
        parsed,
        allowed_dotted_paths=allowed_dotted_paths,
        limits=limits,
        source_name=source_name,
    )


def parse_jsonl(
    text: str,
    *,
    allowed_dotted_paths: Iterable[str] | None = None,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<jsonl>",
) -> RawTable:
    """Parse a JSON Lines string strictly into a RawTable."""
    records: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if len(records) >= limits.max_rows:
            raise InputRejected(
                f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                source=source_name,
                reason="row_limit_exceeded",
                row=line_no,
            )
        try:
            obj = json.loads(
                stripped,
                object_pairs_hook=_make_no_duplicate_hook(source_name, line_no),
                parse_constant=_reject_constant(source_name, line_no),
            )
        except InputRejected:
            raise
        except (json.JSONDecodeError, ValueError) as exc:
            raise InputRejected(
                f"Malformed JSONL at line {line_no} in {source_name}: {exc}",
                source=source_name,
                reason="malformed_jsonl",
                row=line_no,
            ) from exc

        _check_json_depth(obj, limits=limits, source_name=source_name, row_number=line_no)
        if not isinstance(obj, dict):
            raise InputRejected(
                f"JSONL line {line_no} in {source_name} must be a JSON object",
                source=source_name,
                reason="invalid_json_record",
                row=line_no,
            )
        records.append(obj)

    if not records:
        raise InputRejected(
            f"JSONL source {source_name} contains zero records",
            source=source_name,
            reason="empty_table",
        )

    return _records_to_table(
        records,
        allowed_dotted_paths=allowed_dotted_paths,
        limits=limits,
        source_name=source_name,
    )


def read_json(
    path: Path | str,
    *,
    allowed_dotted_paths: Iterable[str] | None = None,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse a JSON array-of-objects file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    return parse_json(
        text,
        allowed_dotted_paths=allowed_dotted_paths,
        limits=limits,
        source_name=label,
    )


def read_jsonl(
    path: Path | str,
    *,
    allowed_dotted_paths: Iterable[str] | None = None,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse a JSON Lines (.jsonl) file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    return parse_jsonl(
        text,
        allowed_dotted_paths=allowed_dotted_paths,
        limits=limits,
        source_name=label,
    )
