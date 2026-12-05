"""Admin rules page: only Admins edit rules; demo set 1 (JSON) and set 2 (YAML) load and replay."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mcv.api.main import create_app
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ASSETS = Path(__file__).resolve().parents[2] / "src" / "mcv" / "api" / "assets"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SESSION_SECRET", "r" * 40)
    monkeypatch.setenv("DEMO_PASSWORD", "rules-editor-demo")
    with TestClient(create_app()) as client:
        yield client


def login(client, name, workspace):
    body = {"workspace": workspace, "username": name, "password": "rules-editor-demo"}
    assert client.post("/api/auth/login", json=body).status_code == 200


def test_demo_sets_are_valid_and_differ_only_in_zero_pad():
    one = load_strict((ASSETS / "rules-set-1.json").read_text(), "json")
    two = load_strict((ASSETS / "rules-set-2.yaml").read_text(), "yaml")
    parse(one), parse(two)
    assert {"zero_pad": "9"} in one["fields"]["settlement_routing"]["normalise"]
    assert two["fields"]["settlement_routing"]["normalise"] == ["trim", "digits_only"]
    one["fields"]["settlement_routing"]["normalise"] = ["trim", "digits_only"]
    one["ruleset_version"] = two["ruleset_version"]
    assert one == two


def test_demo_sets_are_served(client):
    assert client.get("/assets/rules-set-1.json").json()["schema_version"] == "1"
    assert "zero_pad" not in client.get("/assets/rules-set-2.yaml").text.split("settlement_routing:")[1].split("match_key")[0]


def test_only_admins_preview_or_propose_rules(client):
    yaml_text = (ASSETS / "rules-set-2.yaml").read_text()
    login(client, "checker1", "checker")
    assert client.post("/api/rules/preview", json={"text": yaml_text, "kind": "yaml"}).status_code == 403
    assert client.post("/api/proposals", json={"text": yaml_text, "kind": "yaml"}).status_code == 403
    assert client.get("/workspace/admin/ruleset").status_code == 403

    login(client, "admin1", "admin")
    assert client.get("/workspace/admin/ruleset").status_code == 200
    preview = client.post("/api/rules/preview", json={"text": yaml_text, "kind": "yaml"})
    assert preview.status_code == 200
    assert preview.json()["rules"]["ruleset_version"] == "2026-12-06.2"
    refused = client.post("/api/rules/preview", json={"text": '{"schema_version": "1", "shout": "x"}', "kind": "json"})
    assert refused.status_code in (400, 422)


def test_set_two_needs_an_independent_admin_and_flips_req_1001(client):
    login(client, "admin1", "admin")
    active = client.get("/api/rules/active").json()
    yaml_text = (ASSETS / "rules-set-2.yaml").read_text()
    proposed = client.post("/api/proposals", json={"text": yaml_text, "kind": "yaml", "base_hash": active["hash"]}).json()
    assert proposed["status"] == "UNAPPROVED RULESET"
    impact = client.get(f"/api/proposals/{proposed['proposal_id']}").json()
    flips = {d["request_id"]: (d["before"], d["after"]) for d in impact["diff"]}
    assert flips["REQ-1001"] == ("PASS", "EXCEPTION")
    assert client.post(f"/api/proposals/{proposed['proposal_id']}/approve").status_code == 403

    login(client, "admin2", "admin")
    assert client.post(f"/api/proposals/{proposed['proposal_id']}/approve").json()["status"] == "published"
    assert client.get("/api/rules/active").json()["rules"]["ruleset_version"] == "2026-12-06.2"
