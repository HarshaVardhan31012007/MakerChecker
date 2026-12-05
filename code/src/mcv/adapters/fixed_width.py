"""Strict fixed-width flat-file reader (stdlib only) for mainframe exports (.dat/.txt/.fwf).

Rules enforced:
- Column widths must be declared explicitly (never guessed).
- Every data line must match the exact expected total record width; truncated
  or overlong lines raise ``InputRejected(reason="wrong_line_length")`` (never
  silently padded or truncated).
- Raw field slices are trimmed of fixed-width padding spaces on the right/left
  only when ``strip_padding=True`` (default), while preserving leading zeros
  and exact text.
- Header-only or empty files are refused as failed feeds.
- Enforces uniform file-size, row-count, column-count, and cell-length limits.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import (
    RawTable,
    check_cell_length,
    decode_strict_bytes,
    validate_headers,
)

WidthSpec = Mapping[str, int] | Sequence[tuple[str, int]]


def _normalise_widths(
    widths: WidthSpec,
    *,
    source_name: str,
) -> list[tuple[str, int]]:
    if isinstance(widths, Mapping):
        items = list(widths.items())
    elif isinstance(widths, Sequence) and not isinstance(widths, (str, bytes)):
        items = list(widths)
    else:
        raise InputRejected(
            f"Fixed-width source {source_name} requires a 'widths' mapping or list of (name, width)",
            source=source_name,
            reason="invalid_width_spec",
        )

    if not items:
        raise InputRejected(
            f"Fixed-width source {source_name} has empty 'widths' specification",
            source=source_name,
            reason="invalid_width_spec",
        )

    normalised: list[tuple[str, int]] = []
    for entry in items:
        if not isinstance(entry, tuple) or len(entry) != 2:
            raise InputRejected(
                f"Invalid width entry {entry!r} in {source_name}",
                source=source_name,
                reason="invalid_width_spec",
            )
        col_name, raw_width = entry
        if not isinstance(col_name, str) or not col_name.strip():
            raise InputRejected(
                f"Invalid column name {col_name!r} in fixed-width spec for {source_name}",
                source=source_name,
                reason="invalid_width_spec",
            )
        try:
            width = int(raw_width)
        except (TypeError, ValueError) as exc:
            raise InputRejected(
                f"Invalid width {raw_width!r} for column {col_name!r} in {source_name}",
                source=source_name,
                reason="invalid_width_spec",
                column=col_name,
            ) from exc
        if width <= 0:
            raise InputRejected(
                f"Width for column {col_name!r} in {source_name} must be > 0 (got {width})",
                source=source_name,
                reason="invalid_width_spec",
                column=col_name,
            )
        normalised.append((col_name, width))
    return normalised


def parse_fixed_width(
    text: str,
    *,
    widths: WidthSpec,
    has_header: bool = False,
    strip_padding: bool = True,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<fixed_width>",
) -> RawTable:
    """Parse fixed-width flat-file text strictly into a RawTable."""
    if not text.strip():
        raise InputRejected(
            f"Fixed-width source {source_name} is empty",
            source=source_name,
            reason="empty_file",
        )

    spec = _normalise_widths(widths, source_name=source_name)
    headers = validate_headers(
        [name for name, _ in spec],
        limits=limits,
        source_name=source_name,
    )
    expected_len = sum(width for _, width in spec)

    lines = text.splitlines()
    start_idx = 1 if has_header else 0
    if has_header and lines:
        if len(lines[0]) != expected_len:
            raise InputRejected(
                f"Header line in {source_name} has length {len(lines[0])} "
                f"(expected {expected_len})",
                source=source_name,
                reason="wrong_line_length",
                row=1,
            )

    rows: list[dict[str, str]] = []
    for line_no in range(start_idx + 1, len(lines) + 1):
        line = lines[line_no - 1]
        if len(rows) >= limits.max_rows:
            raise InputRejected(
                f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                source=source_name,
                reason="row_limit_exceeded",
                row=line_no,
            )
        if len(line) != expected_len:
            raise InputRejected(
                f"Line {line_no} in {source_name} has length {len(line)} "
                f"(expected {expected_len})",
                source=source_name,
                reason="wrong_line_length",
                row=line_no,
            )

        offset = 0
        row_dict: dict[str, str] = {}
        for col_name, (_, width) in zip(headers, spec):
            raw_slice = line[offset : offset + width]
            offset += width
            val = raw_slice.strip() if strip_padding else raw_slice
            row_dict[col_name] = check_cell_length(
                val,
                limits=limits,
                source_name=source_name,
                row_number=line_no,
                column=col_name,
            )
        rows.append(row_dict)

    if not rows:
        raise InputRejected(
            f"Fixed-width source {source_name} has zero data rows",
            source=source_name,
            reason="empty_table",
        )

    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def read_fixed_width(
    path: Path | str,
    *,
    widths: WidthSpec,
    has_header: bool = False,
    strip_padding: bool = True,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse a fixed-width flat file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    return parse_fixed_width(
        text,
        widths=widths,
        has_header=has_header,
        strip_padding=strip_padding,
        limits=limits,
        source_name=label,
    )
