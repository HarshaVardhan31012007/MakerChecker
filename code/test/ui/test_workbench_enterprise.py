"""Enterprise UI security headers, WCAG accessibility, compliance packet, and ML route tests."""

from __future__ import annotations

import base64
import json
from dataclasses import replace
import pytest
from fastapi.testclient import TestClient

from mcv.api.main import create_app
from mcv.app.authz import Actor
from mcv.app.service import Ports, Refused, Service, Unavailable
from mcv.store import Store, digest


@pytest.fixture
def workbench_service(tmp_path):
    source = tmp_path / "sources"
    source.mkdir()
    (source / "inputs.json").write_text(
        json.dumps(
            {
                "requests": [
                    {
                        "request_id": "REQ-1001",
                        "customer_id": "CUST-9001",
                        "secondary_approval_required": "0",
                    }
                ],
                "header": [
                    {
                        "request_id": "REQ-1001",
                        "requestor_id": "NAC101",
                        "approver_id": "NAC900",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    def load(directory, sources):
        return json.loads((directory / "inputs.json").read_text(encoding="utf-8"))

    def validate(inputs, rules):
        for row in inputs["requests"]:
            yield {
                "request_id": row["request_id"],
                "customer_id": row["customer_id"],
                "verdict": "PASS",
                "required_checkers": 1,
                "summary": {"requested": 1, "matched": 1, "exceptions": 0, "unrequested": 0, "documents": 0},
                "fields": [{"field": "settlement_routing", "result": "PASS", "findings": []}],
                "case_findings": [],
            }

    def authorize(actor, action, obj):
        if action in {"baseline_import", "approve_proposal", "reject_proposal"} and actor.role != "admin":
            raise Refused("Admin role required")
        if action in {"submit", "decide"} and actor.role != "operator":
            raise Refused("Operator role required")

    def duty(actor, header, submitter):
        if actor.staff_id in {header["requestor_id"], header["approver_id"], submitter}:
            raise Refused("Separation of duty refused")

    ports = Ports(
        load,
        lambda directory, sources: load(directory, sources)["header"],
        lambda text, kind: json.loads(text),
        lambda raw: raw,
        digest,
        validate,
        authorize,
        duty,
        "enterprise-test-core",
        lambda old, new: ("LOOSER", []),
    )
    service = Service(Store(tmp_path / "enterprise-ui.sqlite3", b"K" * 32), ports, source)
    admin1 = Actor("admin1", "NAC950", "admin")
    admin2 = Actor("admin2", "NAC951", "admin")
    admin3 = Actor("admin3", "NAC952", "admin")
    pid = service.import_baseline(admin1, json.dumps({"fields": {"settlement_routing": {"aliases": ["ABA"]}}}), "json")
    service.approve_proposal(admin2, pid)
    service.approve_proposal(admin3, pid)
    return service


def test_security_headers_on_workbench_and_api_routes():
    def pending():
        raise Unavailable("Pending")

    with TestClient(create_app(service_factory=pending)) as client:
        for method, path in (("GET", "/"), ("GET", "/api/state"), ("GET", "/api/preview"), ("POST", "/api/auth/logout")):
            res = client.request(method, path)
            assert res.status_code == 200
            assert res.headers["x-content-type-options"] == "nosniff"
            assert res.headers["x-frame-options"] == "DENY"
            assert res.headers["referrer-policy"] == "no-referrer"
            assert res.headers["cache-control"] == "no-store"


def test_accessibility_landmarks_and_print_compliance_styles():
    with TestClient(create_app(service_factory=lambda: (_ for _ in ()).throw(Unavailable("Pending")))) as client:
        html = client.get("/").text
        assert 'href="#mainWorkspace"' in html
        assert 'role="main"' in html
        assert 'aria-live="polite"' in html
        assert all(f'href="/signin/{role}"' in html for role in ("maker", "checker", "admin"))
        assert "@media print" in client.get("/assets/workspace.css").text
        assert "SIMULATED" not in html
        assert "Choose your" in html


@pytest.mark.parametrize(
    "path",
    [
        "/api/cases",
        "/api/cases/REQ-1001",
        "/api/cases/REQ-1001/packet",
        "/api/cases/REQ-1001/aliases",
        "/api/rules/inbox",
        "/api/analytics",
        "/api/export.csv",
        "/api/verify",
        "/api/proposals",
    ],
)
def test_unauthenticated_sensitive_endpoints_refused(path, workbench_service):
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        assert client.get(path).status_code == 401


def test_compliance_audit_packet_masks_customer_id_and_includes_seals(monkeypatch, workbench_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        assert client.post("/api/auth/login", json={"username": "maker1", "password": "demo-secret-123"}).status_code == 200
        assert client.post("/api/cases/run-all").status_code == 200
        assert client.post("/api/cases/REQ-1001/submit", json={"submission_id": "sub-ent-1"}).status_code == 200

        res = client.get("/api/cases/REQ-1001/packet")
        assert res.status_code == 200
        packet = res.json()
        assert packet["label"] == "SIMULATED"
        assert packet["customer_id_masked"] == "••••••9001"
        assert "CUST-9001" not in json.dumps(packet)
        assert set(packet["seals"].keys()) == {"run_id", "result_hash", "ruleset_hash", "engine_hash", "input_hash"}
        assert client.post("/api/auth/login", json={"username": "checker1", "password": "demo-secret-123"}).status_code == 200
        reviewed = client.get("/api/cases/REQ-1001").json()
        assert reviewed["can_decide"]
        decision = {"run_id": reviewed["run_id"], "result_hash": reviewed["result_hash"],
                    "choice": "Approve", "note": "Private review note"}
        assert client.post("/api/cases/REQ-1001/decide", json=decision).status_code == 200
        shared = client.get("/api/cases/REQ-1001/packet").json()
        assert shared["status"] == "Approved" and shared["decisions"][0]["choice"] == "Approve"
        assert "note" not in shared["decisions"][0]
        assert "customer_id" not in shared["result"]


def test_case_scoped_alias_and_rule_drafts_endpoints(monkeypatch, workbench_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        drafts = client.get("/api/rules/drafts")
        assert drafts.status_code == 200
        assert drafts.json()["evidence_missing_excluded"] is True

        assert client.post("/api/auth/login", json={"username": "maker1", "password": "demo-secret-123"}).status_code == 200
        assert client.post("/api/cases/run-all").status_code == 200

        assert client.get("/api/cases/REQ-1001/aliases").status_code == 403
        assert client.post("/api/auth/login", json={"username": "checker1", "password": "demo-secret-123"}).status_code == 200
        aliases = client.get("/api/cases/REQ-1001/aliases")
        assert aliases.status_code == 200
        assert "suggestions" in aliases.json()


def test_live_drafts_find_patterns_while_protecting_code_values(workbench_service):
    def validate(inputs, rules):
        yield {"request_id": "REQ-1001", "verdict": "EXCEPTION", "fields": [
            {"field": "routing", "expected": {"raw": "01234"}, "actual": {"raw": "1234"},
             "findings": [{"code": "VALUE_MISMATCH"}]},
            {"field": "delivery", "expected": {"raw": "Mail"}, "actual": {"raw": "99"},
             "findings": [{"code": "UNKNOWN_VALUE"}]}]}

    service = workbench_service
    service.ports = replace(service.ports, validate=validate)
    maker = Actor("maker1", "NAC800", "operator")
    checker = Actor("checker1", "NAC905", "operator")
    service.submit(maker, "REQ-1001", "draft-example")
    maker_drafts = {row["kind"]: row for row in service.rule_drafts(maker)}
    assert maker_drafts["zero_pad"]["change"] == {"add_step": {"zero_pad": "5"}}
    assert maker_drafts["code_table_entry"]["change"] == {}
    assert "Mail" not in json.dumps(maker_drafts)
    checker_drafts = {row["kind"]: row for row in service.rule_drafts(checker)}
    assert checker_drafts["code_table_entry"]["change"] == {"code": "99", "meaning": "Mail"}


def test_authenticated_desks_and_upload_handoff(monkeypatch, workbench_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "workspace-demo")
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(user, role):
            return client.post("/api/auth/login", json={"username": user, "password": "workspace-demo", "workspace": role})

        assert client.get("/workspace/maker/intake", follow_redirects=False).status_code == 303
        assert login("maker1", "admin").status_code == 401
        assert client.get("/api/updates").status_code == 401
        assert login("maker1", "maker").status_code == 200
        assert client.get("/workspace/maker/intake").status_code == 200
        assert client.get("/workspace/checker/review").status_code == 403
        assert client.get("/workspace/checker/source-review").status_code == 403
        assert client.get("/api/analytics/checker").status_code == 403
        path = "/api/cases/REQ-1001"
        payload = {"submission_id": "files-1", "files": [{"name": "note.txt", "content": "aGVsbG8="}]}
        invalid = {**payload, "files": [{"name": "../note.txt", "content": "aGVsbG8="}]}
        assert client.post(path + "/upload", json=invalid).status_code == 422
        res = client.post(path + "/upload", json=payload)
        assert res.status_code == 200, res.text
        run = res.json()["run_id"]
        docs = path + "/runs/" + run + "/documents"
        assert client.get(docs).status_code == 403
        assert client.post(path + "/upload", json=payload).json()["run_id"] == run
        payload["files"][0]["content"] = "Yg=="
        assert client.post(path + "/upload", json=payload).status_code == 400
        assert client.get("/api/analytics/maker").json()["submitted_count"] == 1
        assert login("checker1", "checker").status_code == 200
        assert client.post(path + "/upload", json=payload).status_code == 403
        for old_path in ("source-review?case=REQ-1001", "review?case=REQ-1001"):
            page = client.get("/workspace/checker/" + old_path)
            assert page.url.path == "/workspace/checker/review" and not page.url.query
            assert "Other case reviews" not in page.text
            assert "Review a batch" in page.text and "Suggestions &amp; replay" in page.text
        assert all("REQ-1001" not in u["message"] for u in client.get("/api/updates").json()["updates"])
        doc, = client.get(docs).json()
        assert doc["size"] == 5 and "content" not in doc
        assert doc["sha256"] == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
        assert client.get(docs + "/0").content == b"hello"
        assert client.get(docs + "/1").status_code == 404
        assert login("approver0", "checker").status_code == 200
        assert client.get(docs + "/0").status_code == 403
        assert login("admin1", "admin").status_code == 200
        assert client.get("/workspace/admin/approvals").status_code == 200
        assert client.get(docs).status_code == 403
        assert client.get("/api/verify").json()["ok"]


def test_individual_passwords_override_the_shared_demo_password(tmp_path, monkeypatch, workbench_service):
    from mcv.app.accounts import hash_password

    passwords = tmp_path / "passwords.json"
    passwords.write_text(json.dumps({"maker1": hash_password("maker-secret"), "checker1": hash_password("checker-secret")}))
    monkeypatch.setenv("MCV_WEB_PASSWORDS_FILE", str(passwords))
    monkeypatch.setenv("DEMO_PASSWORD", "shared")
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(user, role, password):
            return client.post("/api/auth/login", json={"workspace": role, "username": user, "password": password})
        assert login("maker1", "maker", "maker-secret").status_code == 200
        assert login("checker1", "checker", "maker-secret").status_code == 401
        assert login("checker1", "checker", "shared").status_code == 401
        assert login("admin1", "admin", "shared").status_code == 401
        assert login("checker1", "checker", "checker-secret").status_code == 200
        passwords.write_text("{}")
        assert login("maker1", "maker", "maker-secret").status_code == 401

def test_legacy_address_upload_is_closed(workbench_service):
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        assert client.post("/api/address-updates", json={}).status_code == 405

def test_two_csv_batch_handoff(monkeypatch, workbench_service):
    from mcv.app.service import CONFIG
    from mcv.rules.loader import load_strict
    from mcv.app.batches import BatchReviews

    raw = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml")
    author, admin = Actor("checker1", "NAC905", "operator"), Actor("admin1", "NAC950", "admin")
    proposal = workbench_service.propose(author, json.dumps(raw), "json")
    workbench_service.approve_proposal(admin, proposal["proposal_id"])
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "batch-demo")
    base = "/api/batches"

    def upload(role, content):
        return {"purpose": role, "name": role + ".csv", "content": base64.b64encode(content.encode()).decode()}

    source = upload("source_request", "request_id,customer_id,field,requested_value\nR1,C1,delivery_method,Mail\nR1,C1,email,a@b\nR2,C2,phone,0012\nR3,C3,name,Amy")
    actual = upload("actual_results", "request_id,company_id,updated column,new_value\nR2,C2,phone,12\nR1,C1,email,a@b\nR1,C1,DELIVERY_METHOD,01\nR4,C4,name,Tom")
    payload = {"submission_id": "mixed", "files": [actual, source]}
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(user, role):
            assert client.post("/api/auth/login", json={"workspace": role,"username": user, "password": "batch-demo"}).is_success

        assert client.get(base).status_code == 401
        login("maker1", "maker")
        for files in ([source], [source, source], [source, actual, actual], [source, {**actual, "name": "other.txt"}]):
            assert client.post(base, json={**payload, "files": files}).status_code == 422
        r = client.post(base, json=payload)
        assert r.status_code == 200, r.text
        key = r.json()["id"]
        assert r.json()["status"] == "Waiting for review"
        assert "exceptions" not in r.json()
        assert client.post(f"{base}/{key}/open").status_code == 403
        assert client.post(f"{base}/{key}/compare").status_code == 403
        for header in ("match", "exception", "verdict", "comparison_status"):
            labeled = upload("source_request", f"request_id,field,requested_value,{header}\nR1,email,a@b,Match")
            assert client.post(base, json={**payload, "files": [labeled, actual]}).status_code == 400
        preview = client.post(base + "/preview", json=payload).json()
        assert preview[0]["rows"][2][-1] == "0012"
        sample_files = [upload(role, client.get("/assets/" + role + ".csv").text) for role in ("source_request", "actual_results")]
        source_table, audit_table = client.post(base + "/preview", json={**payload, "files": sample_files}).json()
        assert source_table["headers"][:3] == ["request_change_id", "request_id", "customer_id"]
        assert audit_table["headers"][:6] == ["audit_event_id", "request_id", "report_process_date", "location_code", "Request_id", "company_id"]
        assert audit_table["rows"][0][3] == "0001"
        assert source_table["count"] == audit_table["count"] == 14
        assert client.post(base, json=payload).json()["id"] == key
        assert "comparison" not in client.get(f"{base}/{key}").json()
        with workbench_service.store.transaction() as ledger:
            assert "cases" not in ledger.record("batch_submitted", key)["body"]
            comparison, = ledger.events("batch_compared")
            assert comparison["body"]["id"] == key
            assert comparison["actor"] == "checker-service"
            assert not ledger.events("batch_checked")
        assert client.post(f"{base}/{key}/decision", json={"status": "Approved"}).status_code == 403
        with pytest.raises(PermissionError):
            BatchReviews(workbench_service).review("NAC800", "checker", key)

        def wide(id_, result):
            return {"submission_id": id_, "files": [
                upload("source_request",'request_id,city,code\nR1,"Pune, IN",001'),
                upload("actual_results",result)]}
        clean = wide("ok", 'request_id,code,city\nR1,001,"Pune, IN"')
        clean["files"] = [upload("source_request", 'request_id,city,code\nR1,"Pune, IN",001\nR2,Delhi,002'),
                          upload("actual_results", 'request_id,code,city\nR2,002,Delhi\nR1,001,"Pune, IN"')]
        receipt = client.post(base, json=clean).json()
        clean_key = receipt["id"]
        assert receipt["status"] == "Approved"
        assert client.post(base, json=clean).json() == receipt
        duplicate = wide("duplicate", 'request_id,code,city\nR1,001,"Pune, IN"\nR1,001,"Pune, IN"')
        duplicate_key = client.post(base, json=duplicate).json()["id"]
        assert client.post(base, json={**duplicate,"submission_id":"ok"}).status_code == 400
        bad = wide("bad", "request_id,code,city\nR1,001")
        assert client.post(base, json=bad).status_code == 400
        assert len(client.get(base).json()) == 3
        # A failed comparison must never produce a ready batch or leave a partial submission.
        with monkeypatch.context() as unavailable:
            unavailable.setattr("mcv.app.batches.active_ruleset", lambda ledger: None)
            assert client.post(base, json={**clean, "submission_id":"unavailable"}).status_code == 400
        assert len(client.get(base).json()) == 3
        login("checker1", "checker")
        assert client.get(f"{base}/{key}").json()["comparison"] == comparison["body"]
        opened = client.post(f"{base}/{key}/open").json()
        assert opened["status"] == "Waiting for review"
        assert opened["compared_by"] == "checker-service"
        result = opened["comparison"]
        assert (result["requests"], result["exceptions"]) == (4, 3)
        assert [row["fields"][0]["status"] for row in result["cases"]] == ["Match", "Value differs", "Missing result", "Unrequested result"]
        mismatch, missing, extra = [case["fields"][0] for case in result["cases"][1:]]
        assert mismatch["expected"] == [{"row": 4, "value": "0012"}]
        assert mismatch["actual"] == [{"row": 2, "value": "12"}]
        assert mismatch["rule_applied"] == "Exact text comparison" and "leading zeros" in mismatch["reason"]
        assert not missing["actual"] and "result" in missing["rule_applied"] and "request CSV" in missing["reason"]
        assert not extra["expected"] and "request" in extra["rule_applied"] and "results CSV" in extra["reason"]
        assert client.post(f"{base}/{key}/compare").json() == result
        assert client.post(f"{base}/{key}/open").json()["comparison"] == result
        with workbench_service.store.transaction() as ledger:
            assert len(ledger.events("batch_compared")) == 3
            closed, = ledger.events("batch_checked")
            assert closed["body"]["id"] == clean_key and closed["actor"] == "checker-service"
        assert client.get(f"{base}/{key}").json()["compared_by"] == "checker-service"
        duplicate_result = client.post(f"{base}/{duplicate_key}/compare").json()
        assert duplicate_result["exceptions"] == 1
        repeated = duplicate_result["cases"][0]["fields"][0]
        assert repeated["status"] == "Duplicate key" and len(repeated["actual"]) == 2
        assert "One row" in repeated["rule_applied"] and "2 result row(s)" in repeated["reason"]
        clean_view = client.get(f"{base}/{clean_key}").json()
        assert clean_view["comparison"]["exceptions"] == 0
        assert [(d["request_id"], d["choice"], d["checker"]) for d in clean_view["case_decisions"]] == [
            ("R1", "Approve", "checker-service"), ("R2", "Approve", "checker-service")]
        assert client.post(base, json=clean).status_code == 403
        assert client.post(f"{base}/{key}/decision", json={"status":"Approved"}).status_code == 409
        for case in result["cases"]:
            choice = "Approve" if case["matches"] else "Investigate"
            response = client.post(f"{base}/{key}/case-decisions", json={
                "request_id":case["request_id"], "customer_id":case["customer_id"],
                "comparison_id":opened["comparison_id"], "choice":choice, "note":"Review this case"})
            assert response.status_code == (400 if case["matches"] else 200)
        assert client.post(f"{base}/{clean_key}/case-decisions", json={
            "request_id":"R1","customer_id":"","comparison_id":clean_view["comparison_id"],"choice":"Approve"}).status_code == 400
        with workbench_service.store.transaction() as ledger:
            assert [e["actor"] for e in ledger.events("batch_checked")] == ["checker-service", "NAC905"]
        assert client.post(f"{base}/{key}/open").json()["status"] == "Investigate"
        login("maker1", "maker")
        assert client.get(f"{base}/{key}").json()["status"] == "Investigate"
        assert client.get(f"{base}/{clean_key}").json()["status"] == "Approved"
        assert "comparison" not in client.get(f"{base}/{key}").json()
        assert all("exceptions" not in batch for batch in client.get(base).json())

    # A batch left unopened by the previous release is recovered without a Checker session.
    with workbench_service.store.transaction(write=True) as ledger:
        legacy = ledger.append("batch_submitted", "NAC800", {"submission_id":"old", "files":[source, actual]})
    batches = BatchReviews(workbench_service)
    assert batches.queue("NAC800", "maker")[0]["status"] == "Awaiting comparison"
    assert batches.compare_outstanding()
    assert batches.compare_outstanding()
    assert batches.queue("NAC800", "maker")[0]["status"] == "Waiting for review"
    with workbench_service.store.transaction() as ledger:
        assert len([e for e in ledger.events("batch_compared") if e["body"]["id"] == legacy]) == 1
        approved, = [e for e in ledger.events("batch_case_decided") if e["body"]["id"] == legacy]
        assert approved["body"]["request_id"] == "R1" and approved["actor"] == "checker-service"
        assert len(ledger.events("batch_checked")) == 2


def test_seeded_batch_evidence_and_individual_signoff(monkeypatch, workbench_service):
    from mcv.app.service import CONFIG
    from mcv.rules.loader import load_strict

    workbench_service.evidence_dir = CONFIG.parent / "data" / "simulated"
    raw = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml")
    proposal = workbench_service.propose(Actor("checker1", "NAC905", "operator"), json.dumps(raw), "json")
    workbench_service.approve_proposal(Actor("admin1", "NAC950", "admin"), proposal["proposal_id"])
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "seeded-demo")
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(user, role):
            assert client.post("/api/auth/login", json={"workspace":role,"username":user,"password":"seeded-demo"}).is_success

        login("maker1", "maker")
        files = []
        for purpose in ("source_request", "actual_results"):
            name = purpose + ".csv"
            data = client.get("/assets/" + name).content
            files.append({"purpose":purpose,"name":name,"content":base64.b64encode(data).decode()})
        sent = client.post("/api/batches", json={"files": files, "submission_id":"five-seeds"})
        assert sent.is_success, sent.text
        url = "/api/batches/" + sent.json()["id"]
        login("checker1", "checker")
        view = client.get(url).json()
        result = view["comparison"]
        assert result["verdict"] == "EXCEPTION" and result["exceptions"] == 4
        cases = result["cases"]
        assert [(c["request_id"], c["verdict"]) for c in cases] == [
            ("REQ-1001","PASS"), ("REQ-1002","EXCEPTION"), ("REQ-1003","EXCEPTION"),
            ("REQ-1004","EXCEPTION"), ("REQ-1005","EXCEPTION")]
        routing = [next(f for f in c["fields"] if f["field"] == "settlement_routing") for c in cases]
        assert [f["status"] for f in routing] == ["Match","Value differs","Missing result","Unrequested result","Match"]
        assert [f["verdict"] for f in routing] == ["PASS","EXCEPTION","EXCEPTION","EXCEPTION","EXCEPTION"]
        assert routing[0]["evidence"][0]["documents"][0]["status"] == "valid"
        missing = routing[-1]["evidence"][0]
        assert missing["verdict"] == "EXCEPTION" and not missing["documents"]
        assert "request change 12" in missing["reason"] and "Simulated" in missing["source"]
        auto, = view["case_decisions"]
        assert (auto["request_id"], auto["choice"], auto["checker"]) == ("REQ-1001", "Approve", "checker-service")
        analytics = "/api/analytics/checker?scope=batches"
        report = client.get(analytics).json()
        assert [r["request_id"] for r in report["queue"]] == [c["request_id"] for c in cases[1:]]
        assert any(r["reason"] == "Evidence check failed" for r in report["findings_by_reason"])
        assert any(r["field"] == "settlement_routing" for r in report["findings_by_field"])
        for n, case in enumerate(cases):
            choice = "Investigate" if n == 4 else "Approve"
            body = {"request_id":case["request_id"],"customer_id":case["customer_id"],
                    "choice":choice,"note":"","comparison_id":view["comparison_id"]}
            if n:
                assert client.post(url + "/case-decisions", json=body).status_code == 400
                body["note"] = "Review missing evidence" if n == 4 else "Exception reviewed and accepted"
            if n == 0:
                assert client.post(url + "/case-decisions", json={**body,"customer_id":"wrong"}).status_code == 404
                assert client.post(url + "/case-decisions", json={**body,"comparison_id":"outdated"}).status_code == 400
                assert client.post(url + "/case-decisions", json=body).status_code == 400
                continue
            response = client.post(url + "/case-decisions", json=body)
            assert response.json()["status"] == ("Investigate" if n == 4 else "Waiting for review")
            report = client.get(analytics).json()
            assert report["pending_case_count"] == 4 - n
            assert case["request_id"] not in [r["request_id"] for r in report["queue"]]
            assert sum(r["finding_count"] for r in report["findings_by_reason"]) == report["finding_count"]
            assert client.post(url + "/case-decisions", json=body).is_success
            assert client.post(url + "/case-decisions", json={**body,"note":"Changed decision"}).status_code == 400
        completed = client.get(url).json()
        assert report["findings_by_reason"] == report["findings_by_field"] == []
        assert completed["comparison"] == result and len(completed["case_decisions"]) == 5
        login("maker1", "maker")
        assert client.get(analytics).status_code == 403
        assert client.post(url + "/case-decisions", json=body).status_code == 403
        assert "comparison" not in client.get(url).json()
        assert client.get(url).json()["case_decisions"][-1]["note"] == "Review missing evidence"


def test_single_field_exceptions_from_csv_upload_to_checker_decision(monkeypatch, workbench_service):
    from mcv.app.service import CONFIG
    from mcv.rules.loader import load_strict

    rules = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml")
    proposal = workbench_service.propose(Actor("checker1", "NAC905", "operator"), json.dumps(rules), "json")
    workbench_service.approve_proposal(Actor("admin1", "NAC950", "admin"), proposal["proposal_id"])
    workbench_service.evidence_dir = CONFIG.parent / "data" / "simulated"
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "checker-test-pass")
    source = ("request_id,customer_id,request_change_id,field,requested_value\n"
              "REQ-EX,C1,1,settlement_routing,ABC\nREQ-EX,C1,2,settlement_routing,DEF")
    actual = "request_id,customer_id,field,actual_value\nREQ-EX,C1,settlement_routing,XYZ"
    files = [{"purpose": purpose, "name": purpose + ".csv", "content": base64.b64encode(csv.encode()).decode()}
             for purpose, csv in (("source_request", source), ("actual_results", actual))]
    analytics = "/api/analytics/checker?scope=batches"
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(role):
            assert client.post("/api/auth/login", json={"workspace": role, "username": role + "1",
                                                       "password": "checker-test-pass"}).is_success

        login("maker")
        upload = client.post("/api/batches", json={"files": files, "submission_id": "one-field"})
        assert upload.is_success, upload.text
        url = "/api/batches/" + upload.json()["id"]
        login("checker")
        view = client.get(url).json()
        case, = view["comparison"]["cases"]
        field, = case["fields"]
        findings = field["findings"]
        assert case["verdict"] == field["verdict"] == "EXCEPTION"
        assert [(f["reason"], f["side"], f.get("row")) for f in findings] == [
            ("Duplicate key", "expected", None),
            ("Invalid value", "expected", 2), ("Invalid value", "expected", 3), ("Invalid value", "actual", 2),
            ("Evidence check failed", "expected", 2), ("Evidence check failed", "expected", 3)]
        assert all(f["detail"] and f["rule"] for f in findings)
        assert "change 1" in findings[4]["detail"] and "change 2" in findings[5]["detail"]
        report = client.get(analytics).json()
        assert report["pending_case_count"] == 1 and report["queue"][0]["finding_count"] == report["finding_count"] == 6
        assert report["findings_by_field"] == [{"field": "settlement_routing", "finding_count": 6, "case_count": 1}]
        assert [(r["reason"], r["finding_count"], r["case_count"]) for r in report["findings_by_reason"]] == [
            ("Invalid value", 3, 1), ("Evidence check failed", 2, 1), ("Duplicate key", 1, 1)]
        decision = client.post(url + "/case-decisions", json={"comparison_id": view["comparison_id"],
                               "request_id": "REQ-EX", "customer_id": "C1", "choice": "Investigate",
                               "note": "Review both source rows and their supporting evidence."})
        assert decision.is_success and decision.json()["status"] == "Investigate"
        after = client.get(analytics).json()
        assert after["finding_count"] == after["pending_case_count"] == 0
        assert after["findings_by_field"] == after["findings_by_reason"] == []
        assert view["comparison"] == client.get(url).json()["comparison"]
        assert sum(sum(day["causes"].values()) for day in after["batch_activity"]) == 6


def test_batch_evidence_fails_closed_for_unavailable_register_and_altered_file(tmp_path):
    import shutil
    from mcv.app.batches import reconcile
    from mcv.app.service import CONFIG
    from mcv.rules.loader import load_strict
    from mcv.rules.schema import parse

    raw = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8"), "yaml")
    spec = raw["sources"]["evidence"]
    for column in ("signature_verified", "document_status"):
        spec["columns"][column] = column
        spec["ignore"].remove(column)
    rules = parse(raw)
    def upload(name, content):
        return {"name": name, "content": base64.b64encode(content.encode()).decode()}

    # ACH hold only requires evidence here because the request explicitly asks for it.
    source = upload("source.csv", "request_id,customer_id,request_change_id,field,requested_value,supporting_document_required\nREQ-1001,CUST-9001,1,ACH_HOLD,Y,1")
    actual = upload("actual.csv", "request_id,customer_id,field,actual_value\nREQ-1001,CUST-9001,ACH_HOLD,Y")
    directory = tmp_path / "register"
    def evidence_result():
        case, = reconcile([source, actual], rules, directory)
        field, = case["fields"]
        assert case["verdict"] == field["verdict"] == "EXCEPTION" and field["status"] == "Match"
        evidence, = field["evidence"]
        assert evidence["rule"] == "request.evidence_required"
        return evidence

    assert "unavailable" in evidence_result()["reason"]
    shutil.copytree(CONFIG.parent / "data" / "simulated", directory)
    (directory / "docs" / "DOC-2001_REQ-1001_settlement_instruction_letter.txt").write_text("changed test content")
    assert evidence_result()["documents"][0]["status"] == "altered"
    # The same document also fails two independent metadata checks.
    register = directory / "evidence_register.csv"
    register.write_text(register.read_text().replace(",Y,ACCEPTED,CUST-9001,", ",N,REJECTED,CUST-9001,"))
    reasons = [f["detail"] for f in reconcile([source, actual], rules, directory)[0]["fields"][0]["findings"]]
    for failure in ("document altered", "signature unverified", "document unaccepted"):
        assert sum(failure in reason for reason in reasons) == 1


def test_invalid_value_explanation_uses_original_rules(workbench_service):
    from mcv.app.batches import BatchReviews, reconcile
    from mcv.app.service import CONFIG
    from mcv.rules.loader import load_strict
    from mcv.rules.schema import parse
    from mcv.store import digest

    raw = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml")
    def csv_file(name, values):
        return {"name": name, "content": base64.b64encode(values.encode()).decode()}

    files = [csv_file("source_request.csv", "request_id,field,requested_value\nR,DELIVERY_METHOD,Mail\nR,Setl Rt,121000248"),
             csv_file("actual_results.csv", "request_id,field,actual_value\nR,DELIVERY_METHOD,99\nR,Setl Rt,121000249")]
    cases = reconcile(files, parse(raw))
    code, routing = cases[0]["fields"]
    assert code["status"] == routing["status"] == "Invalid value"
    assert "decode delivery_codes" in code["rule_applied"] and "actual" in code["reason"]
    assert "aba_routing" in routing["rule_applied"] and "ABA checksum" in routing["reason"]
    original_hash = digest(raw)
    for f in cases[0]["fields"]:
        del f["rule_applied"], f["reason"]
    with workbench_service.store.transaction(write=True) as ledger:
        ledger.append("ruleset_published", "admin", {"hash": original_hash, "raw": raw})
        key = ledger.append("batch_submitted", "maker", {"files": files})
        saved = {"id": key, "cases": cases, "ruleset_hash": original_hash, "requests": 1, "exceptions": 1}
        ledger.append("batch_compared", "checker-service", saved)
        raw["code_tables"]["delivery_codes"]["values"]["99"] = "Courier"
        ledger.append("ruleset_published", "admin", {"hash": digest(raw), "raw": raw})
    result = BatchReviews(workbench_service).review("checker", "checker", key)["comparison"]
    assert "not a recognised code" in result["cases"][0]["fields"][0]["reason"]
    with workbench_service.store.transaction() as ledger:
        assert ledger.events("batch_compared")[-1]["body"] == saved


def test_checker_access_records_success_denial_and_invalid_input(monkeypatch, workbench_service):
    monkeypatch.setenv("DEMO_PASSWORD", "checker-test-pass")
    monkeypatch.setenv("MCV_DATA_DIR", str(workbench_service.store.path.parent))
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        def login(user):
            assert client.post("/api/auth/login", json={"username": user, "password": "checker-test-pass"}).is_success

        login("checker1")
        assert client.get("/api/analytics/checker").status_code == 200
        assert client.get("/api/audit/alerts").status_code == 403
        assert client.post("/api/cases/REQ-1001/decide", json={"note": "private note"}).status_code == 422
        events = client.get("/api/audit").json()["events"]
        accesses = {e["operation"]: e for e in events if e["action"] == "checker_access"}
        assert accesses["checker_analytics"]["status"] == 200
        assert accesses["audit_alerts"]["status"] == 403
        assert accesses["decide_case"]["status"] == 422
        assert accesses["decide_case"]["resource"] == {"request_id": "REQ-1001"}
        assert "private note" not in json.dumps(events)
        cursor = accesses["decide_case"]["seq"]
        older = client.get("/api/audit", params={"before": cursor}).json()["events"]
        assert older and all(e["seq"] < cursor for e in older)
        login("checker2")
        assert all(e["actor"] != "NAC905" for e in client.get("/api/audit").json()["events"])
        login("admin1")
        assert any(e.get("operation") == "decide_case" for e in client.get("/api/audit").json()["events"])
        assert client.get("/api/verify").json()["ok"]


def test_major_updates_on_all_three_desks(monkeypatch, workbench_service):
    monkeypatch.setenv("DEMO_PASSWORD", "test-updates-password")
    monkeypatch.setenv("MCV_DATA_DIR", str(workbench_service.store.path.parent))
    checker = Actor("checker1", "NAC905", "operator")
    admin = Actor("admin2", "NAC951", "admin")
    raw = {"fields": {"settlement_routing": {"aliases": ["Routing letter"]}}}
    proposal = workbench_service.propose(checker, json.dumps(raw), "json")
    workbench_service.approve_proposal(admin, proposal["proposal_id"])
    with TestClient(create_app(service_factory=lambda: workbench_service)) as client:
        for user, role, page in (("maker1", "maker", "intake"), ("checker1", "checker", "review"),
                                 ("admin2", "admin", "approvals")):
            assert client.post("/api/auth/login", json={"username": user, "password": "test-updates-password"}).is_success
            assert 'id="updates"' in client.get(f"/workspace/{role}/{page}").text
            feed = client.get("/api/updates").json()["updates"]
            assert "Alias added: Routing letter" in feed[0]["message"]
            assert "Alias removed: ABA" in feed[0]["message"]
            assert feed[1]["message"].startswith("Rule proposed")
            assert all("sign_in" not in e["message"] for e in feed)
            assert ("proposal_id" in feed[0]) == (role == "admin")
