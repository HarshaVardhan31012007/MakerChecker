"""Application checks layered on Core's authorization and duty checks."""

from mcv.app.cases import case_view, current_run, verdict


def record_decision(ledger, request_id, run_id, result_hash, choice, note, staff_id, duty_check):
    if choice not in {"Approve", "Investigate"}:
        raise ValueError("Choose Approve or Investigate")
    if not isinstance(note, str) or len(note) > 2000:
        raise ValueError("Decision note must be at most 2000 characters")
    run = current_run(ledger, request_id)
    if run["record_id"] != run_id or run["body"]["result_hashes"][request_id] != result_hash:
        raise ValueError("The reviewed result is stale. Open the current validation run.")
    body = run["body"]
    result = next(case for case in body["results"] if case["request_id"] == request_id)
    view = case_view(ledger, run, result)
    if verdict(result) not in {"PASS", "EXCEPTION"}:
        raise ValueError("Decisions require a completed validation")
    if view["status"] != "Pending":
        raise ValueError("Review is closed. Start a new run to record another decision.")
    if any(previous["actor"] == staff_id for previous in view["decisions"]):
        raise ValueError("This staff member has already recorded a decision on this run")
    if choice == "Approve" and verdict(result) == "EXCEPTION" and not note.strip():
        raise ValueError("Approving an exception requires a written reason")
    duty_check(body)
    decision = {"request_id": request_id, "run_id": run_id, "result_hash": result_hash,
                "choice": choice, "note": note.strip()}
    ledger.append("decision", staff_id, decision)
    return case_view(ledger, run, result)
