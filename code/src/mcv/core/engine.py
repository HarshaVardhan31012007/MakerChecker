"""The validation pipeline, stages 2 to 8 (AGENTS.md 7). Stage 1 (reading) belongs to the adapters.

    validate(inputs, ruleset) -> list of case results (plain dicts in the case result contract)

Pure and deterministic: the same inputs and ruleset give byte-identical results. When anything is
unclear the answer is an exception, or INCOMPLETE for input that cannot be trusted; never PASS.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import asdict
from typing import Any

from mcv.core import ENGINE_VERSION, blocks
from mcv.core.canonical import canonical as _canon, fingerprint
from mcv.core.explain import CONTRACT_VERSION, field_result, finding, side
from mcv.core.model import ChangeEvent, DocumentFile, EvidenceRow, FieldRule, Inputs, RequestRow, Ruleset
from mcv.core.registry import (
    ACTIONS, EVIDENCE_MISSING, EXCEPTION, INCOMPLETE, INPUT_REJECTED, INVALID_FORMAT, KEY_CONFLICT,
    MULTIPLE_CHANGES, NOT_IMPLEMENTED, OLD_VALUE_MISMATCH, PASS, UNKNOWN_FIELD, UNREQUESTED_CHANGE,
    UNSUPPORTED_ACTION, VALUE_MISMATCH,
)

_TRUE = {"1", "true", "y", "yes"}
_FALSE = {"0", "false", "n", "no", ""}
_SAFE_REF = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,127}(/[A-Za-z0-9_][A-Za-z0-9._-]{0,127}){0,7}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_TRAILING_NUMBER = re.compile(r"([0-9]+)\s*$")


def validate(inputs: Inputs, ruleset: Ruleset) -> list[dict[str, Any]]:
    """Validate every case in `inputs` under `ruleset`. One result per request_id, sorted."""
    if not isinstance(inputs, Inputs) or not isinstance(ruleset, Ruleset):
        raise TypeError("validate needs mcv.core.model.Inputs and a parsed mcv.core.model.Ruleset")
    ctx = _Context(ruleset, inputs)
    requests: dict[str, list[RequestRow]] = {}
    for row in inputs.requests:
        requests.setdefault(_ident(row.request_id), []).append(row)
    events: dict[str, list[ChangeEvent]] = {}
    for event in inputs.change_events:
        events.setdefault(_ident(event.request_id), []).append(event)
    evidence: dict[str, list[EvidenceRow]] = {}
    for item in inputs.evidence:
        evidence.setdefault(_ident(item.request_id), []).append(item)
    ids = sorted(set(requests) | set(events))
    return [_case(rid, requests.get(rid, []), events.get(rid, []), evidence.get(rid, []), ctx) for rid in ids]


class _Context:
    def __init__(self, ruleset: Ruleset, inputs: Inputs) -> None:
        self.ruleset = ruleset
        self.fields = {f.name: f for f in ruleset.fields}
        self.alias = {blocks.name_key(a): f.name for f in ruleset.fields for a in f.aliases}
        self.source_alias = {(source, blocks.name_key(alias)): f.name for f in ruleset.fields
                             for source, aliases in f.source_aliases for alias in aliases}
        self.tables = {t.name: t for t in ruleset.code_tables}
        self.messages = dict(ruleset.messages)
        self.ruleset_hash = fingerprint(ruleset.document)
        columns = lambda source, name, default: (  # noqa: E731
            (ruleset.sources.get(source) or {}).get("columns", {}).get(name, default))
        self.line_col = columns("request", "line_id", "line_id")
        self.event_col = columns("change_log", "event_id", "event_id")
        evidence_source = ruleset.sources.get("evidence") or {}
        self.evidence_columns = evidence_source.get("columns", {})
        self.evidence_hash_keys = set(self.evidence_columns) | {
            "request_id", "line_id", "document_ref", "document_sha256", "source_file", "source_row"
        }
        self.evidence_simulated = evidence_source.get("status") == "simulated"
        self.documents: dict[str, set[str]] | None = None
        if inputs.documents is not None:     # None: not checked; () : checked, none found
            self.documents = {}
            for doc in inputs.documents:
                self.documents.setdefault(doc.document_ref, set()).add(doc.sha256.lower())

    def resolve(self, name: str, source: str) -> str | None:
        key = blocks.name_key(name)
        return self.source_alias.get((source, key), self.alias.get(key))

    def line(self, row: RequestRow) -> str:
        return f"{self.line_col} {row.line_id}"

    def event(self, event: ChangeEvent) -> str:
        return f"{self.event_col} {event.event_id}"


# --- one case -------------------------------------------------------------------------------------

def _case(rid: str, rows: list[RequestRow], events: list[ChangeEvent], evidence: list[EvidenceRow],
          ctx: _Context) -> dict[str, Any]:
    case_findings: list[dict[str, Any]] = []
    labels: list[str] = []
    match_customer = "customer_id" in ctx.ruleset.match_key

    customers = sorted({_ident(r.customer_id) for r in rows})
    if len(customers) > 1:
        case_findings.append(finding(KEY_CONFLICT, "match_key", ctx.messages,
                                     detail="request lines name different customers: " + ", ".join(customers)))
    customer = rows[0].customer_id if rows else events[0].customer_id

    # Stage 2: pair events with the request by key; a customer that differs is never paired.
    paired: list[ChangeEvent] = []
    for event in sorted(events, key=_event_order):
        if rows and match_customer and _ident(event.customer_id) != _ident(customer):
            case_findings.append(finding(KEY_CONFLICT, "match_key", ctx.messages, detail=(
                f"{ctx.event(event)} names customer {event.customer_id!r}, the request names {customer!r}; not paired")))
            continue
        if event.request_ref.strip():
            ref = _TRAILING_NUMBER.search(_ident(event.request_ref))
            key = _TRAILING_NUMBER.search(rid)
            if not ref or not key or int(ref.group(1)) != int(key.group(1)):
                case_findings.append(finding(KEY_CONFLICT, "sources.change_log.request_ref", ctx.messages, detail=(
                    f"{ctx.event(event)}: request reference {event.request_ref!r} does not match {rid!r}")))
        paired.append(event)

    seen_lines: set[str] = set()
    for row in rows:
        if _ident(row.line_id) in seen_lines:
            case_findings.append(finding(INPUT_REJECTED, "sources.request", ctx.messages,
                                         detail=f"{ctx.line(row)} appears twice"))
        seen_lines.add(_ident(row.line_id))
    seen_events: dict[str, ChangeEvent] = {}
    for event in paired:
        prior = seen_events.get(_ident(event.event_id))
        if prior is not None and _event_content(prior) != _event_content(event):
            case_findings.append(finding(INPUT_REJECTED, "sources.change_log", ctx.messages,
                                         detail=f"{ctx.event(event)} is used for two different events"))
        seen_events[_ident(event.event_id)] = event

    # Stage 3: name fields. A request line's code and label must name the same field.
    requested: dict[str, list[RequestRow]] = {}
    unknown_rows: list[RequestRow] = []
    for row in sorted(rows, key=_row_order):
        by_code = ctx.resolve(row.field_code, "request")
        by_label = ctx.resolve(row.field_label, "request")
        if by_code is None and by_label is None:
            unknown_rows.append(row)
        elif by_code != by_label:
            case_findings.append(finding(INPUT_REJECTED, f"sources.request.columns.field", ctx.messages, detail=(
                f"{ctx.line(row)}: {row.field_code!r} and {row.field_label!r} do not name the same field")))
        else:
            requested.setdefault(by_code, []).append(row)
    happened: dict[str, list[ChangeEvent]] = {}
    unknown_events: list[ChangeEvent] = []
    for event in paired:
        name = ctx.resolve(event.field, "change_log")
        if name is None:
            unknown_events.append(event)
        else:
            happened.setdefault(name, []).append(event)

    # Stages 4 to 7, field by field: requested fields in request order, then unrequested ones.
    fields: list[dict[str, Any]] = []
    matched = documents = 0
    for name, field_rows in requested.items():
        result, ok, docs = _requested_field(ctx.fields[name], field_rows, happened.get(name, []), evidence, ctx)
        fields.append(result)
        matched += ok
        documents += docs
    for row in unknown_rows:
        fields.append(field_result(row.field_code, checks_run=["field"], findings=[
            finding(UNKNOWN_FIELD, "fields", ctx.messages, side="expected",
                    detail=f"{ctx.line(row)}: {row.field_code!r} / {row.field_label!r} is not in the ruleset")],
            expected=side(row.new_value, None, ctx.line(row), old_raw=row.old_value), actual=None,
            steps=[], labels=[]))
    unrequested = 0
    for name, field_events in happened.items():
        if name not in requested:
            fields.append(_unrequested_field(ctx.fields[name], field_events, ctx))
            unrequested += 1
    for event in unknown_events:
        fields.append(field_result(event.field, checks_run=["field"], findings=[
            finding(UNKNOWN_FIELD, "fields", ctx.messages, side="actual",
                    detail=f"{ctx.event(event)}: {event.field!r} is not in the ruleset")],
            expected=None, actual=side(event.new_value, None, ctx.event(event), old_raw=event.old_value),
            steps=[], labels=[]))
        unrequested += 1
    if not rows:
        labels.append("UNKNOWN REQUEST: change events with no approved request")

    # Stage 8: verdict. PASS only when no field and no case has a finding.
    if any(f["code"] == INPUT_REJECTED for f in case_findings) or any(
            f["code"] == INPUT_REJECTED for field in fields for f in field["findings"]):
        verdict = INCOMPLETE
    elif case_findings or any(f["findings"] for f in fields):
        verdict = EXCEPTION
    else:
        verdict = PASS
    for f in fields:
        labels.extend(f["labels"])

    case_evidence = [e for e in evidence]
    referenced = {e.document_ref for e in case_evidence}
    return {
        "contract_version": CONTRACT_VERSION,
        "request_id": rid,
        "customer_id": customer,
        "verdict": verdict,
        "required_checkers": _required_checkers(rows, ctx),
        "summary": {"requested": len(rows), "matched": matched,
                    "exceptions": sum(1 for f in fields if f["findings"]),
                    "unrequested": unrequested, "documents": documents},
        "fields": fields,
        "case_findings": case_findings,
        "labels": sorted(set(labels)),
        "engine_version": ENGINE_VERSION,
        "ruleset_version": ctx.ruleset.ruleset_version,
        "ruleset_hash": ctx.ruleset_hash,
        "input_hash": fingerprint({
            # Canonical row order, so the order rows arrive in never changes the fingerprint.
            "requests": sorted((asdict(r) for r in rows), key=lambda r: (_natural(r["line_id"]), _canon(r))),
            "change_events": sorted((asdict(e) for e in events), key=lambda e: (e["at"], _natural(e["event_id"]), _canon(e))),
            "evidence": sorted(({k: v for k, v in asdict(e).items() if k in ctx.evidence_hash_keys}
                                for e in case_evidence), key=_canon),
            "documents": sorted([d.document_ref, sorted(h)] for d, h in _docs(ctx, referenced)),
        }),
    }


# --- fields ---------------------------------------------------------------------------------------

def _requested_field(rule: FieldRule, rows: list[RequestRow], events: list[ChangeEvent],
                     evidence: list[EvidenceRow], ctx: _Context) -> tuple[dict[str, Any], int, int]:
    msgs, name = ctx.messages, rule.name
    row = rows[0]
    labels = _table_labels(rule, ctx)
    steps = [s.label() for s in rule.normalise]
    findings: list[dict[str, Any]] = []
    exp_new, exp_new_code = _norm(row.new_value, rule, ctx)
    exp_old, exp_old_code = _norm(row.old_value, rule, ctx)
    expected = side(row.new_value, exp_new, ctx.line(row), old_raw=row.old_value, old_normalised=exp_old)
    if len(rows) > 1:
        findings.append(finding(MULTIPLE_CHANGES, f"{name}.match", msgs, side="expected",
                                detail="requested in " + ", ".join(ctx.line(r) for r in rows)))

    evidence_asked = rule.evidence_required or any(_flag(r.evidence_required) for r in rows)

    # Stage 5: requested but not made. Evidence is then listed and counted but not reported separately.
    if not events:
        findings.append(finding(NOT_IMPLEMENTED, f"{name}.match", msgs,
                                detail=f"requested in {ctx.line(row)}; no change event for this field"))
        listed = _evidence_for(rows, evidence, ctx, rule, None)[0] if evidence_asked else []
        return (field_result(name, checks_run=["value"], findings=findings, expected=expected, actual=None,
                             steps=steps, labels=labels, evidence=listed), 0,
                sum(1 for d in listed if d["status"] == "valid"))

    event = events[-1]
    if len(events) > 1:
        identical = len({_event_content(e) for e in events}) == 1
        findings.append(finding(MULTIPLE_CHANGES, f"{name}.match", msgs, side="actual", detail=(
            "changed in " + ", ".join(ctx.event(e) for e in events) + ("; the rows are identical" if identical else ""))))
    act_new, act_new_code = _norm(event.new_value, rule, ctx)
    act_old, act_old_code = _norm(event.old_value, rule, ctx)
    actual = side(event.new_value, act_new, ctx.event(event), old_raw=event.old_value, old_normalised=act_old)

    # The action: UPDATE has old and new values, ADD no old value, DELETE no new value.
    action = row.action.strip()
    for who, word in (("expected", action), ("actual", event.action.strip())):
        if word not in ACTIONS:
            findings.append(finding(UNSUPPORTED_ACTION, "sources.change_log.actions" if who == "actual"
                                    else "sources.request.columns.action", msgs, side=who,
                                    detail=f"action {word!r} is not UPDATE, ADD or DELETE"))
    if action in ACTIONS and event.action.strip() in ACTIONS and action != event.action.strip():
        findings.append(finding(UNSUPPORTED_ACTION, f"{name}.match", msgs, side="actual",
                                detail=f"requested {action}, the system did {event.action.strip()}"))
    if action == "ADD" and (row.old_value.strip() or event.old_value.strip()):
        findings.append(finding(UNSUPPORTED_ACTION, f"{name}.match", msgs, detail="ADD with an old value"))
    if action == "DELETE" and (row.new_value.strip() or event.new_value.strip()):
        findings.append(finding(UNSUPPORTED_ACTION, f"{name}.match", msgs, detail="DELETE with a new value"))

    checks = []
    value_ok = False
    # Stage 6: new value against requested.
    if action != "DELETE":
        checks.append("value")
        for who, code in (("expected", exp_new_code), ("actual", act_new_code)):
            if code:
                findings.append(finding(code, f"{name}.normalise", msgs, side=who,
                                        detail=f"{who} value {(row.new_value if who == 'expected' else event.new_value)!r}"))
        if exp_new_code is None and act_new_code is None:
            if blocks.equal(exp_new, act_new, rule.compare):
                value_ok = len(events) == 1 and len(rows) == 1
            else:
                findings.append(finding(VALUE_MISMATCH, f"{name}.compare", msgs, detail=(
                    f"expected {exp_new!r} ({ctx.line(row)}), actual {act_new!r} ({ctx.event(event)})")))
    else:
        value_ok = len(events) == 1 and len(rows) == 1 and not event.new_value.strip()
    # Old value against the request's current value: UPDATE and DELETE both start from one.
    if action in ("UPDATE", "DELETE") and ctx.ruleset.policies.old_value_must_match:
        checks.append("old_value")
        for who, code, raw in (("expected", exp_old_code, row.old_value), ("actual", act_old_code, event.old_value)):
            if code:
                findings.append(finding(code, f"{name}.normalise", msgs, side=f"{who}_old", detail=f"old value {raw!r}"))
        if exp_old_code is None and act_old_code is None and not blocks.equal(exp_old, act_old, rule.compare):
            findings.append(finding(OLD_VALUE_MISMATCH, "policies.old_value_must_match", msgs, detail=(
                f"request current value {exp_old!r}, system old value {act_old!r}")))
    # Format of both new values: a requested value that fails flags the approval itself.
    if rule.format is not None and action != "DELETE":
        checks.append("format")
        for who, value in (("expected", exp_new), ("actual", act_new)):
            if value is not None and not blocks.format_ok(value, rule.format):
                findings.append(finding(INVALID_FORMAT, f"{name}.format", msgs, side=who,
                                        detail=f"{who} value {value!r} fails {rule.format.label()}"))

    # Stage 7: evidence, if the request or the ruleset asks for it (the ruleset can only add).
    documents = 0
    listed: list[dict[str, Any]] = []
    if evidence_asked:
        checks.append("evidence")
        listed, problems, failed_rules = _evidence_for(rows, evidence, ctx, rule, event.at)
        documents = sum(1 for d in listed if d["status"] == "valid")
        if "unsupported_document_format" in failed_rules:
            findings.append(finding(INPUT_REJECTED, "evidence.file_format", msgs, detail="Unsupported evidence file format"))
        elif not documents:
            for failed_rule in sorted(failed_rules):
                code = {"wrong_customer": KEY_CONFLICT, "routing_value_mismatch": VALUE_MISMATCH}.get(failed_rule)
                if code:
                    findings.append(finding(code, f"evidence.{failed_rule}", msgs, detail=failed_rule.replace("_", " ")))
            rule_name = f"{name}.evidence_required" if rule.evidence_required else "request.evidence_required"
            findings.append(finding(EVIDENCE_MISSING, rule_name, msgs,
                                    detail="; ".join(problems) or "no document in the evidence register"))
        if ctx.evidence_simulated:
            labels.append("SIMULATED: evidence register")
        if ctx.documents is None:
            labels.append("UNVERIFIED: document files not checked")

    return field_result(name, checks_run=checks, findings=findings, expected=expected, actual=actual, steps=steps,
                        labels=labels, evidence=listed), int(value_ok), documents


def _unrequested_field(rule: FieldRule, events: list[ChangeEvent], ctx: _Context) -> dict[str, Any]:
    event = events[-1]
    new, _ = _norm(event.new_value, rule, ctx)
    old, _ = _norm(event.old_value, rule, ctx)
    no_effect = (new is not None and new == old) or event.new_value == event.old_value
    detail = "changed in " + ", ".join(ctx.event(e) for e in events) + ", not part of the request"
    if no_effect:
        detail += " (no effect: old and new values are equal)"
    return field_result(rule.name, checks_run=["value"], findings=[
        finding(UNREQUESTED_CHANGE, f"{rule.name}.match", ctx.messages, side="actual", detail=detail)],
        expected=None, actual=side(event.new_value, new, ctx.event(event), old_raw=event.old_value, old_normalised=old),
        steps=[s.label() for s in rule.normalise], labels=_table_labels(rule, ctx))


def _timestamp(value):
    """Compare recorded RFC 3339 instants using only Gregorian calendar arithmetic."""
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(Z|[+-]\d{2}:\d{2})", value, re.ASCII)
    if not match:
        raise ValueError("Expected a timestamp with timezone")
    year, month, day, hour, minute, second = map(int, match.groups()[:6])
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    months = (31, 28 + leap, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if not year or not 1 <= month <= 12 or not 1 <= day <= months[month - 1] or hour > 23 or minute > 59 or second > 59:
        raise ValueError("Invalid calendar date or time")
    previous = year - 1
    days = previous * 365 + previous // 4 - previous // 100 + previous // 400 + sum(months[:month - 1]) + day - 1
    zone = match[8]
    offset = 0
    if zone != "Z":
        hours, minutes = map(int, zone[1:].split(":"))
        if hours > 23 or minutes > 59:
            raise ValueError("Invalid timezone offset")
        offset = (hours * 60 + minutes) * (1 if zone[0] == "+" else -1)
    return (((days * 24 + hour) * 60 + minute - offset) * 60 + second) * 1000000 + int((match[7] or "").ljust(6, "0"))


def _document_problem(item, row, ctx, rule, at):
    columns = ctx.evidence_columns
    routing = rule.name == "settlement_routing"
    if "file_format" in columns:
        if item.file_format not in {"PDF", "CSV", "TSV", "XLSX", "DOCX", "EML", "JSON", "JSONL", "TXT"}:
            return "unsupported_document_format"
        if item.file_format == "EML" and item.document_status != "ACCEPTED_DOMAIN_VERIFIED":
            return "sender_domain_unverified"
    if "extracted_value" in columns and routing:
        value, error = _norm(item.extracted_value, rule, ctx)
        expected, expected_error = _norm(row.new_value, rule, ctx)
        if not item.extracted_value.strip() or error or expected_error or value != expected:
            return "routing_value_mismatch"
    if "doc_customer_id" in columns and (not item.doc_customer_id.strip() or _ident(item.doc_customer_id) != _ident(row.customer_id)):
        return "wrong_customer"
    if "signature_verified" in columns and item.signature_verified != "Y":
        return "signature_unverified"
    if "document_status" in columns and item.document_status not in {"ACCEPTED", "ACCEPTED_DOMAIN_VERIFIED"}:
        return "document_unaccepted"
    if routing and "document_type" in columns and item.document_type != "SETTLEMENT_INSTRUCTION_LETTER" and not (
            "file_format" in columns and item.file_format == "XLSX" and item.document_type == "SETTLEMENT_INSTRUCTION_SHEET"):
        return "wrong_document_type"
    if at is not None:
        try:
            if "expires_at" in columns and _timestamp(item.expires_at) < _timestamp(at):
                return "document_expired"
            if "uploaded_at" in columns and _timestamp(item.uploaded_at) > _timestamp(at):
                return "late_upload"
        except ValueError:
            return "invalid_document_timestamp"
    return ""


def _evidence_for(rows: list[RequestRow], evidence: list[EvidenceRow], ctx: _Context, rule: FieldRule, at: str | None) -> tuple[list[dict], list[str], set[str]]:
    lines = {_ident(r.line_id): r for r in rows}
    listed, problems = [], []
    failed_rules = set()
    for item in evidence:
        if _ident(item.line_id) not in lines:
            continue
        status = "valid"
        ref = item.document_ref.strip()
        sha = item.document_sha256.strip().lower()
        if not _SAFE_REF.fullmatch(ref) or any(part in (".", "..") for part in ref.split("/")):
            status, why = "refused", f"document reference {item.document_ref!r} is not a plain document ID"
        elif not _SHA256.fullmatch(sha):
            status, why = "refused", f"{ref}: register fingerprint is not a SHA-256"
        elif problem := _document_problem(item, lines[_ident(item.line_id)], ctx, rule, at):
            failed_rules.add(problem)
            status, why = "refused", f"{ref}: {problem}"
        elif ctx.documents is not None and sha not in ctx.documents.get(ref, set()):
            status, why = "altered", (f"{ref}: document altered (fingerprint differs from the register)"
                                      if ref in ctx.documents else f"{ref}: document file not found")
        else:
            why = ""
        if why:
            problems.append(why)
        listed.append({"document_ref": item.document_ref, "document_sha256": item.document_sha256,
                       "status": status, "source": f"{item.source_file} row {item.source_row}".strip()})
    return listed, problems, failed_rules


# --- helpers --------------------------------------------------------------------------------------

def _norm(value: str, rule: FieldRule, ctx: _Context) -> tuple[str | None, str | None]:
    return blocks.normalise(value, rule.normalise, ctx.tables)


def _table_labels(rule: FieldRule, ctx: _Context) -> list[str]:
    return [f"INFERRED: {s.arg}" for s in rule.normalise
            if s.name == "decode" and ctx.tables[s.arg].status == "inferred"]


def _required_checkers(rows: list[RequestRow], ctx: _Context) -> int:
    # I5: a request's second-approval flag raises the count; the ruleset can never lower it.
    second = any(_flag(r.second_approval) for r in rows)
    return max(ctx.ruleset.policies.min_checkers, 2 if second else 1)


def _flag(value: str) -> bool:
    """Request flags. Anything not recognisably 'no' counts as 'yes' (stricter when unsure)."""
    text = value.strip().lower()
    return text not in _FALSE or text in _TRUE


def _docs(ctx: _Context, refs: Iterable[str]) -> list[tuple[DocumentFile | Any, set[str]]]:
    if ctx.documents is None:
        return []
    return [(DocumentFile(ref, ""), ctx.documents[ref]) for ref in sorted(set(refs)) if ref in ctx.documents]


def _ident(value: str) -> str:
    return blocks.name_key(value)


def _natural(value: str) -> tuple[int, int, str]:
    text = _ident(value)
    return (0, int(text), "") if text.isascii() and text.isdigit() else (1, 0, text)


def _event_order(event: ChangeEvent) -> tuple[str, tuple[int, int, str]]:
    return event.at.strip(), _natural(event.event_id)


def _row_order(row: RequestRow) -> tuple[tuple[int, int, str], tuple[int, int, str]]:
    return _natural(row.order), _natural(row.line_id)


def _event_content(event: ChangeEvent) -> tuple[str, ...]:
    return (event.event_id, event.request_id, event.request_ref, event.customer_id, event.field, event.action,
            event.old_value, event.new_value, event.at)
