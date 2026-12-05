"""Strict CSV and TSV reader.

Rules enforced (Architecture-Maker-Checker-UC01-v2.pdf, pp. 23, 31-32):
- Strict UTF-8 (or ruleset-declared encoding); BOM stripped, invalid bytes refused.
- Windows CRLF line endings and spaces around headers handled cleanly; raw cell
  values are preserved verbatim (including quoted commas/newlines and leading zeros).
- Header-only files (zero data rows) are refused as failed feeds.
- Rows with wrong cell count are refused (never realigned).
- Duplicate headers are refused; case-differing headers stay distinct.
- Uniform size, row, column, and cell-length limits apply.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import (
    RawTable,
    check_cell_length,
    decode_strict_bytes,
    validate_headers,
)


def _detect_delimiter(text: str, *, suffix: str) -> str:
    ext = suffix.lower()
    if ext == ".tsv":
        return "\t"
    if ext == ".csv":
        return ","

    first_line = text.splitlines()[0] if text else ""
    if "\t" in first_line and "," not in first_line:
        return "\t"
    return ","


def parse_delimited(
    text: str,
    *,
    delimiter: str = ",",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<delimited>",
) -> RawTable:
    """Parse CSV or TSV text strictly into a RawTable."""
    if not text.strip():
        raise InputRejected(
            f"Delimited source {source_name} is empty",
            source=source_name,
            reason="empty_file",
        )

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        raw_headers = next(reader, None)
    except csv.Error as exc:
        raise InputRejected(
            f"Malformed delimited header in {source_name}: {exc}",
            source=source_name,
            reason="malformed_delimited",
            row=1,
        ) from exc

    if raw_headers is None:
        raise InputRejected(
            f"Delimited source {source_name} has no header row",
            source=source_name,
            reason="empty_file",
        )

    if len(raw_headers) == 1:
        alt = "\t" if delimiter == "," else ("," if delimiter == "\t" else "")
        # Reparse the original record so an alternate separator inside quotes
        # remains part of the header name instead of looking like a delimiter.
        alt_headers = []
        if alt and alt in raw_headers[0]:
            try:
                alternate = csv.reader(io.StringIO(text, newline=""), delimiter=alt, strict=True)
                alt_headers = next(alternate, [])
            except csv.Error:
                pass  # An invalid alternate parse does not indicate a mismatch.
        if len(alt_headers) > 1:
            raise InputRejected(
                f"Delimiter mismatch in {source_name}: expected {delimiter!r} "
                f"but header appears separated by {alt!r}",
                source=source_name,
                reason="delimiter_mismatch",
                row=1,
            )

    headers = validate_headers(raw_headers, limits=limits, source_name=source_name)

    rows: list[dict[str, str]] = []
    row_number = 1
    try:
        for raw_row in reader:
            row_number += 1
            if len(rows) >= limits.max_rows:
                raise InputRejected(
                    f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                    source=source_name,
                    reason="row_limit_exceeded",
                    row=row_number,
                )
            if len(raw_row) != len(headers):
                raise InputRejected(
                    f"Row {row_number} in {source_name} has {len(raw_row)} cells "
                    f"(expected {len(headers)})",
                    source=source_name,
                    reason="wrong_cell_count",
                    row=row_number,
                )
            row_dict: dict[str, str] = {}
            for col_name, cell_val in zip(headers, raw_row):
                row_dict[col_name] = check_cell_length(
                    cell_val,
                    limits=limits,
                    source_name=source_name,
                    row_number=row_number,
                    column=col_name,
                )
            rows.append(row_dict)
    except InputRejected:
        raise
    except csv.Error as exc:
        raise InputRejected(
            f"Malformed delimited row {row_number} in {source_name}: {exc}",
            source=source_name,
            reason="malformed_delimited",
            row=row_number,
        ) from exc

    if not rows:
        raise InputRejected(
            f"Delimited source {source_name} has headers but zero data rows",
            source=source_name,
            reason="empty_table",
        )

    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def read_delimited(
    path: Path | str,
    *,
    delimiter: str | None = None,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse a CSV or TSV file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    resolved_delimiter = (
        delimiter if delimiter is not None else _detect_delimiter(text, suffix=file_path.suffix)
    )
    return parse_delimited(
        text,
        delimiter=resolved_delimiter,
        limits=limits,
        source_name=label,
    )
