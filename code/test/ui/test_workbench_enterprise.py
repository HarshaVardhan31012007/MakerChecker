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
        assert any("REQ-1001" in u["message"] for u in client.get("/api/updates").json()["updates"])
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
        assert "exceptions" not in r.json()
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
            assert not ledger.events("batch_compared")
        assert client.post(f"{base}/{key}/decision", json={"status": "Approved"}).status_code == 403
        with pytest.raises(PermissionError):
            BatchReviews(workbench_service).review("NAC800", "checker", key)

        def wide(id_, result):
            return {"submission_id": id_, "files": [
                upload("source_request",'request_id,city,code\nR1,"Pune, IN",001'),
                upload("actual_results",result)]}
        clean = wide("ok", 'request_id,code,city\nR1,001,"Pune, IN"')
        clean_key = client.post(base, json=clean).json()["id"]
        duplicate = wide("duplicate", 'request_id,code,city\nR1,001,"Pune, IN"\nR1,001,"Pune, IN"')
        duplicate_key = client.post(base, json=duplicate).json()["id"]
        assert client.post(base, json={**duplicate,"submission_id":"ok"}).status_code == 400
        bad = wide("bad", "request_id,code,city\nR1,001")
        assert client.post(base, json=bad).status_code == 400
        assert len(client.get(base).json()) == 3
        login("checker1", "checker")
        assert "comparison" not in client.get(f"{base}/{key}").json()
        assert client.post(f"{base}/{clean_key}/decision", json={"status":"Approved"}).status_code == 400
        result = client.post(f"{base}/{key}/compare").json()
        assert (result["requests"], result["exceptions"]) == (4, 3)
        assert [row["fields"][0]["status"] for row in result["cases"]] == ["Match", "Value differs", "Missing result", "Unrequested result"]
        assert client.post(f"{base}/{key}/compare").json() == result
        assert client.get(f"{base}/{key}").json()["compared_by"] == "NAC905"
        assert client.post(f"{base}/{duplicate_key}/compare").json()["exceptions"] == 1
        assert client.post(f"{base}/{clean_key}/compare").json()["exceptions"] == 0
        assert client.post(base, json=clean).status_code == 403
        assert client.post(f"{base}/{key}/decision", json={"status":"Approved"}).status_code == 400
        assert client.post(f"{base}/{key}/decision", json={"status":"Needs correction","note":"Review R2–R4"}).is_success
        assert client.post(f"{base}/{clean_key}/decision", json={"status":"Approved"}).is_success
        login("maker1", "maker")
        assert client.get(f"{base}/{key}").json()["status"] == "Needs correction"
        assert client.get(f"{base}/{clean_key}").json()["status"] == "Approved"
        assert "comparison" not in client.get(f"{base}/{key}").json()
        assert all("exceptions" not in batch for batch in client.get(base).json())
