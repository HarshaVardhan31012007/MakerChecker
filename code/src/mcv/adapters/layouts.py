"""Wide and paired-column layout demappers (Phase 2).

Turns wide tables (one row per request, one column per field) and paired-column
tables (e.g. ``routing_old`` and ``routing_new``) into canonical long-layout
``RawTable`` records so the validation core never needs layout-specific logic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits
from mcv.adapters.text import RawTable, check_cell_length

_SYNTH_LINE_ID = "__demapped_line_id__"
_SYNTH_FIELD = "__demapped_field__"
_SYNTH_OLD = "__demapped_old_value__"
_SYNTH_NEW = "__demapped_new_value__"
_SYNTH_ACTION = "__demapped_action__"


def _extract_key_cols(columns_spec: Mapping[str, Any]) -> set[str]:
    cols: set[str] = set()
    for val in columns_spec.values():
        if isinstance(val, str):
            cols.add(val)
        elif isinstance(val, Sequence) and not isinstance(val, (bytes, bytearray)):
            cols.update(str(v) for v in val)
    return cols


def _extract_ignore_cols(source_spec: Mapping[str, Any]) -> set[str]:
    raw = source_spec.get("ignore") or []
    return {str(c) for c in raw}


def demap_wide_table(
    table: RawTable,
    source_spec: Mapping[str, Any],
    *,
    source_key: str,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> tuple[RawTable, dict[str, Any]]:
    """Demap a ``layout: wide`` table into a canonical long-layout RawTable + spec."""
    columns_spec = source_spec.get("columns")
    if not isinstance(columns_spec, Mapping):
        raise InputRejected(
            f"Wide source {source_key!r} is missing 'columns'",
            source=source_key,
            reason="invalid_source_config",
        )

    raw_field_cols = source_spec.get("field_columns")
    if (
        not isinstance(raw_field_cols, Sequence)
        or isinstance(raw_field_cols, (str, bytes))
        or not raw_field_cols
    ):
        raise InputRejected(
            f"Wide source {source_key!r} requires a non-empty 'field_columns' list",
            source=source_key,
            reason="invalid_source_config",
        )
    field_cols = [str(c) for c in raw_field_cols]

    key_cols = _extract_key_cols(columns_spec)
    ignore_cols = _extract_ignore_cols(source_spec)
    header_set = set(table.headers)

    missing = [c for c in [*key_cols, *field_cols] if c not in header_set]
    if missing:
        raise InputRejected(
            f"Wide source {source_key!r} ({table.source_name}) is missing column(s): {missing}",
            source=source_key,
            reason="missing_mapped_column",
            column=missing[0],
        )

    allowed = key_cols | set(field_cols) | ignore_cols
    unmapped = [c for c in table.headers if c not in allowed]
    if unmapped:
        raise InputRejected(
            f"Wide source {source_key!r} ({table.source_name}) has unmapped column(s): {unmapped}",
            source=source_key,
            reason="unmapped_column",
            column=unmapped[0],
        )

    default_action = str(source_spec.get("default_action", "UPDATE"))
    base_id_col = columns_spec.get("line_id") or columns_spec.get("event_id")
    out_rows: list[dict[str, str]] = []

    for row_idx, row in enumerate(table.rows, start=1):
        row_prefix = row[str(base_id_col)] if base_id_col and str(base_id_col) in row else str(row_idx)
        for col_name in field_cols:
            val = row[col_name]
            if val == "":
                continue
            if len(out_rows) >= limits.max_rows:
                raise InputRejected(
                    f"Demapped row count in {table.source_name} exceeds limit ({limits.max_rows})",
                    source=source_key,
                    reason="row_limit_exceeded",
                    row=row_idx,
                )
            demapped = {k: row[k] for k in key_cols if k in row}
            demapped[_SYNTH_LINE_ID] = check_cell_length(
                f"{row_prefix}:{col_name}",
                limits=limits,
                source_name=table.source_name,
                row_number=row_idx,
            )
            demapped[_SYNTH_FIELD] = col_name
            demapped[_SYNTH_OLD] = ""
            demapped[_SYNTH_NEW] = val
            demapped[_SYNTH_ACTION] = default_action
            out_rows.append(demapped)

    if not out_rows:
        raise InputRejected(
            f"Wide source {source_key!r} ({table.source_name}) produced zero field changes",
            source=source_key,
            reason="empty_table",
        )

    new_columns = dict(columns_spec)
    if source_key == "request":
        new_columns["line_id"] = _SYNTH_LINE_ID
        new_columns["field"] = [_SYNTH_FIELD, _SYNTH_FIELD]
    else:
        new_columns["event_id"] = _SYNTH_LINE_ID
        new_columns["field"] = _SYNTH_FIELD
    new_columns.setdefault("action", _SYNTH_ACTION)
    new_columns["old_value"] = _SYNTH_OLD
    new_columns["new_value"] = _SYNTH_NEW

    new_spec = {**source_spec, "layout": "long", "columns": new_columns}
    headers = tuple(out_rows[0].keys())
    return RawTable(headers=headers, rows=tuple(out_rows), source_name=table.source_name), new_spec


def demap_paired_table(
    table: RawTable,
    source_spec: Mapping[str, Any],
    *,
    source_key: str,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> tuple[RawTable, dict[str, Any]]:
    """Demap a ``layout: paired`` table (e.g. routing_old / routing_new) into long layout."""
    columns_spec = source_spec.get("columns")
    if not isinstance(columns_spec, Mapping):
        raise InputRejected(
            f"Paired source {source_key!r} is missing 'columns'",
            source=source_key,
            reason="invalid_source_config",
        )

    raw_pairs = source_spec.get("paired_columns")
    if not isinstance(raw_pairs, Mapping) or not raw_pairs:
        raise InputRejected(
            f"Paired source {source_key!r} requires a non-empty 'paired_columns' mapping",
            source=source_key,
            reason="invalid_source_config",
        )

    pairs: list[tuple[str, str, str]] = []
    pair_src_cols: list[str] = []
    for field_name, pair_def in raw_pairs.items():
        if isinstance(pair_def, Mapping) and "old" in pair_def and "new" in pair_def:
            old_col, new_col = str(pair_def["old"]), str(pair_def["new"])
        elif isinstance(pair_def, Sequence) and not isinstance(pair_def, (str, bytes)) and len(pair_def) == 2:
            old_col, new_col = str(pair_def[0]), str(pair_def[1])
        else:
            raise InputRejected(
                f"Paired column spec for {field_name!r} must be {{old, new}} or [old, new]",
                source=source_key,
                reason="invalid_source_config",
                column=str(field_name),
            )
        pairs.append((str(field_name), old_col, new_col))
        pair_src_cols.extend([old_col, new_col])

    key_cols = _extract_key_cols(columns_spec)
    ignore_cols = _extract_ignore_cols(source_spec)
    header_set = set(table.headers)

    missing = [c for c in [*key_cols, *pair_src_cols] if c not in header_set]
    if missing:
        raise InputRejected(
            f"Paired source {source_key!r} ({table.source_name}) is missing column(s): {missing}",
            source=source_key,
            reason="missing_mapped_column",
            column=missing[0],
        )

    allowed = key_cols | set(pair_src_cols) | ignore_cols
    unmapped = [c for c in table.headers if c not in allowed]
    if unmapped:
        raise InputRejected(
            f"Paired source {source_key!r} ({table.source_name}) has unmapped column(s): {unmapped}",
            source=source_key,
            reason="unmapped_column",
            column=unmapped[0],
        )

    default_action = str(source_spec.get("default_action", "UPDATE"))
    base_id_col = columns_spec.get("line_id") or columns_spec.get("event_id")
    out_rows: list[dict[str, str]] = []

    for row_idx, row in enumerate(table.rows, start=1):
        row_prefix = row[str(base_id_col)] if base_id_col and str(base_id_col) in row else str(row_idx)
        for field_name, old_col, new_col in pairs:
            old_val = row[old_col]
            new_val = row[new_col]
            if old_val == "" and new_val == "":
                continue
            if len(out_rows) >= limits.max_rows:
                raise InputRejected(
                    f"Demapped row count in {table.source_name} exceeds limit ({limits.max_rows})",
                    source=source_key,
                    reason="row_limit_exceeded",
                    row=row_idx,
                )
            demapped = {k: row[k] for k in key_cols if k in row}
            demapped[_SYNTH_LINE_ID] = check_cell_length(
                f"{row_prefix}:{field_name}",
                limits=limits,
                source_name=table.source_name,
                row_number=row_idx,
            )
            demapped[_SYNTH_FIELD] = field_name
            demapped[_SYNTH_OLD] = old_val
            demapped[_SYNTH_NEW] = new_val
            demapped[_SYNTH_ACTION] = default_action
            out_rows.append(demapped)

    if not out_rows:
        raise InputRejected(
            f"Paired source {source_key!r} ({table.source_name}) produced zero field changes",
            source=source_key,
            reason="empty_table",
        )

    new_columns = dict(columns_spec)
    if source_key == "request":
        new_columns["line_id"] = _SYNTH_LINE_ID
        new_columns["field"] = [_SYNTH_FIELD, _SYNTH_FIELD]
    else:
        new_columns["event_id"] = _SYNTH_LINE_ID
        new_columns["field"] = _SYNTH_FIELD
    new_columns.setdefault("action", _SYNTH_ACTION)
    new_columns["old_value"] = _SYNTH_OLD
    new_columns["new_value"] = _SYNTH_NEW

    new_spec = {**source_spec, "layout": "long", "columns": new_columns}
    headers = tuple(out_rows[0].keys())
    return RawTable(headers=headers, rows=tuple(out_rows), source_name=table.source_name), new_spec
