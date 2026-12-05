"""Five demo Makers, each with a SIMULATED customer request they fill in on the details form."""

import base64
import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from mcv.api.main import create_app
from mcv.api.pages import MAKER_REQUESTS
from mcv.app.accounts import load_users, workspace_for
from mcv.app.authz import Actor
from mcv.app.batches import reconcile
from mcv.app.service import CONFIG, Unavailable
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

MAKERS = ["maker1", "maker2", "maker3", "maker4", "maker5"]


def _csv(headers, rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerows([headers, *rows])
    return {"name": "x.csv", "content": base64.b64encode(out.getvalue().encode()).decode()}


def _files(req, entries):
    """Mirror of detailCsvs() in assets/batch.js."""
    request_rows = [[i + 1, req["request_id"], req["customer_id"], f["section_name"], f["field_code"], f["field_label"], "UPDATE",
                     f["current_value"], f["requested_value"], f["data_type"], 1, 0, f["supporting_document_required"], i + 1]
                    for i, f in enumerate(req["fields"])]
    entered = [(f, v) for f, v in zip(req["fields"], entries) if v != ""]
    result_rows = [[i + 1, req["request_id"], req["customer_id"], "2026-12-06T00:00:00Z", "CHANGE", f["log_column"], f["current_value"], v]
                   for i, (f, v) in enumerate(entered)]
    return [
        _csv(["request_change_id", "request_id", "customer_id", "section_name", "field_code", "field_label", "change_action",
              "current_value", "requested_value", "data_type", "is_required", "secondary_approval_required",
              "supporting_document_required", "sequence_number"], request_rows),
        _csv(["audit_event_id", "request_id", "company_id", "event_timestamp", "action_type", "updated column", "old_value", "new_value"],
             result_rows),
    ]


@pytest.fixture(scope="module")
def assigned():
    data = json.loads(MAKER_REQUESTS.read_text(encoding="utf-8"))
    assert data["label"] == "SIMULATED"
    return data["makers"]


def test_five_makers_have_maker_desks_and_distinct_staff_ids():
    users = {u["username"]: u for u in load_users()}
    for name in MAKERS:
        assert workspace_for(Actor(name, users[name]["staff_id"], users[name]["role"])) == "maker"
    assert len({users[name]["staff_id"] for name in MAKERS}) == 5


def test_prefilled_entries_match_only_for_maker2_and_maker4(assigned):
    ruleset = parse(load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml"))
    outcome = {}
    for name in MAKERS:
        req = assigned[name]
        [case] = reconcile(_files(req, [f["entered_value"] for f in req["fields"]]), ruleset, CONFIG.parent / "data" / "simulated")
        outcome[name] = (case["matches"], sorted(f["status"] for f in case["fields"] if f["status"] != "Match"))
    assert outcome == {
        "maker1": (False, ["Value differs"]),
        "maker2": (True, []),
        "maker3": (False, ["Missing result"]),
        "maker4": (True, []),
        "maker5": (False, ["Value differs"]),
    }


def test_correcting_an_entry_clears_the_exception(assigned):
    ruleset = parse(load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml"))
    req = assigned["maker1"]
    files = _files(req, [f["requested_value"] for f in req["fields"]])
    [case] = reconcile(files, ruleset, CONFIG.parent / "data" / "simulated")
    assert case["matches"]
    [unverified] = reconcile(files, ruleset)
    assert not unverified["matches"]


def test_maker_request_endpoint_returns_only_the_signed_in_makers_request(tmp_path, monkeypatch, assigned):
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "maker-form-demo")

    def pending():
        raise Unavailable("Pending")

    with TestClient(create_app(service_factory=pending)) as client:
        assert client.get("/api/maker/request").status_code == 401
        for name in ("maker2", "maker4"):
            login = {"workspace": "maker", "username": name, "password": "maker-form-demo"}
            assert client.post("/api/auth/login", json=login).status_code == 200
            body = client.get("/api/maker/request").json()
            assert body["label"] == "SIMULATED"
            assert body["request_id"] == assigned[name]["request_id"]
        assert client.post("/api/auth/login", json={"workspace": "checker", "username": "checker1",
                                                    "password": "maker-form-demo"}).status_code == 200
        assert client.get("/api/maker/request").status_code == 403
