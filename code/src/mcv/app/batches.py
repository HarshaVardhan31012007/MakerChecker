"""Deterministic reconciliation of a customer-request CSV and a Maker-results CSV."""

import base64
from collections import defaultdict

from mcv.adapters.delimited import parse_delimited
from mcv.adapters.text import decode_strict_bytes
from mcv.core import blocks
from mcv.rules.lifecycle import active_ruleset
from mcv.rules.schema import parse


def read_table(file):
    name = file["name"]
    return parse_delimited(decode_strict_bytes(base64.b64decode(file["content"]), source_name=name), source_name=name)


def preview(table):
    return {"name": table.source_name, "headers": table.headers, "count": len(table.rows),
            "rows": [[row[h] for h in table.headers] for row in table.rows[:20]]}


def _records(table, side, aliases):
    name = table.source_name
    headers = table.headers
    outcome_columns = {"match", "matched", "matches", "is_match", "exception", "exceptions", "is_exception",
                       "verdict", "comparison_result", "comparison_status", "validation_result", "validation_status"}
    for header in headers:
        label = header.strip().lower().replace(" ", "_").replace("-", "_")
        if label in outcome_columns or (label in {"result", "status", "outcome"} and any(
                row[header].strip().lower() in {"match", "matched", "exception", "mismatch", "pass", "fail"} for row in table.rows)):
            raise ValueError(f"{name}: remove the supplied outcome column '{header}' before submitting")
    if "request_id" not in headers:
        raise ValueError(f"{name} needs a request_id column")
    customer = next((k for k in ("customer_id", "company_id", "customer_ref") if k in headers), None)
    keys = {"request_id", customer}
    # Standalone long CSVs and the project's exported request/change-log layouts.
    fields = ("field", "field_code", "field_label") if side == "request" else ("field", "updated column", "field_code", "field_label")
    label = next((k for k in fields if k in headers), None)
    values = ("requested_value", "expected_value", "value") if side == "request" else ("actual_value", "new_value", "value")
    value = next((k for k in values if k in headers), None)
    if label and not value:
        raise ValueError(f"{name} needs a {values[0]} column for its field names")
    columns = [k for k in headers if k not in keys]
    if not columns:
        raise ValueError(f"{name} needs at least one field to compare")
    index = defaultdict(list)
    cells = 0
    for n, row in enumerate(table.rows, start=2):
        rid = blocks.name_key(row["request_id"])
        cust = blocks.name_key(row[customer]) if customer else ""
        if not rid or (customer and not cust):
            raise ValueError(f"{name}, record {n}: an identifier is empty")
        entries = [(row[label], row[value])] if label else [(k, row[k]) for k in columns]
        cells += len(entries)
        if cells > 25000:
            raise ValueError(f"{name} exceeds 25,000 field values; split the batch into smaller files")
        for field, raw in entries:
            field = blocks.name_key(field)
            if not field:
                raise ValueError(f"{name}, record {n}: the field name is empty")
            canonical = aliases.get(field, field)
            index[(rid, cust, canonical)].append({"row": n, "value": raw})
    return index, bool(customer)


def _compare(field, expected, actual, rules, tables):
    if len(expected) > 1 or len(actual) > 1:
        return "Duplicate key"
    if not expected:
        return "Unrequested result"
    if not actual:
        return "Missing result"
    left, right = expected[0]["value"], actual[0]["value"]
    rule = rules.get(field)
    if not rule:
        return "Match" if left == right else "Value differs"
    left, err1 = blocks.normalise(left, rule.normalise, tables)
    right, err2 = blocks.normalise(right, rule.normalise, tables)
    if err1 or err2 or (rule.format and not all(blocks.format_ok(v, rule.format) for v in (left, right))):
        return "Invalid value"
    return "Match" if blocks.equal(left, right, rule.compare) else "Value differs"


def reconcile(files, ruleset):
    rules = {r.name: r for r in ruleset.fields}
    tables = {t.name: t for t in ruleset.code_tables}
    indexes = []
    for file, side in zip(files, ("request", "change_log"), strict=True):
        aliases = {blocks.name_key(a): r.name for r in ruleset.fields for a in r.aliases}
        aliases.update({blocks.name_key(a): r.name for r in ruleset.fields
                        for source, names in r.source_aliases if source == side for a in names})
        indexes.append(_records(read_table(file), side, aliases))
    (expected, has_customer), (actual, actual_customer) = indexes
    if has_customer != actual_customer:
        raise ValueError("Include customer_id in both CSVs when either file identifies customers")
    cases = {}
    for key in sorted(expected.keys() | actual.keys()):
        rid, cust, field = key
        left, right = expected.get(key, []), actual.get(key, [])
        status = _compare(field, left, right, rules, tables)
        case = cases.setdefault((rid, cust), {"request_id": rid, "customer_id": cust, "fields": [], "matches": True})
        case["fields"].append({"field": field, "expected": left, "actual": right, "status": status})
        if status != "Match":
            case["matches"] = False
    return list(cases.values())


