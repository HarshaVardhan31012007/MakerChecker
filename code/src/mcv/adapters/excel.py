"""Strict Excel (.xlsx) reader (Phase 2).

Rules enforced (Architecture-Maker-Checker-UC01-v2.pdf, p. 23):
- Uses ``openpyxl`` in ``read_only=True, data_only=True`` mode (lazy import so
  offline containers without openpyxl remain importable and fail safe with
  ``InputRejected(reason="optional_dependency_missing")``).
- Formulas are read as their saved values, never evaluated.
- Macro-enabled ``.xlsm`` and legacy binary ``.xls`` are refused.
- Cells stored by Excel as numeric types (``int`` / ``float``) are recorded in
  ``ExcelReadResult.numeric_cells`` because Excel silently drops leading zeros
  and converts long numbers into scientific notation.
- Uniform size, row, column, and cell-length limits apply.
"""

from __future__ import annotations

import io
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import RawTable, check_cell_length, validate_headers


@dataclass(frozen=True)
class ExcelReadResult:
    """Parsed Excel sheet plus coordinates of cells stored as Excel numbers."""

    table: RawTable
    numeric_cells: tuple[tuple[int, str, str], ...] = ()


def parse_excel_rows(
    grid: Iterable[Sequence[Any]],
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<excel>",
) -> ExcelReadResult:
    """Convert raw openpyxl cell-value rows into an ExcelReadResult."""
    iterator = iter(grid)
    raw_header_row = next(iterator, None)
    if raw_header_row is None:
        raise InputRejected(
            f"Excel source {source_name} is empty",
            source=source_name,
            reason="empty_file",
        )

    raw_headers = ["" if cell is None else str(cell) for cell in raw_header_row]
    headers = validate_headers(raw_headers, limits=limits, source_name=source_name)

    rows: list[dict[str, str]] = []
    numeric_cells: list[tuple[int, str, str]] = []

    for row_number, raw_row in enumerate(iterator, start=2):
        # Skip trailing completely blank rows Excel sometimes pads into sheets.
        if all(cell is None or (isinstance(cell, str) and cell == "") for cell in raw_row):
            continue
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
        for col_name, cell in zip(headers, raw_row):
            if cell is None:
                text = ""
            elif isinstance(cell, bool):
                text = "true" if cell else "false"
            elif isinstance(cell, (int, float)):
                # Flag numeric cells — Excel drops leading zeros / emits scientific notation.
                text = str(cell)
                numeric_cells.append((row_number, col_name, text))
            else:
                text = str(cell)
            row_dict[col_name] = check_cell_length(
                text,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                column=col_name,
            )
        rows.append(row_dict)

    if not rows:
        raise InputRejected(
            f"Excel source {source_name} has headers but zero data rows",
            source=source_name,
            reason="empty_table",
        )

    return ExcelReadResult(
        table=RawTable(headers=headers, rows=tuple(rows), source_name=source_name),
        numeric_cells=tuple(numeric_cells),
    )


def read_excel(
    path: Path | str,
    *,
    sheet_name: str | None = None,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> ExcelReadResult:
    """Read an ``.xlsx`` workbook in read-only, values-only mode."""
    file_path = Path(path)
    label = source_name or file_path.name
    suffix = file_path.suffix.lower()
    if suffix in {".xlsm", ".xls", ".xlsb"}:
        raise InputRejected(
            f"Macro-enabled or legacy Excel format {suffix!r} is forbidden ({label})",
            source=label,
            reason="unsupported_format",
        )

    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    if not raw:
        raise InputRejected(
            f"Excel source {label} is empty",
            source=label,
            reason="empty_file",
        )

    try:
        import openpyxl  # type: ignore[import-not-found]
    except ImportError as exc:
        raise InputRejected(
            f"Cannot read Excel file {label}: optional dependency 'openpyxl' is not installed",
            source=label,
            reason="optional_dependency_missing",
        ) from exc

    wb = None
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        if sheet_name is not None:
            if sheet_name not in wb.sheetnames:
                raise InputRejected(
                    f"Worksheet {sheet_name!r} not found in {label}",
                    source=label,
                    reason="missing_worksheet",
                )
            ws = wb[sheet_name]
        else:
            ws = wb.active
        return parse_excel_rows(
            ws.iter_rows(values_only=True),
            limits=limits,
            source_name=label,
        )
    except InputRejected:
        raise
    except Exception as exc:
        raise InputRejected(
            f"Malformed Excel file {label}: {exc}",
            source=label,
            reason="malformed_excel",
        ) from exc
    finally:
        if wb is not None:
            wb.close()
