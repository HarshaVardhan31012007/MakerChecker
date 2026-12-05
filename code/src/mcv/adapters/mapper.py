"""Source-to-model mapping and top-level load_inputs / load_header hand-offs.

Hand-offs:
- ``load_inputs(data_dir, sources) -> Inputs`` (to Core & Features)
- ``load_header(data_dir, sources) -> list[HeaderRow]`` — ID columns only (to Features)
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from mcv.adapters.columnar import read_avro, read_parquet
from mcv.adapters.delimited import read_delimited
from mcv.adapters.errors import InputRejected
from mcv.adapters.excel import read_excel
from mcv.adapters.fixed_width import read_fixed_width
from mcv.adapters.json_reader import read_json, read_jsonl
from mcv.adapters.layouts import demap_paired_table, demap_wide_table
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.markdown import read_markdown_table
from mcv.adapters.models import (
    ChangeEvent,
    DocumentFile,
    EvidenceRow,
    HeaderRow,
    Inputs,
    RequestRow,
)
from mcv.adapters.text import RawTable
from mcv.adapters.xml_reader import read_xml

_DEFAULT_FILENAMES: dict[str, str] = {
    "request": "source-request.md",
    "change_log": "actual-changes-done.md",
    "request_header": "expected-results.md",
    "evidence": "evidence_register.csv",
}

_EXT_TO_FORMAT: dict[str, str] = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".csv": "csv",
    ".tsv": "tsv",
    ".json": "json",
    ".jsonl": "jsonl",
    ".ndjson": "jsonl",
    ".xml": "xml",
    ".fwf": "fixed_width",
    ".dat": "fixed_width",
    ".parquet": "parquet",
    ".avro": "avro",
    ".xlsx": "xlsx",
}

_SUPPORTED_FORMATS = frozenset(
    {
        "markdown",
        "csv",
        "tsv",
        "json",
        "jsonl",
        "xml",
        "fixed_width",
        "parquet",
        "avro",
        "xlsx",
    }
)


def _extract_mapped_columns(columns_spec: Mapping[str, Any]) -> list[str]:
    """Flatten ruleset ``columns`` values (str or list[str]) into a list of source names."""
    mapped: list[str] = []
    for std_name, src_spec in columns_spec.items():
        if isinstance(src_spec, str):
            mapped.append(src_spec)
        elif isinstance(src_spec, Sequence) and not isinstance(src_spec, (bytes, bytearray)):
            for item in src_spec:
                if not isinstance(item, str):
                    raise InputRejected(
                        f"Invalid column mapping for {std_name!r}: expected string",
                        reason="invalid_source_config",
                        column=std_name,
                    )
                mapped.append(item)
        else:
            raise InputRejected(
                f"Invalid column mapping for {std_name!r}: expected string or list of strings",
                reason="invalid_source_config",
                column=std_name,
            )
    return mapped


def _extract_ignored_columns(source_spec: Mapping[str, Any]) -> set[str]:
    raw_ignore = source_spec.get("ignore") or []
    if not isinstance(raw_ignore, Sequence) or isinstance(raw_ignore, (str, bytes)):
        raise InputRejected(
            "Source 'ignore' must be a list of column names",
            reason="invalid_source_config",
        )
    return {str(col) for col in raw_ignore}


def _resolve_source_path(
    data_dir: Path | str | Mapping[str, Path | str],
    source_key: str,
    source_spec: Mapping[str, Any],
) -> Path:
    if isinstance(data_dir, Mapping):
        if source_key in data_dir:
            return Path(data_dir[source_key])
        base_dir = Path(data_dir["default"]) if "default" in data_dir else None
    else:
        base_dir = Path(data_dir)

    explicit = source_spec.get("path") or source_spec.get("file")
    if explicit:
        candidate = Path(str(explicit))
        if candidate.is_absolute():
            return candidate
        if base_dir is not None:
            return base_dir / candidate
        return candidate

    default_name = _DEFAULT_FILENAMES.get(source_key)
    if default_name and base_dir is not None:
        return base_dir / default_name

    raise InputRejected(
        f"No file path configured for source {source_key!r}",
        source=source_key,
        reason="missing_source_path",
    )


def _resolve_format(path: Path, source_spec: Mapping[str, Any], *, source_key: str) -> str:
    declared = source_spec.get("format")
    if declared is not None:
        fmt = str(declared).strip().lower()
    else:
        fmt = _EXT_TO_FORMAT.get(path.suffix.lower(), "")

    if fmt not in _SUPPORTED_FORMATS:
        raise InputRejected(
            f"Unsupported input format {fmt or path.suffix!r} for source {source_key!r} ({path.name})",
            source=source_key,
            reason="unsupported_format",
        )
    return fmt


def validate_table_against_source(
    table: RawTable,
    source_spec: Mapping[str, Any],
    *,
    source_key: str,
) -> None:
    """Enforce strict ruleset column contract (exact case-sensitive matching).

    - Every mapped column must exist in the file headers (and every row).
    - Every file column must be either mapped or explicitly ignored.
    """
    columns_spec = source_spec.get("columns")
    if not isinstance(columns_spec, Mapping) or not columns_spec:
        raise InputRejected(
            f"Source {source_key!r} is missing a 'columns' mapping in ruleset",
            source=source_key,
            reason="invalid_source_config",
        )

    mapped_list = _extract_mapped_columns(columns_spec)
    mapped_set = set(mapped_list)
    ignored_set = _extract_ignored_columns(source_spec)
    allowed_set = mapped_set | ignored_set
    header_set = set(table.headers)

    # 1. Missing mapped columns -> INPUT_REJECTED
    missing = [col for col in mapped_list if col not in header_set]
    if missing:
        raise InputRejected(
            f"Source {source_key!r} ({table.source_name}) is missing mapped column(s): {missing}",
            source=source_key,
            reason="missing_mapped_column",
            column=missing[0],
        )

    # 2. Unmapped & non-ignored columns -> INPUT_REJECTED
    unmapped = [col for col in table.headers if col not in allowed_set]
    if unmapped:
        raise InputRejected(
            f"Source {source_key!r} ({table.source_name}) has unmapped column(s) "
            f"not listed in 'ignore': {unmapped}",
            source=source_key,
            reason="unmapped_column",
            column=unmapped[0],
        )

    # 3. Verify every row (important for JSON/JSONL where keys can vary per object)
    for idx, row in enumerate(table.rows, start=1):
        for col in mapped_list:
            if col not in row:
                raise InputRejected(
                    f"Row {idx} in {source_key!r} ({table.source_name}) is missing mapped column {col!r}",
                    source=source_key,
                    reason="missing_mapped_column",
                    row=idx,
                    column=col,
                )


def _read_and_normalise_source(
    path: Path | str,
    source_spec: Mapping[str, Any],
    *,
    source_key: str,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> tuple[RawTable, bytes, Mapping[str, Any]]:
    """Read a source file, demap wide/paired layouts if configured, and validate columns."""
    layout = str(source_spec.get("layout", "long")).strip().lower()
    if layout not in {"long", "wide", "paired"}:
        raise InputRejected(
            f"Unsupported layout {layout!r} for source {source_key!r}",
            source=source_key,
            reason="unsupported_layout",
        )

    file_path = Path(path)
    fmt = _resolve_format(file_path, source_spec, source_key=source_key)
    encoding = str(source_spec.get("encoding", "utf-8"))

    # Read raw bytes first for size check & fingerprinting.
    raw_bytes = read_bytes_limited(file_path, limits=limits, source_name=source_key)

    columns_spec = source_spec.get("columns") or {}
    allowed_paths: list[str] = []
    if isinstance(columns_spec, Mapping):
        allowed_paths.extend(_extract_mapped_columns(columns_spec))
    allowed_paths.extend(_extract_ignored_columns(source_spec))

    if fmt == "markdown":
        table = read_markdown_table(
            file_path, encoding=encoding, limits=limits, source_name=file_path.name
        )
    elif fmt == "csv":
        delimiter = source_spec.get("delimiter", ",")
        table = read_delimited(
            file_path,
            delimiter=str(delimiter),
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "tsv":
        delimiter = source_spec.get("delimiter", "\t")
        table = read_delimited(
            file_path,
            delimiter=str(delimiter),
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "json":
        table = read_json(
            file_path,
            allowed_dotted_paths=allowed_paths,
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "jsonl":
        table = read_jsonl(
            file_path,
            allowed_dotted_paths=allowed_paths,
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "xml":
        record_tag = source_spec.get("record_tag")
        table = read_xml(
            file_path,
            record_tag=str(record_tag) if record_tag else None,
            allowed_dotted_paths=allowed_paths,
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "fixed_width":
        widths = source_spec.get("widths")
        if not widths:
            raise InputRejected(
                f"Fixed-width source {source_key!r} requires 'widths' in ruleset",
                source=source_key,
                reason="invalid_width_spec",
            )
        has_header = str(source_spec.get("has_header", "false")).strip().lower() == "true"
        table = read_fixed_width(
            file_path,
            widths=widths,
            has_header=has_header,
            encoding=encoding,
            limits=limits,
            source_name=file_path.name,
        )
    elif fmt == "parquet":
        table = read_parquet(file_path, limits=limits, source_name=file_path.name)
    elif fmt == "avro":
        table = read_avro(file_path, limits=limits, source_name=file_path.name)
    elif fmt == "xlsx":
        sheet_name = source_spec.get("sheet_name")
        excel_res = read_excel(
            file_path,
            sheet_name=str(sheet_name) if sheet_name else None,
            limits=limits,
            source_name=file_path.name,
        )
        table = excel_res.table
    else:  # pragma: no cover - guarded by _resolve_format
        raise InputRejected(
            f"Unsupported format {fmt!r}",
            source=source_key,
            reason="unsupported_format",
        )

    effective_spec: Mapping[str, Any] = source_spec
    if layout == "wide":
        table, effective_spec = demap_wide_table(
            table, source_spec, source_key=source_key, limits=limits
        )
    elif layout == "paired":
        table, effective_spec = demap_paired_table(
            table, source_spec, source_key=source_key, limits=limits
        )

    validate_table_against_source(table, effective_spec, source_key=source_key)
    return table, raw_bytes, effective_spec


def read_source_table(
    path: Path | str,
    source_spec: Mapping[str, Any],
    *,
    source_key: str,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> tuple[RawTable, bytes]:
    """Read a single source file according to its ruleset spec and validate columns."""
    table, raw_bytes, _ = _read_and_normalise_source(
        path, source_spec, source_key=source_key, limits=limits
    )
    return table, raw_bytes


def _col(columns: Mapping[str, Any], key: str, *, required: bool = True) -> str | None:
    val = columns.get(key)
    if val is None:
        if required:
            raise InputRejected(
                f"Ruleset source mapping is missing required standard column {key!r}",
                reason="invalid_source_config",
                column=key,
            )
        return None
    if not isinstance(val, str):
        raise InputRejected(
            f"Ruleset column mapping for {key!r} must be a single column name",
            reason="invalid_source_config",
            column=key,
        )
    return val


def _map_requests(table: RawTable, source_spec: Mapping[str, Any]) -> tuple[RequestRow, ...]:
    cols = source_spec["columns"]
    line_id_col = _col(cols, "line_id")
    request_id_col = _col(cols, "request_id")
    customer_id_col = _col(cols, "customer_id")
    action_col = _col(cols, "action")
    old_val_col = _col(cols, "old_value")
    new_val_col = _col(cols, "new_value")

    field_spec = cols.get("field")
    if isinstance(field_spec, str):
        field_code_col = field_spec
        field_label_col = field_spec
    elif isinstance(field_spec, Sequence) and len(field_spec) == 2:
        field_code_col, field_label_col = str(field_spec[0]), str(field_spec[1])
    else:
        raise InputRejected(
            "Request source 'field' mapping must be a column name or [field_code, field_label]",
            source="request",
            reason="invalid_source_config",
            column="field",
        )

    data_type_col = _col(cols, "data_type", required=False)
    required_col = _col(cols, "required", required=False)
    second_approval_col = _col(cols, "second_approval", required=False)
    evidence_req_col = _col(cols, "evidence_required", required=False)
    order_col = _col(cols, "order", required=False)

    seen_line_ids: set[str] = set()
    records: list[RequestRow] = []
    for idx, row in enumerate(table.rows, start=1):
        line_id = row[line_id_col]  # type: ignore[index]
        if line_id in seen_line_ids:
            raise InputRejected(
                f"Duplicate request line_id {line_id!r} at row {idx} in {table.source_name}",
                source="request",
                reason="duplicate_line_id",
                row=idx,
                column=line_id_col,
            )
        seen_line_ids.add(line_id)
        records.append(
            RequestRow(
                line_id=line_id,
                request_id=row[request_id_col],  # type: ignore[index]
                customer_id=row[customer_id_col],  # type: ignore[index]
                field_code=row[field_code_col],
                field_label=row[field_label_col],
                action=row[action_col],  # type: ignore[index]
                old_value=row[old_val_col],  # type: ignore[index]
                new_value=row[new_val_col],  # type: ignore[index]
                data_type=row[data_type_col] if data_type_col else "",
                required=row[required_col] if required_col else "",
                second_approval=row[second_approval_col] if second_approval_col else "",
                evidence_required=row[evidence_req_col] if evidence_req_col else "",
                order=row[order_col] if order_col else "",
                source_file=table.source_name,
                source_row=idx,
            )
        )
    return tuple(records)


def _map_change_events(table: RawTable, source_spec: Mapping[str, Any]) -> tuple[ChangeEvent, ...]:
    cols = source_spec["columns"]
    event_id_col = _col(cols, "event_id")
    request_id_col = _col(cols, "request_id")
    request_ref_col = _col(cols, "request_ref", required=False)
    customer_id_col = _col(cols, "customer_id")
    field_col = _col(cols, "field")
    action_col = _col(cols, "action")
    old_val_col = _col(cols, "old_value")
    new_val_col = _col(cols, "new_value")
    at_col = _col(cols, "at")

    actions_map = source_spec.get("actions") or {}
    if not isinstance(actions_map, Mapping):
        raise InputRejected(
            "change_log 'actions' must be a mapping",
            source="change_log",
            reason="invalid_source_config",
        )

    events: list[ChangeEvent] = []
    for idx, row in enumerate(table.rows, start=1):
        raw_action = row[action_col]  # type: ignore[index]
        if not actions_map:
            mapped_action = raw_action
        elif raw_action in actions_map:
            mapped_action = str(actions_map[raw_action])
        else:
            # Not in the source's action mapping: never let it pass as a standard word, even when it
            # happens to spell one (a raw "UPDATE"). The engine reports UNSUPPORTED_ACTION.
            mapped_action = f"UNMAPPED:{raw_action}"
        events.append(
            ChangeEvent(
                event_id=row[event_id_col],  # type: ignore[index]
                request_id=row[request_id_col],  # type: ignore[index]
                request_ref=row[request_ref_col] if request_ref_col else "",
                customer_id=row[customer_id_col],  # type: ignore[index]
                field=row[field_col],  # type: ignore[index]
                action=mapped_action,
                old_value=row[old_val_col],  # type: ignore[index]
                new_value=row[new_val_col],  # type: ignore[index]
                at=row[at_col],  # type: ignore[index]
                source_file=table.source_name,
                source_row=idx,
            )
        )
    return tuple(events)


def _map_evidence(table: RawTable, source_spec: Mapping[str, Any]) -> tuple[EvidenceRow, ...]:
    cols = source_spec["columns"]
    request_id_col = _col(cols, "request_id")
    line_id_col = _col(cols, "line_id")
    document_ref_col = _col(cols, "document_ref")
    document_sha256_col = _col(cols, "document_sha256")

    rows: list[EvidenceRow] = []
    for idx, row in enumerate(table.rows, start=1):
        rows.append(
            EvidenceRow(
                request_id=row[request_id_col],  # type: ignore[index]
                line_id=row[line_id_col],  # type: ignore[index]
                document_ref=row[document_ref_col],  # type: ignore[index]
                file_format=row[cols["file_format"]] if "file_format" in cols else "",
                extracted_value=row[cols["extracted_value"]] if "extracted_value" in cols else "",
                doc_customer_id=row[cols["doc_customer_id"]] if "doc_customer_id" in cols else "",
                expires_at=row[cols["expires_at"]] if "expires_at" in cols else "",
                signature_verified=row[cols["signature_verified"]] if "signature_verified" in cols else "",
                document_status=row[cols["document_status"]] if "document_status" in cols else "",
                document_type=row[cols["document_type"]] if "document_type" in cols else "",
                uploaded_at=row[cols["uploaded_at"]] if "uploaded_at" in cols else "",
                document_sha256=row[document_sha256_col],  # type: ignore[index]
                source_file=table.source_name,
                source_row=idx,
            )
        )
    return tuple(rows)


def _safe_document_ref(ref: str) -> bool:
    """A register reference is read only if it is a plain relative path inside the evidence folder."""
    if not ref or ref.startswith(("/", "~")) or "\\" in ref or ":" in ref or "\x00" in ref:
        return False
    return all(part not in ("", ".", "..") for part in ref.split("/"))


def _document_fingerprints(
    evidence_path: Path, rows: Sequence[EvidenceRow], limits: ReaderLimits
) -> tuple[DocumentFile, ...]:
    """SHA-256 of each document the register names, read from the evidence folder.

    Always returns a tuple: the files were checked, so a missing one is reported by the engine as
    EVIDENCE_MISSING instead of the register being trusted. References that are unsafe, leave the
    folder, are symlinks, or exceed the file-size limit are never read.
    """
    base = evidence_path.parent.resolve()
    found: dict[str, str] = {}
    for row in rows:
        ref = row.document_ref.strip()
        if ref in found or not _safe_document_ref(ref):
            continue
        candidate = base.joinpath(*ref.split("/"))
        try:
            inside = [candidate, *(p for p in candidate.parents if base in p.parents)]
            if any(p.is_symlink() for p in inside):      # the file or a folder below base
                continue
            resolved = candidate.resolve(strict=True)
            if base not in resolved.parents or not resolved.is_file():
                continue
            if resolved.stat().st_size > limits.max_file_bytes:
                continue
            found[ref] = hashlib.sha256(resolved.read_bytes()).hexdigest()
        except (OSError, RuntimeError):
            continue
    return tuple(DocumentFile(ref, digest) for ref, digest in sorted(found.items()))


def _compute_fingerprint(raw_by_source: Mapping[str, bytes]) -> str:
    hasher = hashlib.sha256()
    for key in sorted(raw_by_source):
        hasher.update(key.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(raw_by_source[key])
        hasher.update(b"\x00")
    return hasher.hexdigest()


def load_inputs(
    data_dir: Path | str | Mapping[str, Path | str],
    sources: Mapping[str, Any],
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> Inputs:
    """Load request, change_log, and evidence sources into Core ``Inputs``.

    Args:
        data_dir: Directory containing source files, or a mapping of source keys
            (``request``, ``change_log``, ``evidence``) to file paths (with optional
            ``default`` directory).
        sources: The ``sources`` mapping from the parsed ruleset.
        limits: Resource limits applied uniformly across all readers.

    Returns:
        ``Inputs`` containing parsed ``RequestRow``, ``ChangeEvent``, and
        ``EvidenceRow`` tuples plus a deterministic SHA-256 ``input_fingerprint``.

    Raises:
        InputRejected: If any source is missing, unreadable, malformed, exceeds
            limits, or violates the ruleset's column contract.
    """
    if not isinstance(sources, Mapping):
        raise InputRejected("sources must be a mapping", reason="invalid_source_config")

    raw_by_source: dict[str, bytes] = {}
    tables: dict[str, RawTable] = {}
    paths: dict[str, Path] = {}
    effective_specs: dict[str, Mapping[str, Any]] = {}

    for key in ("request", "change_log", "evidence"):
        spec = sources.get(key)
        if not isinstance(spec, Mapping):
            raise InputRejected(
                f"Missing required source definition {key!r} in ruleset",
                source=key,
                reason="missing_source_config",
            )
        path = _resolve_source_path(data_dir, key, spec)
        table, raw_bytes, eff_spec = _read_and_normalise_source(
            path, spec, source_key=key, limits=limits
        )
        tables[key] = table
        raw_by_source[key] = raw_bytes
        paths[key] = path
        effective_specs[key] = eff_spec

    evidence = _map_evidence(tables["evidence"], effective_specs["evidence"])
    return Inputs(
        requests=_map_requests(tables["request"], effective_specs["request"]),
        change_events=_map_change_events(tables["change_log"], effective_specs["change_log"]),
        evidence=evidence,
        input_fingerprint=_compute_fingerprint(raw_by_source),
        documents=_document_fingerprints(paths["evidence"], evidence, limits),
    )


def load_evidence_register(directory, spec, *, limits=DEFAULT_LIMITS):
    """Load the server-managed evidence register and fingerprints for batch checks."""
    path = _resolve_source_path(directory, "evidence", spec)
    table, _, effective = _read_and_normalise_source(path, spec, source_key="evidence", limits=limits)
    if "doc_customer_id" in table.headers and "doc_customer_id" not in effective["columns"]:
        effective = {**effective, "columns": {**effective["columns"], "doc_customer_id": "doc_customer_id"}}
    rows = _map_evidence(table, effective)
    return rows, _document_fingerprints(path, rows, limits)


def load_header(
    data_dir: Path | str | Mapping[str, Path | str],
    sources: Mapping[str, Any],
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
) -> list[HeaderRow]:
    """Load ``request_header`` into ``list[HeaderRow]`` (ID columns only).

    Strictly extracts only ``request_id``, ``customer_id``, ``requestor``, and
    ``approver`` for app-layer Separation of Duty checks; descriptive columns
    such as ``requestor_name`` or ``scenario_description`` are ignored.
    """
    if not isinstance(sources, Mapping):
        raise InputRejected("sources must be a mapping", reason="invalid_source_config")

    spec = sources.get("request_header")
    if not isinstance(spec, Mapping):
        raise InputRejected(
            "Missing required source definition 'request_header' in ruleset",
            source="request_header",
            reason="missing_source_config",
        )

    path = _resolve_source_path(data_dir, "request_header", spec)
    table, _ = read_source_table(path, spec, source_key="request_header", limits=limits)

    cols = spec["columns"]
    request_id_col = _col(cols, "request_id")
    customer_id_col = _col(cols, "customer_id")
    requestor_col = _col(cols, "requestor")
    approver_col = _col(cols, "approver")

    headers: list[HeaderRow] = []
    for idx, row in enumerate(table.rows, start=1):
        headers.append(
            HeaderRow(
                request_id=row[request_id_col],  # type: ignore[index]
                customer_id=row[customer_id_col],  # type: ignore[index]
                requestor=row[requestor_col],  # type: ignore[index]
                approver=row[approver_col],  # type: ignore[index]
                source_file=table.source_name,
                source_row=idx,
            )
        )
    return headers
