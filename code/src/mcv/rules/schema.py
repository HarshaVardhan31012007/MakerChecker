"""Ruleset schema v1: strict validation, then explicit conversion into `mcv.core.model.Ruleset`.

Input is the dict from `mcv.rules.loader.load_strict` (every scalar is text). Anything unknown, of
the wrong type or outside the fixed vocabulary refuses the whole ruleset with `RulesetRefused`.
There are no formulas, scripts, paths, URLs or regular expressions in a ruleset (AGENTS.md 8.1).

Schema v1 is frozen: later versions may add optional keys only.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from mcv.core.blocks import name_key
from mcv.core.model import CodeTable, FieldRule, Policies, Ruleset, Step
from mcv.core.registry import FINDING_CODES
from mcv.rules.loader import RulesetRefused

SCHEMA_VERSION = 1

TOP_REQUIRED = ("schema_version", "ruleset_version", "sources", "match_key", "fields")
TOP_OPTIONAL = ("code_tables", "policies", "messages")

# Standard names per source (AGENTS.md 8.4): required, then optional (incl. reserved names).
SOURCE_NAMES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "request": (("line_id", "request_id", "customer_id", "field", "action", "old_value", "new_value"),
                ("data_type", "required", "second_approval", "evidence_required", "order", "section")),
    "change_log": (("event_id", "request_id", "customer_id", "field", "action", "old_value", "new_value", "at"),
                   ("request_ref", "executor", "screen")),
    "request_header": (("request_id", "customer_id", "requestor", "approver"), ("executor",)),
    "evidence": (("request_id", "line_id", "document_ref", "document_sha256"), ('file_format', 'extracted_value', 'doc_customer_id', 'expires_at', 'signature_verified', 'document_status', 'document_type', 'uploaded_at')),
}
SOURCE_KEYS_REQUIRED = ("file", "format", "columns")
SOURCE_KEYS_OPTIONAL = ("layout", "ignore", "actions", "encoding", "delimiter", "status")
FORMATS = ("markdown", "csv", "tsv", "json", "jsonl")
ENCODINGS = ("utf-8", "utf-8-sig")
# The header table's answer columns: no standard name may ever point at them (AGENTS.md 0, Never 2).
ANSWER_COLUMNS = frozenset({"request_status", "requestor_name", "scenario_key", "scenario_title",
                            "scenario_description"})
MATCH_KEY_NAMES = frozenset({"request_id", "customer_id"})

FIELD_REQUIRED = ("aliases", "normalise", "compare")
FIELD_OPTIONAL = ("format", "evidence_required", "source_aliases")
FIELD_ALIAS_SOURCES = ("request", "change_log")
PLAIN_STEPS = ("trim", "upper", "lower", "digits_only")
WIDTH_STEPS = ("zero_pad", "left_pad")
COMPARES = ("exact",)
COMPARES_WITH_ARG = ("number_within",)
PLAIN_FORMATS = ("aba_routing", "digits")
FORMATS_WITH_ARG = ("length",)
ACTIONS = ("UPDATE", "ADD", "DELETE")
TABLE_STATUS = ("confirmed", "inferred")
SOURCE_STATUS = ("simulated", "inferred")

_FIELD_NAME = re.compile(r"[a-z][a-z0-9_]{0,63}")
_FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,127}")
_WHOLE = re.compile(r"[0-9]{1,4}")


def parse(raw: Any) -> Ruleset:
    """Validate `raw` and return the typed ruleset. Raises `RulesetRefused` on anything unexpected."""
    if not isinstance(raw, Mapping):
        _refuse("ruleset must be a mapping")
    _keys(raw, TOP_REQUIRED, TOP_OPTIONAL, "ruleset")
    if raw["schema_version"] != str(SCHEMA_VERSION):
        _refuse(f"schema_version must be {SCHEMA_VERSION}")
    version = _text(raw["ruleset_version"], "ruleset_version")

    sources = _sources(raw["sources"])
    tables = _code_tables(raw.get("code_tables", {}))
    fields = _fields(raw["fields"], {t.name for t in tables})
    policies = _policies(raw.get("policies", {}))
    messages = _messages(raw.get("messages", {}))
    match_key = tuple(_text_list(raw["match_key"], "match_key"))
    for name in match_key:
        if name not in MATCH_KEY_NAMES:
            _refuse(f"match_key: unknown standard name {name!r}")
    if "request_id" not in match_key or len(set(match_key)) != len(match_key):
        _refuse("match_key must contain request_id once")

    document = copy.deepcopy(dict(raw))
    return Ruleset(schema_version=SCHEMA_VERSION, ruleset_version=version, sources=copy.deepcopy(sources),
                   match_key=match_key, fields=fields, code_tables=tables, policies=policies,
                   messages=messages, document=document)


# --- sections --------------------------------------------------------------------------------

def _sources(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        _refuse("sources must be a mapping")
    _keys(value, tuple(SOURCE_NAMES), (), "sources")
    for key, spec in value.items():
        where = f"sources.{key}"
        if not isinstance(spec, Mapping):
            _refuse(f"{where} must be a mapping")
        _keys(spec, SOURCE_KEYS_REQUIRED, SOURCE_KEYS_OPTIONAL, where)
        name = _text(spec["file"], f"{where}.file")
        if not _FILE_NAME.fullmatch(name) or ".." in name:
            _refuse(f"{where}.file must be a plain file name, not a path or URL")
        if spec["format"] not in FORMATS:
            _refuse(f"{where}.format must be one of {', '.join(FORMATS)}")
        if spec.get("layout", "long") != "long":
            _refuse(f"{where}.layout must be long")
        if spec.get("encoding", "utf-8") not in ENCODINGS:
            _refuse(f"{where}.encoding must be one of {', '.join(ENCODINGS)}")
        if "delimiter" in spec and (not isinstance(spec["delimiter"], str) or len(spec["delimiter"]) != 1
                                    or spec["delimiter"] in "\"\r\n"):
            _refuse(f"{where}.delimiter must be one character")
        if "status" in spec and spec["status"] not in SOURCE_STATUS:
            _refuse(f"{where}.status must be one of {', '.join(SOURCE_STATUS)}")
        _columns(key, spec["columns"], where)
        ignored = _text_list(spec.get("ignore", []), f"{where}.ignore", allow_empty=True)
        mapped = set(_mapped_columns(spec["columns"]))
        if mapped & set(ignored):
            _refuse(f"{where}: a column cannot be both mapped and ignored")
        if "actions" in spec:
            if key != "change_log":
                _refuse(f"{where}.actions is only for change_log")
            actions = spec["actions"]
            if not isinstance(actions, Mapping) or not actions:
                _refuse(f"{where}.actions must be a non-empty mapping")
            for word, target in actions.items():
                _text(word, f"{where}.actions")
                if target not in ACTIONS:
                    _refuse(f"{where}.actions: {word!r} must map to one of {', '.join(ACTIONS)}")
    return dict(value)


def _columns(source: str, columns: Any, where: str) -> None:
    if not isinstance(columns, Mapping):
        _refuse(f"{where}.columns must be a mapping")
    required, optional = SOURCE_NAMES[source]
    _keys(columns, required, optional, f"{where}.columns")
    for name, column in columns.items():
        if source == "request" and name == "field" and isinstance(column, list):
            if len(column) != 2:
                _refuse(f"{where}.columns.field must be one column or [code column, label column]")
            for item in column:
                _text(item, f"{where}.columns.field")
        else:
            _text(column, f"{where}.columns.{name}")
    if source == "request_header":
        for column in _mapped_columns(columns):
            if column in ANSWER_COLUMNS:
                _refuse(f"{where}: {column!r} is an answer column and can never be mapped")
    seen = _mapped_columns(columns)
    if len(seen) != len(set(seen)):
        _refuse(f"{where}.columns: a column is mapped twice")


def _mapped_columns(columns: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for column in columns.values():
        out.extend(column if isinstance(column, list) else [column])
    return out


def _code_tables(value: Any) -> tuple[CodeTable, ...]:
    if not isinstance(value, Mapping):
        _refuse("code_tables must be a mapping")
    tables = []
    for name, spec in value.items():
        where = f"code_tables.{name}"
        if not _FIELD_NAME.fullmatch(str(name)):
            _refuse(f"{where}: table names are lower-case identifiers")
        if not isinstance(spec, Mapping):
            _refuse(f"{where} must be a mapping")
        _keys(spec, ("values",), ("status",), where)
        status = spec.get("status", "confirmed")
        if status not in TABLE_STATUS:
            _refuse(f"{where}.status must be one of {', '.join(TABLE_STATUS)}")
        values = spec["values"]
        if not isinstance(values, Mapping) or not values:
            _refuse(f"{where}.values must be a non-empty mapping of code to meaning")
        pairs = tuple((_text(code, f"{where}.values"), _text(meaning, f"{where}.values"))
                      for code, meaning in values.items())
        meanings = [m for _, m in pairs]
        if len(set(meanings)) != len(meanings):
            _refuse(f"{where}.values: two codes share a meaning")
        tables.append(CodeTable(str(name), status, pairs))
    return tuple(tables)


def _fields(value: Any, tables: set[str]) -> tuple[FieldRule, ...]:
    if not isinstance(value, Mapping) or not value:
        _refuse("fields must be a non-empty mapping")
    seen_aliases: dict[tuple[str, str], str] = {}

    def register(source, alias, field, where):
        key = (source, name_key(alias))
        if not key[1]:
            _refuse(f"{where}: {alias!r} has no visible characters")
        if key in seen_aliases:
            _refuse(f"{where}: {alias!r} is already an alias of {seen_aliases[key]} in {source}")
        seen_aliases[key] = field

    rules = []
    for name, spec in value.items():
        where = f"fields.{name}"
        if not isinstance(name, str) or not _FIELD_NAME.fullmatch(name):
            _refuse(f"{where}: field names are lower-case identifiers")
        if not isinstance(spec, Mapping):
            _refuse(f"{where} must be a mapping")
        _keys(spec, FIELD_REQUIRED, FIELD_OPTIONAL, where)
        aliases = _text_list(spec["aliases"], f"{where}.aliases")
        for alias in aliases:
            for source in FIELD_ALIAS_SOURCES:
                register(source, alias, name, f"{where}.aliases")
        scoped = spec.get("source_aliases", {})
        if not isinstance(scoped, Mapping):
            _refuse(f"{where}.source_aliases must be a mapping")
        _keys(scoped, (), FIELD_ALIAS_SOURCES, f"{where}.source_aliases")
        scoped_aliases = []
        for source, values in sorted(scoped.items()):
            location = f"{where}.source_aliases.{source}"
            labels = tuple(_text_list(values, location))
            for alias in labels:
                register(source, alias, name, location)
            scoped_aliases.append((source, labels))
        steps = spec["normalise"]
        if not isinstance(steps, list):
            _refuse(f"{where}.normalise must be a list")
        normalise = tuple(_step(s, tables, f"{where}.normalise") for s in steps)
        compare = _choice(spec["compare"], COMPARES, COMPARES_WITH_ARG, f"{where}.compare")
        fmt = _choice(spec["format"], PLAIN_FORMATS, FORMATS_WITH_ARG, f"{where}.format") if "format" in spec else None
        evidence = _bool(spec["evidence_required"], f"{where}.evidence_required") if "evidence_required" in spec else False
        rules.append(FieldRule(name, tuple(aliases), normalise, compare, fmt, evidence, tuple(scoped_aliases)))
    return tuple(rules)


def _step(step: Any, tables: set[str], where: str) -> Step:
    if isinstance(step, str):
        if step not in PLAIN_STEPS:
            _refuse(f"{where}: unknown step {step!r}")
        return Step(step)
    if not isinstance(step, Mapping) or len(step) != 1:
        _refuse(f"{where}: a step is a name or a one-key mapping")
    (name, arg), = step.items()
    if name in WIDTH_STEPS:
        return Step(name, str(_whole(arg, f"{where}.{name}", minimum=1)))
    if name == "decode":
        if arg not in tables:
            _refuse(f"{where}.decode: unknown code table {arg!r}")
        return Step(name, arg)
    _refuse(f"{where}: unknown step {name!r}")
    raise AssertionError  # unreachable


def _choice(value: Any, plain: tuple[str, ...], with_arg: tuple[str, ...], where: str) -> Step:
    if isinstance(value, str):
        if value not in plain:
            _refuse(f"{where}: unknown building block {value!r}")
        return Step(value)
    if isinstance(value, Mapping) and len(value) == 1:
        (name, arg), = value.items()
        if name == "length":
            return Step(name, str(_whole(arg, where, minimum=1)))
        if name == "number_within":
            try:
                tolerance = Decimal(_text(arg, where))
            except InvalidOperation:
                _refuse(f"{where}.number_within must be a decimal number")
            if not tolerance.is_finite() or tolerance < 0:
                _refuse(f"{where}.number_within must be a finite, non-negative number")
            return Step(name, arg)
        if name in with_arg:  # pragma: no cover - every with_arg block is handled above
            raise AssertionError(name)
    _refuse(f"{where}: unknown building block {value!r}")
    raise AssertionError  # unreachable


def _policies(value: Any) -> Policies:
    if not isinstance(value, Mapping):
        _refuse("policies must be a mapping")
    _keys(value, (), ("old_value_must_match", "min_checkers"), "policies")
    return Policies(
        old_value_must_match=_bool(value["old_value_must_match"], "policies.old_value_must_match")
        if "old_value_must_match" in value else True,
        min_checkers=_whole(value["min_checkers"], "policies.min_checkers", minimum=1)
        if "min_checkers" in value else 1,
    )


def _messages(value: Any) -> tuple[tuple[str, str], ...]:
    if not isinstance(value, Mapping):
        _refuse("messages must be a mapping")
    out = []
    for code, text in value.items():
        if code not in FINDING_CODES:
            _refuse(f"messages: {code!r} is not a finding code")
        out.append((code, _text(text, f"messages.{code}")))
    return tuple(sorted(out))


# --- primitives ------------------------------------------------------------------------------

def _keys(mapping: Mapping[str, Any], required: tuple[str, ...], optional: tuple[str, ...], where: str) -> None:
    for key in mapping:
        if key not in required and key not in optional:
            _refuse(f"{where}: unknown key {key!r}")
    for key in required:
        if key not in mapping:
            _refuse(f"{where}: missing key {key!r}")


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _refuse(f"{where} must be non-empty text")
    return value


def _text_list(value: Any, where: str, *, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list) or (not value and not allow_empty):
        _refuse(f"{where} must be a non-empty list" if not allow_empty else f"{where} must be a list")
    items = [_text(v, where) for v in value]
    if len(set(items)) != len(items):
        _refuse(f"{where} has a duplicate entry")
    return items


def _bool(value: Any, where: str) -> bool:
    if value == "true":
        return True
    if value == "false":
        return False
    _refuse(f"{where} must be true or false")
    raise AssertionError  # unreachable


def _whole(value: Any, where: str, *, minimum: int) -> int:
    if not isinstance(value, str) or not _WHOLE.fullmatch(value) or int(value) < minimum:
        _refuse(f"{where} must be a whole number of at least {minimum}")
    return int(value)


def _refuse(message: str) -> None:
    raise RulesetRefused(f"Ruleset refused: {message}", reason="schema")