def summary(entry, decision):
    body = entry["body"]
    return {"id": entry["record_id"], "at": entry["at"], "maker": entry["actor"],
            "names": [f["name"] for f in body["files"]],
            "status": decision["body"]["status"] if decision else "Awaiting check",
            "note": decision["body"]["note"] if decision else ""}


class BatchReviews:
    def __init__(self, service):
        self.service = service

    @staticmethod
    def _last(ledger, action, key):
        return next((d for d in reversed(ledger.events(action)) if d["body"]["id"] == key), None)

    @staticmethod
    def inspect_files(files):
        tables = [read_table(f) for f in files]
        identities = [_records(table, side, {})[1] for table, side in zip(tables, ("request", "change_log"), strict=True)]
        if identities[0] != identities[1]:
            raise ValueError("Include customer_id in both CSVs when either file identifies customers")
        return [preview(t) for t in tables]

    def submit(self, maker, submission_id, files):
        self.inspect_files(files)
        with self.service.store.transaction(write=True) as ledger:
            for entry in reversed(ledger.events("batch_submitted")):
                if entry["actor"] == maker and entry["body"]["submission_id"] == submission_id:
                    if entry["body"]["files"] != files:
                        raise ValueError("These files differ from the batch already submitted with this identifier")
                    return summary(entry, self._last(ledger, "batch_checked", entry["record_id"]))
            key = ledger.append("batch_submitted", maker, {"submission_id": submission_id, "files": files})
            return summary(ledger.record("batch_submitted", key), None)

    def queue(self, staff, desk):
        with self.service.store.transaction() as ledger:
            decisions = {d["body"]["id"]: d for d in ledger.events("batch_checked")}
            entries = reversed(ledger.events("batch_submitted"))
            if desk == "maker":
                entries = (e for e in entries if e["actor"] == staff)
            elif desk == "checker":
                entries = (e for e in entries if e["actor"] != staff)
            else:
                raise PermissionError("Sign in as a Maker or Checker")
            return [summary(e, decisions.get(e["record_id"])) for e in entries]

    @staticmethod
    def _independent(ledger, staff, key):
        entry = ledger.record("batch_submitted", key)
        if entry["actor"] == staff:
            raise PermissionError("A different person must check this batch")
        return entry

    def review(self, staff, desk, key):
        with self.service.store.transaction() as ledger:
            if desk == "checker":
                entry = self._independent(ledger, staff, key)
            else:
                entry = ledger.record("batch_submitted", key)
                if desk != "maker" or entry["actor"] != staff:
                    raise PermissionError("This batch belongs to another Maker")
            decision = self._last(ledger, "batch_checked", key)
            view = {**summary(entry, decision), "tables": [preview(read_table(f)) for f in entry["body"]["files"]]}
            if desk == "checker":
                checked = self._last(ledger, "batch_compared", key)
                if checked:
                    view["comparison"] = checked["body"]
                    view["compared_by"] = checked["actor"]
                elif decision and "cases" in entry["body"]:
                    # Closed records from the previous workflow keep their original audit history.
                    view["comparison"] = {k: entry["body"][k] for k in ("cases", "exceptions", "requests", "ruleset_hash")}
            return view

    def compare(self, checker, key):
        with self.service.store.transaction(write=True) as ledger:
            entry = self._independent(ledger, checker, key)
            if self._last(ledger, "batch_checked", key):
                raise ValueError("This batch review is already closed")
            checked = self._last(ledger, "batch_compared", key)
            if checked:
                return checked["body"]
            active = active_ruleset(ledger)
            if not active:
                raise ValueError("Publish comparison rules before checking this batch")
            cases = reconcile(entry["body"]["files"], parse(active["raw"]))
            result = {"id": key, "ruleset_hash": active["hash"], "cases": cases,
                      "requests": len(cases), "exceptions": sum(not c["matches"] for c in cases)}
            ledger.append("batch_compared", checker, result)
            return result

    def decide(self, checker, key, status, note):
        note = note.strip()
        if status not in {"Approved", "Needs correction"} or (status == "Needs correction" and not note):
            raise ValueError("Tell the Maker what needs correcting")
        with self.service.store.transaction(write=True) as ledger:
            entry = self._independent(ledger, checker, key)
            body = {"id": key, "status": status, "note": note}
            decision = self._last(ledger, "batch_checked", key)
            if decision is None:
                checked = self._last(ledger, "batch_compared", key)
                if not checked:
                    raise ValueError("Run the Checker comparison before recording a decision")
                if status == "Approved" and checked["body"]["exceptions"]:
                    raise ValueError("Resolve the exceptions and submit a corrected batch before approval")
                decision = ledger.record("batch_checked", ledger.append("batch_checked", checker, body))
            elif decision["body"] != body or decision["actor"] != checker:
                raise ValueError("This batch has already been checked")
            return summary(entry, decision)
