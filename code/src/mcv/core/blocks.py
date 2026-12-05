"""Building blocks (AGENTS.md 8.2): normalise steps, named format checks and comparisons.

Frozen after phase 1. New behaviour arrives as a new block under a new name, never as a change here.
A step that cannot apply cleanly returns a finding code instead of guessing.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from mcv.core.model import CodeTable, Step
from mcv.core.registry import INVALID_FORMAT, UNKNOWN_VALUE

# Characters `trim` removes at the ends besides ordinary whitespace: zero-width and BOM.
INVISIBLE = "​‌‍⁠﻿᠎"
_ASCII_DIGITS = frozenset("0123456789")
_INVISIBLE_TABLE = dict.fromkeys(map(ord, INVISIBLE))
_NUMBER_SEPARATORS = frozenset(" -.")


def name_key(text: str) -> str:
    """How field names and identifiers compare: invisible characters removed, a non-breaking space
    read as a space, outer spaces stripped. Nothing else is folded (never case, never look-alikes)."""
    return text.translate(_INVISIBLE_TABLE).replace("\xa0", " ").strip()


def normalise(value: str, steps: tuple[Step, ...], tables: Mapping[str, CodeTable]) -> tuple[str | None, str | None]:
    """Run `steps` in order. Returns (normalised, None) or (None, finding code)."""
    current = value
    for step in steps:
        current, code = _apply(current, step, tables)
        if code:
            return None, code
    return current, None


def _apply(value: str, step: Step, tables: Mapping[str, CodeTable]) -> tuple[str, str | None]:
    name = step.name
    if name == "trim":
        return value.strip().strip(INVISIBLE + " \t\r\n ").strip(), None
    if name == "upper":
        return value.upper(), None
    if name == "lower":
        return value.lower(), None
    if name == "digits_only":
        kept = []
        for ch in value:
            if ch in _ASCII_DIGITS:
                kept.append(ch)
            elif ch in _NUMBER_SEPARATORS or (ch.isspace() and not ch.isdigit()):
                continue
            else:
                return value, INVALID_FORMAT        # letters, signs, non-ASCII digits: never dropped
        return "".join(kept), None
    if name == "zero_pad":
        width = int(step.arg)
        if value == "":
            return value, None
        if any(ch not in _ASCII_DIGITS for ch in value):
            return value, INVALID_FORMAT
        if len(value) < width:
            return value.rjust(width, "0"), None
        surplus = len(value) - width
        if value[:surplus].strip("0"):
            return value, INVALID_FORMAT            # a significant digit would have to go
        return value[surplus:], None
    if name == "left_pad":
        return value.rjust(int(step.arg), "0"), None
    if name == "decode":
        table = tables[step.arg]
        codes = dict(table.values)
        if value in codes:
            return codes[value], None
        if value in codes.values():
            return value, None
        return value, UNKNOWN_VALUE
    raise ValueError(f"unknown normalise step {name!r}")


def format_ok(value: str, fmt: Step) -> bool:
    """Named format checks. Patterns live here, never in the ruleset."""
    if fmt.name == "aba_routing":
        if len(value) != 9 or any(ch not in _ASCII_DIGITS for ch in value):
            return False
        d = [int(ch) for ch in value]
        return (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5] + d[8])) % 10 == 0
    if fmt.name == "digits":
        return bool(value) and all(ch in _ASCII_DIGITS for ch in value)
    if fmt.name == "length":
        return len(value) == int(fmt.arg)
    raise ValueError(f"unknown format {fmt.name!r}")


def equal(expected: str, actual: str, compare: Step) -> bool:
    """Compare two normalised values."""
    if compare.name == "exact":
        return expected == actual
    if compare.name == "number_within":
        try:
            a, b, tolerance = Decimal(expected), Decimal(actual), Decimal(compare.arg)
        except InvalidOperation:
            return False
        if not (a.is_finite() and b.is_finite() and tolerance.is_finite()):
            return False
        return abs(a - b) <= tolerance
    raise ValueError(f"unknown compare {compare.name!r}")
