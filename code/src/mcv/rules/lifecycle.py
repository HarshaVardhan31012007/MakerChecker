"""Ruleset transitions and deterministic replay comparisons."""

from mcv.app.cases import verdict
from mcv.store import plain


def active_ruleset(ledger):
    history = ledger.events("ruleset_published")
    return history[-1]["body"] if history else None


def proposal_state(ledger, proposal_id):
    proposal = ledger.record("rule_proposed", proposal_id)
    transitions = [entry for entry in ledger.entries
                   if entry["action"] in {"ruleset_published", "rule_rejected", "rule_superseded"}
                   and entry["body"].get("proposal_id") == proposal_id]
    return proposal, transitions[-1]["action"] if transitions else "pending"


def fields_by_key(result):
    grouped = {}
    for item in result.get("fields", result.get("findings", [])):
        grouped.setdefault(str(item.get("field")), []).append(item)
    return grouped


def diff_results(before, after):
    previous = {case["request_id"]: case for case in before}
    proposed = {case["request_id"]: case for case in after}
    changes = []
    for request_id in sorted(previous.keys() | proposed.keys()):
        left, right = previous.get(request_id), proposed.get(request_id)
        # A new ruleset fingerprint is expected on every result. Show changes to the review itself.
        version_fields = {"ruleset_hash", "ruleset_version"}
        left_review = {key: value for key, value in left.items() if key not in version_fields} if left else None
        right_review = {key: value for key, value in right.items() if key not in version_fields} if right else None
        if left_review == right_review:
            continue
        before_fields, after_fields = fields_by_key(left or {}), fields_by_key(right or {})
        fields = [{"field": field, "before": before_fields.get(field, []), "after": after_fields.get(field, [])}
                  for field in sorted(before_fields.keys() | after_fields.keys())
                  if before_fields.get(field) != after_fields.get(field)]
        changes.append({"request_id": request_id, "before": verdict(left) if left else None,
                        "after": verdict(right) if right else None, "fields": fields,
                        "before_case_findings": (left or {}).get("case_findings", []),
                        "after_case_findings": (right or {}).get("case_findings", [])})
    return changes


def exception_checks(items):
    checks = set()
    for item in items:
        if verdict(item) == "EXCEPTION":
            checks.add(str(item.get("code", item.get("reason_code", item.get("check", "EXCEPTION")))))
        checks.update(str(finding.get("code", finding.get("reason_code", "EXCEPTION")))
                      for finding in item.get("findings", []))
    return checks


def possibly_looser(diff):
    for change in diff:
        if (change["before"] is None or change["after"] is None
                or change["before"] not in {"PASS", "EXCEPTION"}
                or change["after"] not in {"PASS", "EXCEPTION"}
                or change["before"] == "EXCEPTION" and change["after"] == "PASS"):
            return True
        if (change["before_case_findings"] != change["after_case_findings"]
                and any(item not in change["after_case_findings"] for item in change["before_case_findings"])):
            return True
        if any(not exception_checks(field["before"]) <= exception_checks(field["after"])
               for field in change["fields"]):
            return True
    return False


def direction(classifier, before, after):
    if classifier is None:
        return "LOOSER", []
    outcome, changes = classifier(before, after)
    return ("STRICTER" if outcome == "STRICTER" else "LOOSER"), plain(changes)
