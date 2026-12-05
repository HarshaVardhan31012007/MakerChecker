"""Read models used by the case list and Checker screen."""


def unknown_audit_labels(result):
    """Extract alias candidates from structured audit-side findings, without raw values."""
    labels = {}
    for field in result.get("fields", []):
        actual = field.get("actual")
        if not actual or not any(finding.get("code") == "UNKNOWN_FIELD" and finding.get("side") == "actual"
                                 for finding in field.get("findings", [])):
            continue
        label = field["field"]
        labels.setdefault(label, set()).add(actual["source"])
    return {label: sorted(sources) for label, sources in sorted(labels.items())}


def verdict(result):
    return result.get("verdict", result.get("result", "INCOMPLETE"))


def current_run(ledger, request_id):
    for entry in reversed(ledger.events("validation")):
        if any(case["request_id"] == request_id for case in entry["body"]["results"]):
            return entry
        if entry["body"]["request_id"] is None:
            break
    raise KeyError(request_id)


def decisions_for(ledger, run_id, request_id):
    return [entry for entry in ledger.events("decision")
            if entry["body"]["run_id"] == run_id and entry["body"]["request_id"] == request_id]


def case_view(ledger, run, result):
    request_id, run_id = result["request_id"], run["record_id"]
    history = decisions_for(ledger, run_id, request_id)
    approvals = {entry["actor"] for entry in history if entry["body"]["choice"] == "Approve"}
    required = run["body"]["required_checkers"].get(request_id, 1)
    status = "Pending"
    if verdict(result) not in {"PASS", "EXCEPTION"}:
        status = "Validation incomplete"
    elif any(entry["body"]["choice"] == "Investigate" for entry in history):
        status = "Investigate"
    elif len(approvals) >= required:
        status = "Approved"
    return {"request_id": request_id, "run_id": run_id, "result": result,
            "result_hash": run["body"]["result_hashes"][request_id],
            "ruleset_hash": run["body"]["ruleset_hash"], "engine_hash": run["body"]["engine_hash"],
            "input_hash": run["body"]["input_hash"], "status": status,
            "approvals": len(approvals), "required_checkers": required,
            "decisions": [{**entry["body"], "actor": entry["actor"], "at": entry["at"]} for entry in history]}
