"""Read models for Maker and Checker analytics."""

from collections import Counter
from datetime import datetime, timedelta

from mcv.app.batches import CHECKER_SERVICE, field_findings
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


def _eligible_batch_records(ledger, staff):
    submitted = {e["record_id"]: e for e in ledger.events("batch_submitted") if e["actor"] != staff}
    # Early batches stored their comparison at submission. Prefer the newest recorded comparison.
    comparisons = {key: e for key, e in submitted.items() if "cases" in e["body"]}
    for event in ledger.events("batch_compared"):
        key = event["body"]["id"]
        if key in submitted:
            comparisons[key] = event
    return submitted, comparisons


def _batch_findings(case):
    for field in case["fields"]:
        for finding in field_findings(field):
            yield field, finding["reason"]


def _daily_activity(ledger, today, submitted, comparisons):
    """Six extra UTC days seed the seven-day moving average."""
    first = today - timedelta(days=35)
    daily = {}
    for offset in range(36):
        day = (first + timedelta(days=offset)).isoformat()
        daily[day] = {"date": day, "pass": 0, "exception": 0, "automatic": 0,
                      "approved": 0, "investigate": 0, "causes": Counter()}

    for event in comparisons.values():
        bucket = daily.get(event["at"][:10])
        if bucket is None:
            continue
        for case in event["body"]["cases"]:
            passed = case["verdict"] == "PASS" if "verdict" in case else case["matches"]
            bucket["pass" if passed else "exception"] += 1
            bucket["causes"].update(reason for _, reason in _batch_findings(case))

    for event in ledger.events("batch_case_decided"):
        body = event["body"]
        bucket = daily.get(event["at"][:10])
        if bucket is None or body["id"] not in submitted:
            continue
        if body["choice"] == "Investigate":
            bucket["investigate"] += 1
        elif body["choice"] == "Approve":
            bucket["automatic" if event["actor"] == CHECKER_SERVICE else "approved"] += 1
    return list(daily.values())


def batch_review_activity(ledger, staff, today):
    return _daily_activity(ledger, today, *_eligible_batch_records(ledger, staff))


def checker_batch_dashboard(ledger, staff, today):
    submitted, comparisons = _eligible_batch_records(ledger, staff)
    closed = {e["body"]["id"] for e in ledger.events("batch_checked")}
    decided = set()
    for event in ledger.events("batch_case_decided"):
        body = event["body"]
        if body["id"] in submitted:
            decided.add((body["id"], body["request_id"], body["customer_id"]))
    queue = []
    reason_counts, field_counts = Counter(), Counter()
    reason_cases, field_cases = Counter(), Counter()
    for key, event in comparisons.items():
        record = event["body"]
        if key in closed or record.get("case_review_version") != 2:
            continue
        for index, case in enumerate(record["cases"]):
            request, customer = case["request_id"], case["customer_id"]
            if case["verdict"] != "EXCEPTION" or (key, request, customer) in decided:
                continue
            reasons, fields = Counter(), Counter()
            for field, reason in _batch_findings(case):
                reasons[reason] += 1
                fields[field["field"]] += 1
            reason_counts.update(reasons)
            field_counts.update(fields)
            reason_cases.update(reasons.keys())
            field_cases.update(fields.keys())
            queue.append({"batch_id": key, "comparison_id": event["record_id"], "case_index": index,
                          "submitted_at": submitted[key]["at"], "request_id": request, "customer_id": customer,
                          "finding_count": sum(reasons.values())})
    queue.sort(key=lambda row: (row["submitted_at"], row["batch_id"], row["case_index"]))

    def groups(counts, cases, label):
        return [{label: name, "finding_count": count, "case_count": cases[name]}
                for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]

    return {"batch_activity": _daily_activity(ledger, today, submitted, comparisons),
            "queue": queue, "pending_case_count": len(queue), "finding_count": sum(reason_counts.values()),
            "pending_batch_count": len({row["batch_id"] for row in queue}),
            "findings_by_reason": groups(reason_counts, reason_cases, "reason"),
            "findings_by_field": groups(field_counts, field_cases, "field")}
