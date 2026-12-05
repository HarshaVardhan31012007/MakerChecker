"""Deterministic reconciliation of a customer-request CSV and a Maker-results CSV."""

import base64
import logging
from collections import Counter, defaultdict

from mcv.adapters.delimited import parse_delimited
from mcv.adapters.text import decode_strict_bytes
from mcv.core import blocks
from mcv.core.engine import _flag
from mcv.core.model import FieldRule, RequestRow, Step
from mcv.app.batch_evidence import BatchEvidence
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


def _checked_value(value, rule, tables, side):
    for step in rule.normalise:
        value, error = blocks.normalise(value, (step,), tables)
        if error:
            if step.name == "decode":
                reason = f"The {side} value is not a recognised code or label in {step.arg}."
            elif step.name == "zero_pad":
                reason = f"The {side} value cannot be represented as {step.arg} digits using leading zeros."
            else:
                reason = f"The {side} value fails the {step.name.replace('_', ' ')} check."
            return None, (step.label(), reason)
    if rule.format and not blocks.format_ok(value, rule.format):
        fmt = rule.format
        requirement = {"aba_routing": "nine digits with a valid ABA checksum", "digits": "digits only",
                       "length": f"exactly {fmt.arg} characters"}[fmt.name]
        return None, (fmt.label(), f"The {side} value must contain {requirement}.")
    return value, None


def _compare(field, expected, actual, rules, tables):
    findings = []
    rule = rules.get(field)
    values = {}
    for side, rows in (("expected", expected), ("actual", actual)):
        if len(rows) > 1:
            label = "request" if side == "expected" else "result"
            findings.append({"reason": "Duplicate key", "rule": "One row per request, customer and field in each CSV",
                             "side": side, "detail": f"Found {len(rows)} {label} row(s) for this field. A unique pair is required."})
    if not expected:
        findings.append({"reason": "Unrequested result", "rule": "Every result must have a request",
                         "detail": "Only the results CSV contains this field for this request."})
    if not actual:
        findings.append({"reason": "Missing result", "rule": "Every request must have a result",
                         "detail": "Only the request CSV contains this field for this request."})
    for side, rows in (("expected", expected), ("actual", actual)):
        for row in rows:
            value, error = _checked_value(row["value"], rule, tables, side) if rule else (row["value"], None)
            if error:
                step, message = error
                findings.append({"reason": "Invalid value", "rule": f"{field} · {step}", "detail": message,
                                 "side": side, "row": row["row"]})
            elif len(rows) == 1:
                values[side] = value
    if findings:
        return (findings[0]["reason"], ", ".join(dict.fromkeys(f["rule"] for f in findings)),
                " ".join(f["detail"] for f in findings), findings)
    left, right = values["expected"], values["actual"]
    if rule:
        steps = list(rule.normalise)
        if rule.format:
            steps.append(rule.format)
        steps.append(rule.compare)
        applied = f"{field} · " + " → ".join(step.label() for step in steps)
        matches = blocks.equal(left, right, rule.compare)
    else:
        applied = "Exact text comparison"
        matches = left == right
    if matches:
        return "Match", applied, "The values satisfy the comparison rule." if rule else "Both CSVs contain the same text.", []
    if not rule:
        reason = "The original text differs. Spaces, case and leading zeros count."
    elif rule.compare.name == "number_within":
        reason = f"The compared values {left!r} and {right!r} must be finite numbers within {rule.compare.arg} of each other."
    else:
        reason = f"The compared values differ: expected {left!r}, actual {right!r}."
    return "Value differs", applied, reason, [{"reason": "Value differs", "rule": applied, "detail": reason}]


