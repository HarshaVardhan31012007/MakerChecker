"""Read models for Maker and Checker analytics."""

from collections import Counter
from datetime import datetime

from mcv.app.cases import case_view, verdict


def current_cases(ledger):
    current = {}
    for run in ledger.events("validation"):
        if run["body"]["request_id"] is None:
            current.clear()
        for result in run["body"]["results"]:
            current[result["request_id"]] = (run, result)
    return current


def maker_dashboard(ledger, staff):
    current = current_cases(ledger)
    submissions = []
    for entry in reversed(ledger.events("validation")):
        body = entry["body"]
        if body["submitter"] != staff or not body["submission_id"]:
            continue
        request_id = body["request_id"]
        run, result = current.get(request_id, (entry, body["results"][0]))
        view = case_view(ledger, run, result)
        submissions.append({"submission_id": body["submission_id"], "request_id": request_id,
                            "submitted_at": entry["at"], "run_id": view["run_id"],
                            "status": view["status"] if request_id in current else "Archived", "verdict": verdict(result)})
    failures = [{"at": entry["at"], **entry["body"]} for entry in reversed(ledger.events("intake_refused"))
                if entry["actor"] == staff]
    latest_own_cases = {row["request_id"]: row for row in submissions}
    return {"submitted_count": len(submissions), "unique_case_count": len(latest_own_cases),
            "cases_by_status": dict(sorted(Counter(row["status"] for row in latest_own_cases.values()).items())),
            "intake_failure_count": len(failures),
            "intake_failures_by_reason": dict(sorted(Counter(row["reason"] for row in failures).items())),
            "submissions": submissions, "intake_failures": failures}


def _findings(result):
    for finding in result.get("case_findings", []):
        yield None, finding["code"]
    for field in result.get("fields", []):
        for finding in field["findings"]:
            yield field["field"], finding["code"]
    for finding in result.get("findings", []):
        if finding.get("status") == "EXCEPTION":
            yield finding["field"], finding["code"]


def _add_group(groups, key, request_id):
    group = groups.setdefault(key, {"finding_count": 0, "request_ids": set()})
    group["finding_count"] += 1
    group["request_ids"].add(request_id)


def _sorted_groups(groups, label):
    return [{label: key, "finding_count": group["finding_count"],
             "request_count": len(group["request_ids"]), "request_ids": sorted(group["request_ids"])}
            for key, group in sorted(groups.items(), key=lambda item: (-item[1]["finding_count"], item[0]))]


def checker_dashboard(eligible, now):
    queue, reasons, fields = [], {}, {}
    for result, view, validated_at in eligible:
        request_id = result["request_id"]
        findings = list(_findings(result))
        for field, code in findings:
            _add_group(reasons, code, request_id)
            if field is not None:
                _add_group(fields, field, request_id)
        age = max(0, (now - datetime.fromisoformat(validated_at)).total_seconds()) / 3600
        remaining = view["required_checkers"] - view["approvals"]
        queue.append({"request_id": request_id, "run_id": view["run_id"], "verdict": verdict(result),
                      "validated_at": validated_at, "validation_age_hours": round(age, 2),
                      "finding_count": len(findings), "approvals_remaining": remaining})
    queue.sort(key=lambda row: (row["validated_at"], row["request_id"]))
    return {"pending_case_count": len(queue),
            "exception_case_count": sum(row["verdict"] == "EXCEPTION" for row in queue),
            "finding_count": sum(row["finding_count"] for row in queue),
            "findings_by_reason": _sorted_groups(reasons, "reason"),
            "findings_by_field": _sorted_groups(fields, "field"), "queue": queue}
