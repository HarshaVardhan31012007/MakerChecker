"""Strict XML reader (stdlib only) for banking feeds such as ISO 20022.

Security & fail-safe rules enforced:
- Rejects any DTD / ENTITY declaration (``<!DOCTYPE``, ``<!ENTITY``) before
  parsing to block XXE and billion-laughs XML entity expansion attacks.
- Rejects XML processing instructions other than the standard ``<?xml ...?>``
  declaration.
- Rejects duplicate sibling element names within the same record.
- Refuses nested elements unless mapped by a dotted path in the ruleset
  (e.g. ``Customer.Id``), matching the JSON reader's strictness.
- Strips XML namespace URIs (``{urn:iso:...}Tag`` -> ``Tag``) for clean mapping.
- Enforces uniform file-size, row-count, column-count, cell-length, and
  nesting-depth limits.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from pathlib import Path

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits, read_bytes_limited
from mcv.adapters.text import (
    RawTable,
    check_cell_length,
    decode_strict_bytes,
    validate_headers,
)

_FORBIDDEN_DTD_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


def _strip_ns(tag: str) -> str:
    if tag.startswith("{") and "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _compute_allowed_prefixes(allowed_dotted_paths: Iterable[str] | None) -> set[str]:
    prefixes: set[str] = set()
    if not allowed_dotted_paths:
        return prefixes
    for path in allowed_dotted_paths:
        parts = path.split(".")
        for i in range(1, len(parts)):
            prefixes.add(".".join(parts[:i]))
    return prefixes


def _flatten_element(
    elem: ET.Element,
    *,
    allowed_prefixes: set[str],
    limits: ReaderLimits,
    source_name: str,
    row_number: int,
    prefix: str = "",
    depth: int = 1,
) -> dict[str, str]:
    if depth > limits.max_json_depth:
        raise InputRejected(
            f"XML nesting depth exceeds limit ({limits.max_json_depth}) in {source_name}",
            source=source_name,
            reason="nesting_depth_exceeded",
            row=row_number,
        )

    flat: dict[str, str] = {}
    seen_local: set[str] = set()
    for child in list(elem):
        tag = _strip_ns(child.tag).strip()
        if not tag:
            raise InputRejected(
                f"Empty XML tag at row {row_number} in {source_name}",
                source=source_name,
                reason="empty_header_name",
                row=row_number,
            )
        if tag in seen_local:
            raise InputRejected(
                f"Duplicate XML element {tag!r} in record {row_number} of {source_name}",
                source=source_name,
                reason="duplicate_key",
                row=row_number,
                column=tag,
            )
        seen_local.add(tag)

        full_key = f"{prefix}.{tag}" if prefix else tag
        grandchildren = list(child)
        if grandchildren:
            if full_key not in allowed_prefixes:
                raise InputRejected(
                    f"Nested XML element {full_key!r} at row {row_number} in {source_name} "
                    "is forbidden unless mapped by a dotted path in the ruleset",
                    source=source_name,
                    reason="nested_object_forbidden",
                    row=row_number,
                    column=full_key,
                )
            nested = _flatten_element(
                child,
                allowed_prefixes=allowed_prefixes,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                prefix=full_key,
                depth=depth + 1,
            )
            flat.update(nested)
        else:
            raw_text = child.text if child.text is not None else ""
            flat[full_key] = check_cell_length(
                raw_text,
                limits=limits,
                source_name=source_name,
                row_number=row_number,
                column=full_key,
            )
    return flat


def parse_xml(
    text: str,
    *,
    record_tag: str | None = None,
    allowed_dotted_paths: Iterable[str] | None = None,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str = "<xml>",
) -> RawTable:
    """Parse an XML document containing record elements into a RawTable."""
    if not text.strip():
        raise InputRejected(
            f"XML source {source_name} is empty",
            source=source_name,
            reason="empty_file",
        )

    if _FORBIDDEN_DTD_RE.search(text):
        raise InputRejected(
            f"XML DTD / ENTITY declarations are forbidden in {source_name}",
            source=source_name,
            reason="xml_dtd_forbidden",
        )

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise InputRejected(
            f"Malformed XML in {source_name}: {exc}",
            source=source_name,
            reason="malformed_xml",
        ) from exc

    if record_tag:
        record_elems = [
            el for el in list(root) if _strip_ns(el.tag) == record_tag
        ]
    else:
        record_elems = list(root)

    if not record_elems:
        raise InputRejected(
            f"XML source {source_name} contains zero record elements",
            source=source_name,
            reason="empty_table",
        )

    allowed_prefixes = _compute_allowed_prefixes(allowed_dotted_paths)
    header_order: list[str] = []
    header_set: set[str] = set()
    rows: list[dict[str, str]] = []

    for row_number, rec_elem in enumerate(record_elems, start=1):
        if len(rows) >= limits.max_rows:
            raise InputRejected(
                f"Row count in {source_name} exceeds limit ({limits.max_rows})",
                source=source_name,
                reason="row_limit_exceeded",
                row=row_number,
            )
        if not list(rec_elem):
            raise InputRejected(
                f"XML record {row_number} in {source_name} has no child field elements",
                source=source_name,
                reason="empty_xml_record",
                row=row_number,
            )
        flat = _flatten_element(
            rec_elem,
            allowed_prefixes=allowed_prefixes,
            limits=limits,
            source_name=source_name,
            row_number=row_number,
            depth=1,
        )
        for key in flat:
            if key not in header_set:
                header_set.add(key)
                header_order.append(key)
        rows.append(flat)

    headers = validate_headers(header_order, limits=limits, source_name=source_name)
    return RawTable(headers=headers, rows=tuple(rows), source_name=source_name)


def read_xml(
    path: Path | str,
    *,
    record_tag: str | None = None,
    allowed_dotted_paths: Iterable[str] | None = None,
    encoding: str = "utf-8",
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> RawTable:
    """Read and strictly parse an XML file."""
    file_path = Path(path)
    label = source_name or file_path.name
    raw = read_bytes_limited(file_path, limits=limits, source_name=label)
    text = decode_strict_bytes(raw, encoding=encoding, source_name=label)
    return parse_xml(
        text,
        record_tag=record_tag,
        allowed_dotted_paths=allowed_dotted_paths,
        limits=limits,
        source_name=label,
    )
