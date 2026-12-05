"""Strict Parquet and Avro readers for data-warehouse batch feeds.

Uses lazy optional imports (``pyarrow.parquet`` for Parquet, ``fastavro`` for
Avro) so offline environments without those binary wheels remain completely
importable and fail safe with ``InputRejected(reason="optional_dependency_missing")``
if a Parquet or Avro file is submitted without the optional driver installed.
"""

from __future__ import annotations

import io
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import RawTable, check_cell_length, validate_headers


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
    elif isinstance(value, (dict, list, tuple)):
        raise InputRejected(
            f"Nested container value for {column!r} at row {row_number} in {source_name} is forbidden",
            source=source_name,
            reason="nested_object_forbidden",
            row=row_number,
            column=column,
        )
    else:
        text = str(value)
    return check_cell_length(
        text,
        limits=limits,
        source_name=source_name,
        row_number=row_number,
        column=column,
    )


def records_to_raw_table(
    records: Iterable[Mapping[str, Any]],
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<columnar>",
) -> RawTable:
    """Convert an iterable of dict-like records from Parquet/Avro into a RawTable."""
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
        if not isinstance(rec, Mapping):
            raise InputRejected(
                f"Record {row_number} in {source_name} must be a mapping",
                source=source_name,
                reason="invalid_record",
                row=row_number,
            )
        row_dict: dict[str, str] = {}
        for raw_key, val in rec.items():
            key = str(raw_key).strip()
            if key not in header_set:
                header_set.add(key)
                header_order.append(key)
            row_dict[key] = _scalar_to_str(
                val,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                column=key,
            )
        rows.append(row_dict)

    if not rows:
        raise InputRejected(
            f"Columnar source {source_name} contains zero records",
            source=source_name,
            reason="empty_table",
        )

    headers = validate_headers(header_order, limits=limits, source_name=source_name)
    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def read_parquet(
    path: Path | str,
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse an Apache Parquet file (requires optional ``pyarrow``)."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    if not raw:
        raise InputRejected(
            f"Parquet source {label} is empty",
            source=label,
            reason="empty_file",
        )

    try:
        import pyarrow.parquet as pq  # type: ignore[import-not-found]
    except ImportError as exc:
        raise InputRejected(
            f"Cannot read Parquet file {label}: optional dependency 'pyarrow' is not installed",
            source=label,
            reason="optional_dependency_missing",
        ) from exc

    try:
        table = pq.read_table(io.BytesIO(raw))
        records = table.to_pylist()
    except Exception as exc:
        raise InputRejected(
            f"Malformed Parquet file {label}: {exc}",
            source=label,
            reason="malformed_parquet",
        ) from exc

    return records_to_raw_table(records, limits=limits, source_name=label)


def read_avro(
    path: Path | str,
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse an Apache Avro container file (requires optional ``fastavro``)."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    if not raw:
        raise InputRejected(
            f"Avro source {label} is empty",
            source=label,
            reason="empty_file",
        )

    try:
        import fastavro  # type: ignore[import-not-found]
    except ImportError as exc:
        raise InputRejected(
            f"Cannot read Avro file {label}: optional dependency 'fastavro' is not installed",
            source=label,
            reason="optional_dependency_missing",
        ) from exc

    try:
        records = list(fastavro.reader(io.BytesIO(raw)))
    except Exception as exc:
        raise InputRejected(
            f"Malformed Avro file {label}: {exc}",
            source=label,
            reason="malformed_avro",
        ) from exc

    return records_to_raw_table(records, limits=limits, source_name=label)