def reconcile(files, ruleset, evidence_dir=None):
    rules = {r.name: r for r in ruleset.fields}
    tables = {t.name: t for t in ruleset.code_tables}
    indexes = []
    source, results = [read_table(file) for file in files]
    for table, side in ((source, "request"), (results, "change_log")):
        aliases = {blocks.name_key(a): r.name for r in ruleset.fields for a in r.aliases}
        aliases.update({blocks.name_key(a): r.name for r in ruleset.fields
                        for source, names in r.source_aliases if source == side for a in names})
        indexes.append(_records(table, side, aliases))
    (expected, has_customer), (actual, actual_customer) = indexes
    if has_customer != actual_customer:
        raise ValueError("Include customer_id in both CSVs when either file identifies customers")
    cases = {}
    register = None
    request_cols = ruleset.sources["request"]["columns"]
    line_col = request_cols.get("line_id", "request_change_id")
    required_col = request_cols.get("evidence_required", "supporting_document_required")
    at_col = ruleset.sources["change_log"]["columns"].get("at", "event_timestamp")
    line_counts = Counter((rid, blocks.name_key(source.rows[v["row"]-2].get(line_col, "")))
                          for (rid, _, _), values in expected.items() for v in values)
    for key in sorted(expected.keys() | actual.keys()):
        rid, cust, field = key
        left, right = expected.get(key, []), actual.get(key, [])
        status, applied, reason, findings = _compare(field, left, right, rules, tables)
        case = cases.setdefault((rid, cust), {"request_id": rid, "customer_id": cust, "fields": [], "matches": True})
        detail = {"field": field, "expected": left, "actual": right, "status": status,
                  "rule_applied": applied, "reason": reason, "findings": findings}
        case["fields"].append(detail)
        rule = rules.get(field)
        for value in left:
            row = source.rows[value["row"] - 2]
            if not ((rule and rule.evidence_required) or _flag(row.get(required_col, ""))):
                continue
            if register is None:
                register = BatchEvidence(ruleset, evidence_dir)
            line = blocks.name_key(row.get(line_col, ""))
            request = RequestRow(line, rid, cust, field, field, "", "", value["value"])
            event_time = results.rows[right[0]["row"] - 2].get(at_col, "") if len(right) == 1 else None
            listed, problems = register.check(request, rule or FieldRule(field, (), (), Step("exact")),
                                             event_time, line_counts[rid, line] == 1)
            evidence = {"source": register.source, "line": line, "documents": listed,
                        "rule": f"{field}.evidence_required" if rule and rule.evidence_required else "request.evidence_required",
                        "verdict": "EXCEPTION" if problems else "PASS",
                        "reason": "; ".join(problems) or "The registered document passed the evidence checks."}
            detail.setdefault("evidence", []).append(evidence)
            findings.extend({"reason": "Evidence check failed", "rule": evidence["rule"], "detail": problem,
                             "side": "expected", "row": value["row"]} for problem in problems)
        detail["verdict"] = "EXCEPTION" if findings else "PASS"
        if detail["verdict"] == "EXCEPTION":
            case["matches"] = False
        case["verdict"] = "PASS" if case["matches"] else "EXCEPTION"
    return list(cases.values())


CHECKER_SERVICE = "checker-service"


def field_findings(field):
    """Use recorded findings, including the evidence entries in older saved comparisons."""
    if "findings" in field:
        return field["findings"]
    findings = []
    status = field["status"]
    if status != "Match":
        detail = field.get("reason", status)
        rule = field.get("rule_applied", "")
        if status == "Invalid value" and detail.startswith("The expected value") and " The actual value" in detail:
            expected, actual = detail.split(" The actual value", 1)
            findings.extend([{"reason": status, "rule": rule, "side": "expected", "detail": expected},
                             {"reason": status, "rule": rule, "side": "actual", "detail": "The actual value" + actual}])
        else:
            findings.append({"reason": status, "rule": rule, "detail": detail})
    for entry in field.get("evidence", []):
        if entry["verdict"] == "EXCEPTION":
            findings.append({"reason": "Evidence check failed", "rule": entry.get("rule", ""),
                             "detail": entry.get("reason", "Required evidence failed verification.")})
    return findings


def _explain_saved(ledger, comparison):
    """Read older verdicts using their recorded ruleset without changing the audit record."""
    fields = [f for case in comparison["cases"] for f in case["fields"]]
    if all("rule_applied" in f and "findings" in f for f in fields):
        return comparison
    publication = None
    if any("rule_applied" not in f for f in fields):
        publication = next((e["body"] for e in reversed(ledger.events("ruleset_published"))
                            if e["body"]["hash"] == comparison.get("ruleset_hash")), None)
    ruleset = parse(publication["raw"]) if publication else None
    rules = {r.name: r for r in ruleset.fields} if ruleset else {}
    tables = {t.name: t for t in ruleset.code_tables} if ruleset else {}

    def explain(f):
        if "rule_applied" in f:
            return {**f, "findings": field_findings(f)}
        if ruleset or f["status"] in {"Duplicate key", "Missing result", "Unrequested result"}:
            status, applied, reason, _ = _compare(f["field"], f["expected"], f["actual"], rules, tables)
            if status == f["status"]:
                return {**f, "rule_applied": applied, "reason": reason, "findings": field_findings(f)}
        return {**f, "rule_applied": "Original rule unavailable",
                "reason": f"The saved comparison recorded “{f['status']}” without further detail.", "findings": field_findings(f)}

    return {**comparison, "cases": [{**case, "fields": [explain(f) for f in case["fields"]]}
                                    for case in comparison["cases"]]}


