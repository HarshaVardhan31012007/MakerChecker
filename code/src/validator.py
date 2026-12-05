"""Compare approved field changes with independently loaded audit events."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs" / "Data and FAQs"
RULES = ROOT / "code" / "config" / "rules.json"
EVIDENCE = ROOT / "code" / "fixtures" / "synthetic_evidence.json"

REQUEST_COLUMNS = {
    "request_change_id", "request_id", "customer_id", "field_code", "field_label",
    "requested_value", "supporting_document_required", "change_action",
}
AUDIT_COLUMNS = {
    "audit_event_id", "request_id", "company_id", "updated column", "new_value", "action_type",
}


def read_table(path, required):
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()
             if line.strip().startswith("|")]
    if len(lines) < 2 or any(not line.endswith("|") for line in lines):
        raise ValueError(f"Missing or malformed Markdown table in {path.name}")
    header, separator, *body = [
        [cell.strip() for cell in line[1:-1].split("|")] for line in lines
    ]
    if (len(set(header)) != len(header) or not required <= set(header)
            or len(separator) != len(header)
            or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in separator)):
        raise ValueError(f"Invalid table header in {path.name}")
    rows = []
    for cells in body:
        if len(cells) != len(header):
            raise ValueError(f"Invalid table row in {path.name}")
        row = dict(zip(header, cells))
        if any(not row[column] for column in required):
            raise ValueError(f"Blank required column in {path.name}")
        rows.append(row)
    return rows


def field_aliases(rules):
    if not rules.get("version") or not rules.get("fields"):
        raise ValueError("Rules require a version and at least one field")
    aliases = {}
    for field, rule in rules["fields"].items():
        if rule["comparison"] not in {"exact", "settlement_padding"}:
            raise ValueError(f"Unsupported comparison for {field}")
        requirements = rule.get("evidence_requirements", [])
        if not isinstance(requirements, list):
            raise ValueError(f"Evidence requirements for {field} must be a list")
        for requirement in requirements:
            if (not isinstance(requirement, dict)
                    or set(requirement) - {"document_type", "allowed_statuses", "allowed_sources"}
                    or not isinstance(requirement.get("document_type"), str)
                    or not requirement["document_type"].strip()):
                raise ValueError(f"Invalid evidence requirement for {field}")
            for name in ("allowed_statuses", "allowed_sources"):
                if name in requirement:
                    values = requirement[name]
                    if (not isinstance(values, list) or not values
                            or any(not isinstance(value, str) or not value.strip() for value in values)):
                        raise ValueError(f"{name} for {field} must contain one or more nonblank strings")
        for label in [field, *rule["aliases"]]:
            key = label.casefold()
            if key in aliases and aliases[key] != field:
                raise ValueError(f"Conflicting alias: {label}")
            aliases[key] = field
    return aliases


def compare(rule, expected, actual):
    if "audit_values" in rule:
        if actual not in rule["audit_values"]:
            return False, "Audit value has no configured code translation."
        actual = rule["audit_values"][actual]
    if rule["comparison"] == "settlement_padding":
        if not re.fullmatch(r"[0-9]{9}", expected) or not re.fullmatch(r"(?:0)?[0-9]{9}", actual):
            return False, "Settlement values have an invalid format for this rule."
        # Accept one optional audit-side padding zero, preserving the original nine digits.
        actual = actual[-9:]
    return expected == actual, (
        "Values match under the configured rule." if expected == actual else "Values differ under the configured rule."
    )


def finding(field, code, reason, request=None, events=(), rule=None, evidence_reference=None):
    actual_values = [event["new_value"] for event in events]
    return {
        "field": field,
        "status": "PASS" if code == "match" else "EXCEPTION",
        "code": code,
        "expected": request["requested_value"] if request else None,
        "actual": actual_values[0] if len(actual_values) == 1 else actual_values or None,
        "rule": rule or code,
        "reason": reason,
        "request_change_id": request["request_change_id"] if request else None,
        "audit_event_ids": [event["audit_event_id"] for event in events],
        "evidence_reference": evidence_reference,
    }


def check_evidence(field, row, events, rule, records):
    requirements = rule.get("evidence_requirements", [])
    if not requirements:
        requirements = [{}] if row["supporting_document_required"] == "1" else []
    findings, accepted = [], []
    for requirement in requirements:
        kind = requirement.get("document_type")
        statuses = requirement.get("allowed_statuses")
        sources = requirement.get("allowed_sources")
        candidates = [record for record in records if not kind or record.get("document_type") == kind]
        valid = [record for record in candidates
                 if (statuses is None or record.get("status") in statuses)
                 and (sources is None or record.get("source") in sources)]
        if valid:
            accepted.extend(record["reference"] for record in valid)
            continue
        if not records:
            code, reason = "missing_evidence", "No evidence is linked to this request, customer, and field."
        elif not candidates:
            code, reason = "wrong_evidence_type", f"No linked evidence has the required document type: {kind}."
        else:
            code, reason = "unacceptable_evidence", "No linked document of the required type has both an allowed status and source."
        result = finding(field, code, reason, row, events, "required_evidence")
        result["check"] = "supporting_evidence"
        result["evidence_requirement"] = requirement
        result["evidence_records"] = records
        findings.append(result)
    return list(dict.fromkeys(accepted)), findings


def validate(requests, events, rules, evidence):
    aliases = field_aliases(rules)
    evidence_by_field = defaultdict(list)
    for row in evidence:
        if not row["reference"].strip():
            raise ValueError("Evidence reference must not be blank")
        key = (row["request_id"], row["customer_id"], row["field"])
        evidence_by_field[key].append({name: row[name] for name in
                                       ("reference", "document_type", "status", "source") if name in row})
    requests_by_id, audit_by_id = defaultdict(list), defaultdict(list)
    for row in requests:
        requests_by_id[row["request_id"]].append(row)
    for event in events:
        audit_by_id[event["request_id"]].append(event)

    results = []
    for request_id in sorted(requests_by_id.keys() | audit_by_id.keys()):
        approved = requests_by_id[request_id]
        actual = audit_by_id[request_id]
        customers = {row["customer_id"] for row in approved}
        if len(customers) != 1:
            code = "unrequested_request" if not customers else "ambiguous_customer"
            findings = [finding(None, code, "No unique approved customer for this request ID.", events=actual)]
        else:
            customer = next(iter(customers))
            findings = reconcile(approved, actual, customer, aliases, rules["fields"], evidence_by_field)
        results.append({
            "request_id": request_id,
            "verdict": "EXCEPTION" if any(item["status"] == "EXCEPTION" for item in findings) else "PASS",
            "findings": findings,
        })
    return {"rule_version": rules["version"], "requests": results}


def reconcile(approved, actual, customer, aliases, fields, evidence):
    findings = []
    expected_by_field, actual_by_field = defaultdict(list), defaultdict(list)
    for row in approved:
        names = {aliases.get(row[column].casefold()) for column in ("field_code", "field_label")} - {None}
        if len(names) != 1:
            findings.append(finding(row["field_code"], "unmapped_request_field", "No unique configured field for the approved change.", row))
            continue
        expected_by_field[next(iter(names))].append(row)

    for event in actual:
        label = event["updated column"]
        if event["company_id"] != customer:
            findings.append(finding(label, "wrong_customer", "Audit customer ID differs from the approved customer ID.", events=[event]))
            continue
        field = aliases.get(label.casefold())
        if field is None:
            findings.append(finding(label, "unmapped_audit_field", "No approved mapping for this audit field.", events=[event]))
            continue
        actual_by_field[field].append(event)

    for field in sorted(expected_by_field.keys() | actual_by_field.keys()):
        rows, events = expected_by_field[field], actual_by_field[field]
        if not rows:
            findings.append(finding(field, "unauthorized_change", "The audit field has no approved change.", events=events))
            continue
        if len(rows) != 1 or len(events) > 1:
            findings.append(finding(field, "ambiguous_match", "Multiple records are candidates for this field.", events=events))
            continue
        row = rows[0]
        rule = fields[field]
        if row["supporting_document_required"] not in {"0", "1"}:
            raise ValueError("supporting_document_required must be 0 or 1")
        references, evidence_findings = check_evidence(
            field, row, events, rule, evidence.get((row["request_id"], customer, field), [])
        )
        findings.extend(evidence_findings)
        if not events:
            findings.append(finding(field, "missing_implementation", "No matching audit event for the approved field.", row))
            continue
        if row["change_action"] != "UPDATE" or events[0]["action_type"] != "CHANGE":
            findings.append(finding(field, "unsupported_action", "This prototype compares approved UPDATE and audit CHANGE records.", row, events))
            continue
        matched, reason = compare(rule, row["requested_value"], events[0]["new_value"])
        rule_name = rule["comparison"] + (" + audit code map" if "audit_values" in rule else "")
        value_finding = finding(field, "match" if matched else "field_mismatch", reason,
                                row, events, rule_name, references[0] if references else None)
        value_finding["check"] = "value_comparison"
        value_finding["evidence_references"] = references
        findings.append(value_finding)
    return findings


def run(request_path, audit_path, rules_path, evidence_path):
    requests = read_table(request_path, REQUEST_COLUMNS)
    if not requests:
        raise ValueError("No approved request records were supplied")
    events = read_table(audit_path, AUDIT_COLUMNS)
    rules = json.loads(rules_path.read_text(encoding="utf-8-sig"))
    evidence = json.loads(evidence_path.read_text(encoding="utf-8-sig"))["records"]
    return validate(requests, events, rules, evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, default=DATA / "source-request.md")
    parser.add_argument("--audit", type=Path, default=DATA / "actual-changes-done.md")
    parser.add_argument("--rules", type=Path, default=RULES)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    try:
        result = run(args.requests, args.audit, args.rules, args.evidence)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Validation incomplete: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
