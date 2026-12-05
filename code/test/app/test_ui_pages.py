import json
from fastapi.testclient import TestClient
import pytest

from mcv.api.main import create_app
from mcv.app.service import Ports, Refused, Service, Unavailable
from mcv.store import IntegrityError, Store, digest


@pytest.fixture
def live_service(tmp_path, test_audit_key):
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
                "verdict": "EXCEPTION" if rules.get("strict") else "PASS",
                "required_checkers": 1,
                "summary": {"requested": 1, "matched": 0 if rules.get("strict") else 1, "exceptions": 1 if rules.get("strict") else 0, "unrequested": 0, "documents": 0},
                "fields": [
                    {
                        "field": "settlement_routing",
                        "result": "EXCEPTION" if rules.get("strict") else "PASS",
                        "findings": [{"code": "FORMAT", "reason": "bad"}] if rules.get("strict") else [],
                    }
                ],
                "case_findings": [],
            }

    def authorize(actor, action, obj):
        admin_only = {"baseline_import", "approve_proposal", "reject_proposal", "revert", "issue_agent_token", "revoke_agent_token"}
        if action in admin_only and actor.role != "admin":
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
        "test-core",
        lambda old, new: ("STRICTER" if new.get("strict") else "LOOSER", []),
    )
    return Service(Store(tmp_path / "ui-test.sqlite3", test_audit_key), ports, source)


def test_landing_has_role_sign_ins_and_preview_works():
    def pending():
        raise Unavailable("Pending")

    app = create_app(service_factory=pending)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Maker–Checker" in page.text
        assert "SIMULATED" not in page.text
        assert all(f'href="/signin/{role}"' in page.text for role in ("maker", "checker", "admin"))
        assert "https://" not in page.text
        assert "http://" not in page.text

        state = client.get("/api/state").json()
        assert state["service_available"] is False
        assert state["actor"] is None

        preview = client.get("/api/preview")
        assert preview.status_code == 200
        results = preview.json()["results"]
        assert len(results) == 5
        assert results[0]["customer_id_masked"].startswith("••••••")

        unauth = client.get("/api/cases")
        assert unauth.status_code == 401


def test_failed_verification_reaches_admin_independently_of_ledger(monkeypatch, live_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    monkeypatch.setenv("MCV_DATA_DIR", str(live_service.store.path.parent))

    def broken_verification(actor):
        raise IntegrityError("Audit verification failed at entry 7")

    app = create_app(service_factory=lambda: live_service)
    with TestClient(app) as client:
        def login(user):
            assert client.post("/api/auth/login", json={"username": user, "password": "demo-secret-123"}).is_success

        login("maker1")
        assert client.get("/api/verify").is_success
        monkeypatch.setattr(live_service, "verify", broken_verification)
        failed = client.get("/api/verify")
        assert failed.status_code == 500
        assert "reported to Admin" in failed.json()["detail"]
        assert client.get("/api/audit/alerts").status_code == 403
        login("checker1")
        assert client.get("/api/audit/alerts").status_code == 403
        login("admin1")
        app.state.service = None
        alerts = client.get("/api/audit/alerts").json()["alerts"]
        assert len(alerts) == 1
        assert alerts[0]["reason"] == "Audit verification failed at entry 7"
        assert alerts[0]["staff"] == "NAC800"
        assert alerts[0]["at"]


def test_auth_cookie_and_tamper_rejection(monkeypatch, live_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    app = create_app(service_factory=lambda: live_service)
    with TestClient(app) as client:
        bad = client.post("/api/auth/login", json={"username": "checker1", "password": "wrong"})
        assert bad.status_code == 401

        ok = client.post("/api/auth/login", json={"username": "checker1", "password": "demo-secret-123"})
        assert ok.status_code == 200
        assert ok.json()["actor"] == {"user": "checker1", "staff_id": "NAC905", "role": "operator"}
        assert "mcv_session" in client.cookies

        state = client.get("/api/state").json()
        assert state["actor"]["user"] == "checker1"

        # Clear the host-scoped cookie before sending a modified signature.
        body, signature = client.cookies["mcv_session"].split(".", 1)
        replacement = "A" if signature[0] != "A" else "B"
        client.cookies.clear()
        client.cookies.set("mcv_session", f"{body}.{replacement}{signature[1:]}", path="/")
        assert client.get("/api/cases").status_code == 401


def test_live_maker_checker_and_alias_flow(monkeypatch, live_service):
    monkeypatch.setenv("SESSION_SECRET", "S" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    app = create_app(service_factory=lambda: live_service)

    # Seed an active baseline ruleset via service so operator workflow can run
    from mcv.app.authz import Actor
    admin1 = Actor("admin1", "NAC950", "admin")
    admin2 = Actor("admin2", "NAC951", "admin")
    admin3 = Actor("admin3", "NAC952", "admin")
    pid = live_service.import_baseline(admin1, json.dumps({"strict": False, "fields": {"settlement_routing": {"aliases": ["ABA"]}}}), "json")
    assert live_service.approve_proposal(admin2, pid)["status"] == "awaiting_second_reviewer"
    assert live_service.approve_proposal(admin3, pid)["status"] == "published"

    with TestClient(app) as client:
        # Maker signs in, runs validation, submits REQ-1001
        assert client.post("/api/auth/login", json={"username": "maker1", "password": "demo-secret-123"}).status_code == 200
        run_res = client.post("/api/cases/run-all")
        assert run_res.status_code == 200

        cases = client.get("/api/cases").json()["cases"]
        assert len(cases) == 1
        assert cases[0]["customer_id_masked"] == "••••••9001"

        sub_res = client.post("/api/cases/REQ-1001/submit", json={"submission_id": "sub-ui-1"})
        assert sub_res.status_code == 200
        case = sub_res.json()

        # Maker cannot self-approve (separation of duty -> 403)
        self_dec = client.post(
            "/api/cases/REQ-1001/decide",
            json={"run_id": case["run_id"], "result_hash": case["result_hash"], "choice": "Approve", "note": "self"},
        )
        assert self_dec.status_code == 403

        # Independent Checker signs in and approves
        assert client.post("/api/auth/login", json={"username": "checker1", "password": "demo-secret-123"}).status_code == 200
        dec = client.post(
            "/api/cases/REQ-1001/decide",
            json={"run_id": case["run_id"], "result_hash": case["result_hash"], "choice": "Approve", "note": "verified"},
        )
        assert dec.status_code == 200
        assert dec.json()["status"] == "Approved"

        # CSV export & ledger verify
        csv_res = client.get("/api/export.csv")
        assert csv_res.status_code == 200
        assert "REQ-1001,PASS,Approved,1,1" in csv_res.text

        assert client.get("/api/verify").status_code == 200

        inbox = client.get("/api/rules/inbox")
        assert inbox.status_code == 200
        assert "schema_version" in inbox.json()["text"]

        analytics = client.get("/api/analytics")
        assert analytics.status_code == 200
        assert set(analytics.json().keys()) == {"maker", "checker"}

        # Alias suggestion in preview/live
        sug = client.post("/api/aliases/suggest", json={"label": "Settlement Rtg"})
        assert sug.status_code == 200
        assert sug.json()["recommended_field"] == "settlement_routing"

        # Admin issues and revokes agent token
        assert client.post("/api/auth/login", json={"username": "admin1", "password": "demo-secret-123"}).status_code == 200
        tok = client.post("/api/tokens", json={"minutes": 30})
        assert tok.status_code == 200
        token_id = tok.json()["token_id"]
        rev = client.delete(f"/api/tokens/{token_id}")
        assert rev.status_code == 200
