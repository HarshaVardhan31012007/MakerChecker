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
        assert "SIMULATED" in html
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

