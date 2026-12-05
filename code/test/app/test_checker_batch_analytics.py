from datetime import date

from mcv.app.analytics import batch_review_activity, checker_batch_dashboard


def test_checker_activity_uses_eligible_batches_and_original_decision_dates():
    def event(day, staff, body, key=None):
        return {"at": f"{day}T10:00:00+00:00", "actor": staff, "body": body, "record_id": key}

    passed = {"matches": True, "fields": [{"status": "Match"}]}
    failed = {"verdict": "EXCEPTION", "fields": [{"status": "Missing result"},
              {"status": "Match", "evidence": [{"verdict": "EXCEPTION"}, {"verdict": "EXCEPTION"}]}]}
    records = {
        "batch_submitted": [event("2026-11-01", "maker", {"cases": [passed]}, "legacy"),
                            event("2026-12-01", "maker", {}, "eligible"),
                            event("2026-12-01", "checker", {}, "own")],
        "batch_compared": [event("2026-12-01", "service", {"id": "eligible", "cases": [passed]}),
                           event("2026-12-02", "service", {"id": "eligible", "cases": [passed, failed]}),
                           event("2026-12-02", "service", {"id": "own", "cases": [failed]})],
        "batch_case_decided": [event("2026-12-02", "checker-service", {"id": "eligible", "choice": "Approve"}),
                               event("2026-12-04", "peer", {"id": "eligible", "choice": "Investigate"}),
                               event("2026-12-04", "peer", {"id": "own", "choice": "Approve"})],
    }
    class Ledger:
        def events(self, action):
            return records[action]

    rows = batch_review_activity(Ledger(), "checker", date(2026, 12, 6))
    assert len(rows) == 36 and rows[0]["date"] == "2026-11-01" and rows[-1]["date"] == "2026-12-06"
    assert sum(row["pass"] for row in rows) == 2
    assert sum(row["exception"] for row in rows) == 1
    assert rows[-5]["causes"] == {"Missing result": 1, "Evidence check failed": 2}
    assert rows[-5]["automatic"] == 1 and rows[-3]["investigate"] == 1
    assert sum(row["approved"] for row in rows) == 0


def test_pending_queue_counts_each_batch_request_customer_and_uses_latest_comparison():
    def event(key, body, actor="maker"):
        return {"record_id": key, "actor": actor, "at": "2025-01-01T01:00:00+00:00", "body": body}

    def case(customer):
        return {"request_id": "R1", "customer_id": customer, "verdict": "EXCEPTION", "fields": [
            {"field": "routing", "status": "Value differs", "evidence": [{"verdict": "EXCEPTION"}]},
            {"field": "address", "status": "Value differs"}]}

    def comparison(key, batch, customers, version=2):
        return event(key, {"id": batch, "case_review_version": version, "cases": [case(c) for c in customers]})

    records = {
        "batch_submitted": [event(key, {}) for key in ("a", "b", "closed", "legacy", "waiting")] + [event("own", {}, "checker")],
        "batch_compared": [comparison("old", "a", ["superseded"]), comparison("new", "a", ["X", "Y"]),
                           comparison("other", "b", ["X", "Y"]), comparison("closed-run", "closed", ["X"]),
                           comparison("own-run", "own", ["X"]), comparison("legacy-run", "legacy", ["X"], 1)],
        "batch_checked": [event("closed-review", {"id": "closed"})],
        "batch_case_decided": [event("decision", {"id": "a", "request_id": "R1", "customer_id": "Y", "choice": "Approve"}, "peer")],
    }
    class Ledger:
        def events(self, name):
            return records[name]

    report = checker_batch_dashboard(Ledger(), "checker", date(2026, 12, 6))
    assert [(r["batch_id"], r["customer_id"], r["comparison_id"]) for r in report["queue"]] == [
        ("a", "X", "new"), ("b", "X", "other"), ("b", "Y", "other")]
    assert (report["pending_batch_count"], report["pending_case_count"], report["finding_count"]) == (2, 3, 9)
    assert report["findings_by_reason"] == [
        {"reason": "Value differs", "finding_count": 6, "case_count": 3},
        {"reason": "Evidence check failed", "finding_count": 3, "case_count": 3}]
    assert report["findings_by_field"] == [
        {"field": "routing", "finding_count": 6, "case_count": 3},
        {"field": "address", "finding_count": 3, "case_count": 3}]
