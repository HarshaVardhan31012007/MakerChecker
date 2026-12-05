"""The direction table (AGENTS.md 8.5, fixed in code): is a rule change provably stricter?

    classify(old, new) -> ("STRICTER" | "LOOSER", [{path, from, to, direction}, ...])

Only these changes are STRICTER:
- turn `evidence_required` on for a field;
- raise `policies.min_checkers`;
- turn `policies.old_value_must_match` on;
- add a `format` to a field;
- remove an alias;
- remove a code-table entry.

Relabelling `ruleset_version` is NEUTRAL. Everything else is LOOSER, and a proposal is STRICTER only
when it has at least one STRICTER change and no LOOSER one. Anything not provably stricter is looser.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from mcv.core.model import Ruleset

STRICTER, LOOSER, NEUTRAL = "STRICTER", "LOOSER", "NEUTRAL"
_ABSENT = None


def classify(old: Ruleset | Mapping[str, Any], new: Ruleset | Mapping[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    changes: list[dict[str, Any]] = []
    _diff(_document(old), _document(new), (), changes)
    judged = [c for c in changes if c["direction"] != NEUTRAL]
    if judged and all(c["direction"] == STRICTER for c in judged):
        return STRICTER, changes
    return LOOSER, changes


def _document(ruleset: Ruleset | Mapping[str, Any]) -> Mapping[str, Any]:
    document = ruleset.document if isinstance(ruleset, Ruleset) else ruleset
    if not isinstance(document, Mapping) or not document:
        raise ValueError("classify needs two ruleset documents")
    return document


def _diff(old: Any, new: Any, path: tuple[str, ...], out: list[dict[str, Any]]) -> None:
    if isinstance(old, Mapping) and isinstance(new, Mapping):
        for key in sorted(set(old) | set(new), key=str):
            _diff(old.get(key, _ABSENT), new.get(key, _ABSENT), (*path, str(key)), out)
        return
    if _is_aliases(path) and isinstance(old, list) and isinstance(new, list) and set(old) == set(new):
        return
    if old != new:
        out.append({"path": ".".join(path), "from": old, "to": new, "direction": _judge(path, old, new)})


def _is_aliases(path: tuple[str, ...]) -> bool:
    return len(path) == 3 and path[0] == "fields" and path[2] == "aliases"


def _judge(path: tuple[str, ...], old: Any, new: Any) -> str:
    if path == ("ruleset_version",):
        return NEUTRAL
    if len(path) == 3 and path[0] == "fields":          # a leaf of a field that exists on both sides
        if path[2] == "evidence_required" and new == "true" and old in (_ABSENT, "false"):
            return STRICTER
        if path[2] == "format" and old is _ABSENT and new is not _ABSENT:
            return STRICTER
        if _is_aliases(path) and isinstance(old, list) and isinstance(new, list) and new and set(new) < set(old):
            return STRICTER
    if path == ("policies", "min_checkers") and _whole(new) is not None and _whole(new) > (_whole(old) or 1):
        return STRICTER
    if path == ("policies", "old_value_must_match") and new == "true" and old == "false":
        return STRICTER
    if len(path) == 4 and path[0] == "code_tables" and path[2] == "values" and new is _ABSENT:
        return STRICTER
    return LOOSER


def _whole(value: Any) -> int | None:
    return int(value) if isinstance(value, str) and value.isascii() and value.isdigit() else None
