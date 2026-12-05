"""Strict ruleset loader using PyYAML BaseLoader and strict JSON parsing.

Hand-off to Core:
    load_strict(text: str, kind: str = "yaml") -> dict[str, Any]
    raising RulesetRefused on any forbidden construct or malformed input.

Guarantees:
- YAML is parsed with yaml.BaseLoader so values like "01", "011000015",
  "true", and "NO" remain strings until an explicit schema converts them.
- Duplicate keys are rejected at every nesting level (both YAML and JSON).
- YAML anchors (&) and aliases (*) are rejected before expansion.
- Explicit YAML type tags (!!int, !!python/object:..., !custom) are rejected.
- Multi-document YAML streams, non-mapping roots, invalid UTF-8, and
  oversized or excessively nested inputs are rejected.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

MAX_RULESET_BYTES: int = 1 * 1024 * 1024  # 1 MiB
MAX_RULESET_DEPTH: int = 16


class RulesetRefused(ValueError):
    """Raised when a ruleset document violates strict loading rules."""

    code: str = "RULESET_REFUSED"

    def __init__(self, message: str, *, reason: str | None = None) -> None:
        super().__init__(message)
        self.reason = reason or message


class _StrictBaseLoader(yaml.BaseLoader):
    """PyYAML BaseLoader that refuses duplicate keys and unhashable keys."""


def _construct_strict_mapping(
    loader: _StrictBaseLoader,
    node: yaml.MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        if not isinstance(key_node, yaml.ScalarNode):
            raise RulesetRefused(
                f"Non-scalar mapping key is forbidden at line {key_node.start_mark.line + 1}",
                reason="non_scalar_key",
            )
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise RulesetRefused(
                f"Duplicate key {key!r} at line {key_node.start_mark.line + 1}",
                reason="duplicate_key",
            )
        value = loader.construct_object(value_node, deep=deep)
        mapping[key] = value
    return mapping


_StrictBaseLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_strict_mapping,
)


def _scan_yaml_events(text: str, *, max_depth: int) -> None:
    """Reject anchors, aliases, explicit tags, multi-doc streams, and deep nesting."""
    doc_count = 0
    depth = 0
    try:
        for event in yaml.parse(text, Loader=_StrictBaseLoader):
            if isinstance(event, yaml.DocumentStartEvent):
                doc_count += 1
                if doc_count > 1:
                    raise RulesetRefused(
                        "Multiple YAML documents in a single ruleset are forbidden",
                        reason="multiple_documents",
                    )
            elif isinstance(event, yaml.AliasEvent):
                raise RulesetRefused(
                    f"YAML alias '*{event.anchor}' is forbidden at line {event.start_mark.line + 1}",
                    reason="anchor_or_alias",
                )
            elif isinstance(
                event,
                (yaml.ScalarEvent, yaml.SequenceStartEvent, yaml.MappingStartEvent),
            ):
                if getattr(event, "anchor", None):
                    raise RulesetRefused(
                        f"YAML anchor '&{event.anchor}' is forbidden at line {event.start_mark.line + 1}",
                        reason="anchor_or_alias",
                    )
                if getattr(event, "tag", None):
                    raise RulesetRefused(
                        f"Explicit YAML type tag '{event.tag}' is forbidden at line {event.start_mark.line + 1}",
                        reason="explicit_type_tag",
                    )
                if isinstance(event, (yaml.SequenceStartEvent, yaml.MappingStartEvent)):
                    depth += 1
                    if depth > max_depth:
                        raise RulesetRefused(
                            f"YAML nesting depth exceeds limit ({max_depth})",
                            reason="depth_limit_exceeded",
                        )
            elif isinstance(event, (yaml.SequenceEndEvent, yaml.MappingEndEvent)):
                depth = max(0, depth - 1)
    except RulesetRefused:
        raise
    except yaml.YAMLError as exc:
        raise RulesetRefused(f"Malformed YAML: {exc}", reason="malformed_yaml") from exc


def _load_yaml_strict(text: str, *, max_depth: int) -> dict[str, Any]:
    _scan_yaml_events(text, max_depth=max_depth)
    try:
        data = yaml.load(text, Loader=_StrictBaseLoader)
    except RulesetRefused:
        raise
    except yaml.YAMLError as exc:
        raise RulesetRefused(f"Malformed YAML: {exc}", reason="malformed_yaml") from exc

    if not isinstance(data, dict) or not data:
        raise RulesetRefused(
            "Ruleset root must be a non-empty mapping",
            reason="invalid_root",
        )
    return data


def _json_no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RulesetRefused(
                f"Duplicate key {key!r} in JSON ruleset",
                reason="duplicate_key",
            )
        result[key] = value
    return result


def _json_reject_constant(token: str) -> Any:
    raise RulesetRefused(
        f"Non-standard JSON constant {token!r} is forbidden",
        reason="invalid_json_constant",
    )


def _check_depth(obj: Any, *, max_depth: int, _depth: int = 0) -> None:
    if isinstance(obj, (dict, list)):
        next_depth = _depth + 1
        if next_depth > max_depth:
            raise RulesetRefused(
                f"Ruleset nesting depth exceeds limit ({max_depth})",
                reason="depth_limit_exceeded",
            )
        if isinstance(obj, dict):
            for value in obj.values():
                _check_depth(value, max_depth=max_depth, _depth=next_depth)
        else:
            for item in obj:
                _check_depth(item, max_depth=max_depth, _depth=next_depth)


def _load_json_strict(text: str, *, max_depth: int) -> dict[str, Any]:
    try:
        data = json.loads(
            text,
            object_pairs_hook=_json_no_duplicate_keys,
            parse_constant=_json_reject_constant,
        )
    except RulesetRefused:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        raise RulesetRefused(f"Malformed JSON: {exc}", reason="malformed_json") from exc

    if not isinstance(data, dict) or not data:
        raise RulesetRefused(
            "Ruleset root must be a non-empty JSON object",
            reason="invalid_root",
        )
    _check_depth(data, max_depth=max_depth)
    return data


def load_strict(
    text: str,
    kind: str = "yaml",
    *,
    max_bytes: int = MAX_RULESET_BYTES,
    max_depth: int = MAX_RULESET_DEPTH,
) -> dict[str, Any]:
    """Parse a ruleset string strictly into a Python dict.

    Args:
        text: Raw YAML or JSON text.
        kind: Format identifier ("yaml", "yml", or "json").
        max_bytes: Maximum UTF-8 byte length permitted.
        max_depth: Maximum container nesting depth permitted.

    Returns:
        Parsed top-level mapping as a dict. For YAML, all scalar values are
        preserved as strings via PyYAML's BaseLoader.

    Raises:
        RulesetRefused: On duplicate keys, anchors/aliases, explicit type tags,
            unsupported kind, size/depth limit violations, or syntax errors.
    """
    if not isinstance(text, str):
        raise RulesetRefused("Ruleset input must be a string", reason="invalid_type")

    if text.startswith("\ufeff"):
        text = text[1:]

    encoded_len = len(text.encode("utf-8"))
    if encoded_len == 0:
        raise RulesetRefused("Ruleset input is empty", reason="empty_input")
    if encoded_len > max_bytes:
        raise RulesetRefused(
            f"Ruleset size ({encoded_len} bytes) exceeds limit ({max_bytes} bytes)",
            reason="size_limit_exceeded",
        )

    normalised_kind = kind.strip().lower() if isinstance(kind, str) else ""
    if normalised_kind in {"yaml", "yml"}:
        return _load_yaml_strict(text, max_depth=max_depth)
    if normalised_kind == "json":
        return _load_json_strict(text, max_depth=max_depth)

    raise RulesetRefused(
        f"Unsupported ruleset format: {kind!r} (expected 'yaml' or 'json')",
        reason="unsupported_kind",
    )


def load_strict_file(
    path: Path | str,
    kind: str | None = None,
    *,
    max_bytes: int = MAX_RULESET_BYTES,
    max_depth: int = MAX_RULESET_DEPTH,
) -> dict[str, Any]:
    """Read a ruleset file as strict UTF-8 and parse it with load_strict."""
    file_path = Path(path)
    try:
        raw = file_path.read_bytes()
    except OSError as exc:
        raise RulesetRefused(
            f"Cannot read ruleset file {file_path}: {exc}",
            reason="unreadable_file",
        ) from exc

    if len(raw) > max_bytes:
        raise RulesetRefused(
            f"Ruleset file {file_path.name} ({len(raw)} bytes) exceeds limit ({max_bytes} bytes)",
            reason="size_limit_exceeded",
        )

    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise RulesetRefused(
            f"Invalid UTF-8 in ruleset file {file_path.name}: {exc}",
            reason="invalid_utf8",
        ) from exc

    resolved_kind = kind
    if resolved_kind is None:
        suffix = file_path.suffix.lower().lstrip(".")
        resolved_kind = suffix if suffix in {"yaml", "yml", "json"} else "yaml"

    return load_strict(text, kind=resolved_kind, max_bytes=max_bytes, max_depth=max_depth)
