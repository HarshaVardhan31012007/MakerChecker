"""Strict Markdown pipe-table reader.

Rules enforced (Architecture-Maker-Checker-UC01-v2.pdf, pp. 23, 31-32):
- A separator row (e.g. |---|---|) is required immediately after the header row.
- Pipes inside cells must be escaped as ``\\|``; an unescaped pipe splits cells
  and causes a cell-count mismatch, rejecting the file (never realigned).
- Header-only tables (zero data rows) are rejected as failed feeds.
- Duplicate column headers are rejected; case-differing headers stay distinct.
- Uniform size, row, column, and cell-length limits apply.
"""

from __future__ import annotations

import re
from pathlib import Path

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import (
    RawTable,
    check_cell_length,
    decode_strict_bytes,
    validate_headers,
)

_SEPARATOR_CELL_RE = re.compile(r"^:?-{1,}:?$")


def _split_markdown_row(line: str, *, source_name: str, line_no: int) -> list[str]:
    """Split a Markdown pipe-table row respecting escaped pipes (\\|)."""
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        raise InputRejected(
            f"Malformed Markdown table row at line {line_no} in {source_name}",
            source=source_name,
            reason="malformed_markdown_row",
            row=line_no,
        )

    inner = stripped[1:-1]
    cells: list[str] = []
    buf: list[str] = []
    i = 0
    length = len(inner)
    while i < length:
        ch = inner[i]
        if ch == "\\" and i + 1 < length and inner[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(_SEPARATOR_CELL_RE.match(cell) for cell in cells)


def parse_markdown_table(
    text: str,
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<markdown>",
) -> RawTable:
    """Parse Markdown text containing a pipe table into a RawTable."""
    lines = text.splitlines()

    # Locate the first table header row (starts with '|').
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.strip().startswith("|"):
            start_idx = idx
            break

    if start_idx is None:
        raise InputRejected(
            f"No Markdown table found in {source_name}",
            source=source_name,
            reason="no_markdown_table",
        )

    raw_headers = _split_markdown_row(
        lines[start_idx], source_name=source_name, line_no=start_idx + 1
    )
    headers = validate_headers(raw_headers, limits=limits, source_name=source_name)

    sep_idx = start_idx + 1
    if sep_idx >= len(lines) or not lines[sep_idx].strip().startswith("|"):
        raise InputRejected(
            f"Missing Markdown table separator row in {source_name}",
            source=source_name,
            reason="missing_separator_row",
            row=sep_idx + 1,
        )

    sep_cells = _split_markdown_row(
        lines[sep_idx], source_name=source_name, line_no=sep_idx + 1
    )
    if len(sep_cells) != len(headers) or not _is_separator_row(sep_cells):
        raise InputRejected(
            f"Invalid Markdown table separator row at line {sep_idx + 1} in {source_name}",
            source=source_name,
            reason="invalid_separator_row",
            row=sep_idx + 1,
        )

    rows: list[dict[str, str]] = []
    for idx in range(sep_idx + 1, len(lines)):
        stripped = lines[idx].strip()
        if not stripped:
            # Stop at first blank line after table data.
            if rows:
                break
            continue
        if not stripped.startswith("|"):
            if rows:
                break
            raise InputRejected(
                f"Unexpected non-table content after separator at line {idx + 1} in {source_name}",
                source=source_name,
                reason="malformed_markdown_row",
                row=idx + 1,
            )

        if len(rows) >= limits.max_rows:
            raise InputRejected(
                f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                source=source_name,
                reason="row_limit_exceeded",
                row=idx + 1,
            )

        cells = _split_markdown_row(
            lines[idx], source_name=source_name, line_no=idx + 1
        )
        if len(cells) != len(headers):
            raise InputRejected(
                f"Row at line {idx + 1} in {source_name} has {len(cells)} cells "
                f"(expected {len(headers)})",
                source=source_name,
                reason="wrong_cell_count",
                row=idx + 1,
            )

        row_dict: dict[str, str] = {}
        for col_name, cell_val in zip(headers, cells):
            row_dict[col_name] = check_cell_length(
                cell_val,
                limits=limits,
                source_name=source_name,
                row_number=idx + 1,
                column=col_name,
            )
        rows.append(row_dict)

    if not rows:
        raise InputRejected(
            f"Markdown table in {source_name} has headers but zero data rows",
            source=source_name,
            reason="empty_table",
        )

    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def read_markdown_table(
    path: Path | str,
    *,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse a Markdown table file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    return parse_markdown_table(text, limits=limits, source_name=label)