def summary(entry, decision, *, compared):
    body = entry["body"]
    status = "Waiting for review" if compared else "Awaiting comparison"
    return {"id": entry["record_id"], "at": entry["at"], "maker": entry["actor"],
            "names": [f["name"] for f in body["files"]],
            "status": decision["body"]["status"] if decision else status,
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
        with self.service.store.transaction(write=True) as ledger:
            for entry in reversed(ledger.events("batch_submitted")):
                if entry["actor"] == maker and entry["body"]["submission_id"] == submission_id:
                    if entry["body"]["files"] != files:
                        raise ValueError("These files differ from the batch already submitted with this identifier")
                    break
            else:
                key = ledger.append("batch_submitted", maker, {"submission_id": submission_id, "files": files})
                entry = ledger.record("batch_submitted", key)
            decision = self._last(ledger, "batch_checked", entry["record_id"])
            if not decision:
                _, decision = self._prepare(ledger, entry)
            return summary(entry, decision, compared=True)

    def compare_outstanding(self):
        """Bring open batches forward, keeping each previously recorded human decision."""
        with self.service.store.transaction() as ledger:
            done = {e["body"]["id"] for e in ledger.events("batch_checked")}
            pending = [e["record_id"] for e in ledger.events("batch_submitted") if e["record_id"] not in done]
        complete = True
        for key in pending:
            try:
                with self.service.store.transaction(write=True) as ledger:
                    if not self._last(ledger, "batch_checked", key):
                        self._prepare(ledger, ledger.record("batch_submitted", key))
            except ValueError:
                logging.getLogger(__name__).exception("Could not compare pending batch %s", key)
                complete = False
        return complete

    def queue(self, staff, desk):
        with self.service.store.transaction() as ledger:
            decisions = {d["body"]["id"]: d for d in ledger.events("batch_checked")}
            compared = {c["body"]["id"] for c in ledger.events("batch_compared") if c["body"].get("case_review_version") == 2}
            entries = reversed(ledger.events("batch_submitted"))
            if desk == "maker":
                entries = (e for e in entries if e["actor"] == staff)
            elif desk == "checker":
                entries = (e for e in entries if e["actor"] != staff)
            else:
                raise PermissionError("Sign in as a Maker or Checker")
            return [summary(e, decisions.get(e["record_id"]), compared=e["record_id"] in compared) for e in entries]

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
            checked = self._last(ledger, "batch_compared", key)
            ready = checked and checked["body"].get("case_review_version") == 2
            view = {**summary(entry, decision, compared=ready), "tables": [preview(read_table(f)) for f in entry["body"]["files"]]}
            view["case_decisions"] = [{**{k: e["body"][k] for k in ("request_id", "customer_id", "choice", "note")},
                                       "checker": e["actor"], "at": e["at"]}
                                      for e in ledger.events("batch_case_decided") if e["body"]["id"] == key]
            if desk == "checker":
                if checked:
                    view["comparison"] = _explain_saved(ledger, checked["body"])
                    view["compared_by"] = checked["actor"]
                    view["comparison_id"] = checked["record_id"]
                elif decision and "cases" in entry["body"]:
                    # Closed records from the previous workflow keep their original audit history.
                    saved = {k: entry["body"][k] for k in ("cases", "exceptions", "requests", "ruleset_hash")}
                    view["comparison"] = _explain_saved(ledger, saved)
            return view

    def compare(self, checker, key):
        with self.service.store.transaction(write=True) as ledger:
            entry = self._independent(ledger, checker, key)
            if self._last(ledger, "batch_checked", key):
                raise ValueError("This batch review is already closed")
            checked, _ = self._prepare(ledger, entry)
            return _explain_saved(ledger, checked["body"])

    def _prepare(self, ledger, entry):
        key = entry["record_id"]
        checked = self._last(ledger, "batch_compared", key)
        if not checked or checked["body"].get("case_review_version") != 2:
            checked = self._record_comparison(ledger, entry, checked)
        cases = checked["body"]["cases"]
        choices = {(d["body"]["request_id"], d["body"]["customer_id"]): d["body"]["choice"]
                   for d in ledger.events("batch_case_decided") if d["body"]["id"] == key}
        for case in cases:
            identity = (case["request_id"], case["customer_id"])
            if case["verdict"] == "PASS" and identity not in choices:
                ledger.append("batch_case_decided", CHECKER_SERVICE, {
                    "id": key, "request_id": case["request_id"], "customer_id": case["customer_id"],
                    "comparison_id": checked["record_id"], "verdict": "PASS", "choice": "Approve",
                    "note": "Automatically approved because all required checks passed."})
                choices[identity] = "Approve"
        closed = self._finish_if_complete(ledger, key, len(cases), choices.values(), CHECKER_SERVICE)
        return checked, closed

    @staticmethod
    def _finish_if_complete(ledger, key, total, choices, actor):
        if len(choices) != total:
            return None
        rollup = {"id": key, "status": "Investigate" if "Investigate" in choices else "Approved",
                  "note": "See individual case decisions."}
        return ledger.record("batch_checked", ledger.append("batch_checked", actor, rollup))

    def _record_comparison(self, ledger, entry, previous=None):
        active = active_ruleset(ledger) if not previous else next(
            (e["body"] for e in reversed(ledger.events("ruleset_published"))
             if e["body"]["hash"] == previous["body"]["ruleset_hash"]), None)
        if not active:
            raise ValueError("Publish comparison rules before checking this batch")
        cases = reconcile(entry["body"]["files"], parse(active["raw"]), self.service.evidence_dir or self.service.input_dir)
        if not cases:
            raise ValueError("Include at least one request or completed change.")
        result = {"id": entry["record_id"], "ruleset_hash": active["hash"], "cases": cases, "case_review_version": 2,
                  "verdict": "PASS" if all(c["matches"] for c in cases) else "EXCEPTION",
                  "requests": len(cases), "exceptions": sum(not c["matches"] for c in cases)}
        return ledger.record("batch_compared", ledger.append("batch_compared", CHECKER_SERVICE, result))

    def decide_case(self, checker, key, request_id, customer_id, comparison_id, choice, note):
        note = note.strip()
        if choice not in {"Approve", "Investigate"}:
            raise ValueError("Choose Approve or Investigate")
        with self.service.store.transaction(write=True) as ledger:
            entry = self._independent(ledger, checker, key)
            checked = self._last(ledger, "batch_compared", key)
            if not checked or checked["record_id"] != comparison_id or checked["body"].get("case_review_version") != 2:
                raise ValueError("Refresh to review the current evidence-checked comparison.")
            cases = checked["body"]["cases"]
            case = next((c for c in cases if (c["request_id"], c["customer_id"]) == (request_id, customer_id)), None)
            if case is None:
                raise KeyError("Case not in this batch")
            if case["verdict"] == "PASS":
                raise ValueError("PASS cases are approved automatically.")
            if not note and (choice == "Investigate" or case["verdict"] == "EXCEPTION"):
                raise ValueError("Add a reason for investigation or for approving an exception.")
            body = {"id": key, "request_id": request_id, "customer_id": customer_id,
                    "comparison_id": comparison_id, "verdict": case["verdict"], "choice": choice, "note": note}
            decisions = [e for e in ledger.events("batch_case_decided") if e["body"]["id"] == key]
            prior = next((e for e in decisions if (e["body"]["request_id"], e["body"]["customer_id"]) ==
                          (request_id, customer_id)), None)
            closed = self._last(ledger, "batch_checked", key)
            if prior:
                if prior["body"] != body or prior["actor"] != checker:
                    raise ValueError("A decision has already been recorded for this case.")
            elif closed:
                raise ValueError("This batch review is closed.")
            else:
                ledger.append("batch_case_decided", checker, body)
                closed = self._finish_if_complete(ledger, key, len(cases),
                                                  [e["body"]["choice"] for e in decisions] + [choice], checker)
            return summary(entry, closed, compared=True)
