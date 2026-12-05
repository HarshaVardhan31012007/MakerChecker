"""Role-safe projections of validation records and ruleset replay diffs."""

from mcv.app.masking import mask


def masked_findings(findings):
    return [{key: item[key] for key in ("code", "rule", "side") if key in item} for item in findings]


def masked_field(field):
    return {**{key: field[key] for key in ("field", "result", "checks_run", "labels") if key in field},
            "findings": masked_findings(field.get("findings", []))}


def masked_result(result):
    safe = {key: result[key] for key in ("request_id", "verdict", "result", "summary", "labels",
            "input_hash", "ruleset_hash", "ruleset_version", "required_checkers") if key in result}
    return {**safe, "customer_id_masked": mask(result.get("customer_id")),
            "fields": [masked_field(field) for field in result.get("fields", [])],
            "case_findings": masked_findings(result.get("case_findings", []))}


def masked_case(case):
    return {**case, "result": masked_result(case["result"]),
            "decisions": [{k: v for k, v in item.items() if k != "note"} for item in case["decisions"]]}


def masked_diff(changes):
    return [{**change, "before_case_findings": masked_findings(change["before_case_findings"]),
             "after_case_findings": masked_findings(change["after_case_findings"]),
             "fields": [{"field": field["field"],
                         "before": [masked_field(f) for f in field["before"]],
                         "after": [masked_field(f) for f in field["after"]]} for field in change["fields"]]}
            for change in changes]
