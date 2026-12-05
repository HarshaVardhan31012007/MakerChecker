"""Exercise the checked-in Core and adapters through real app authorization and persistence."""

from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import os
import base64
import json
from pathlib import Path
import secrets
from shutil import copyfile

import pytest
from fastapi.testclient import TestClient

from mcv.api.main import create_app, readiness
from mcv.app import batch_replay
from mcv.app.batches import BatchReviews
from mcv.app.accounts import sign_in
from mcv.app.cases import unknown_audit_labels
from mcv.app.intake import read_snapshot
from mcv.app.service import Agent, CONFIG, ROOT, Refused, ValidationIncomplete, from_checkout
from mcv.cli import build_parser
from mcv.core.engine import validate
from mcv.rules.lifecycle import active_ruleset
from mcv.rules.schema import parse


def prepare_demo_input(directory):
    directory.mkdir()
    source = ROOT / "docs" / "Data and FAQs"
    for name in ("source-request.md", "actual-changes-done.md", "expected-results.md"):
        copyfile(source / name, directory / name)


def exercise_live_alias():
    service = from_checkout()
    assert readiness(service)["status"] == "baseline_pending"
    password = os.environ["DEMO_PASSWORD"]
    author, reviewer, baseline_reviewer = [sign_in(name, password) for name in ("admin1", "admin2", "admin3")]
    baseline = service.import_baseline(author, (CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"))
    assert service.approve_proposal(reviewer, baseline)["status"] == "awaiting_second_reviewer"
    assert service.approve_proposal(baseline_reviewer, baseline)["status"] == "published"
    assert readiness(service) == {"status": "ok", "ready": True}
    initial_results = service.run_all(author)["results"]
    initial = {row["request_id"]: row["verdict"] for row in initial_results}
    assert initial == {"REQ-1001": "PASS", **{f"REQ-{i}": "EXCEPTION" for i in range(1002, 1006)}}
    assert initial_results[0]["summary"]["documents"] == 1
    assert "UNVERIFIED: document files not checked" not in initial_results[0]["labels"]

    audit = service.input_dir / "actual-changes-done.md"
    original = audit.read_text(encoding="utf-8-sig")
    modified = original.replace("| Setl Rt |", "| Settlement Rtg |", 1)
    assert modified != original
    audit.write_text(modified, encoding="utf-8")
    before = service.run_all(author)
    first_case = before["results"][0]
    assert first_case["verdict"] == "EXCEPTION"
    assert any(finding["code"] == "UNKNOWN_FIELD" for field in first_case["fields"] for finding in field["findings"])

    suggestions = service.suggest_case_aliases(author, "REQ-1001")
    (suggested,) = suggestions["suggestions"]
    assert suggestions["run_id"] == before["run_id"]
    assert suggested["finding_label"] == "Settlement Rtg"
    assert suggested["audit_sources"] == ["audit_event_id 1"]
    assert "raw" not in suggested and "actual" not in suggested
    assert suggested["recommended_field"] == "settlement_routing"

    def propose(selection, label=suggested["finding_label"], actor=author):
        return service.propose_case_alias(actor, "REQ-1001", label, suggested["recommended_field"],
                                          selection["run_id"], selection["result_hash"])

    with pytest.raises(Refused):
        service.suggest_case_aliases(Agent("not-a-live-token"), "REQ-1001")
    with pytest.raises(ValueError, match="unmapped audit label"):
        propose(suggestions, "Settlement Rate")
    with pytest.raises(ValueError, match="superseded"):
        propose({**suggestions, "result_hash": "wrong-fingerprint"})
    original_audit_bytes = audit.read_bytes()
    try:
        audit.write_bytes(original_audit_bytes + b"\n")
        with pytest.raises(ValueError, match="Source files changed"):
            propose(suggestions)
    finally:
        audit.write_bytes(original_audit_bytes)
    service.run_all(author)
    with pytest.raises(ValueError, match="superseded"):
        propose(suggestions)
    current = service.suggest_case_aliases(author, "REQ-1001")

    assert not any(p["status"] == "pending" for p in service.list_proposals(reviewer))
    proposal = propose(current)
    assert proposal["status"] == "UNAPPROVED RULESET"
    replay = service.replay_proposal(reviewer, proposal["proposal_id"])
    assert replay["alias_suggestion"]["case_origin"] == {
        "request_id": "REQ-1001", "run_id": current["run_id"], "result_hash": current["result_hash"],
        "finding_label": "Settlement Rtg", "audit_sources": ["audit_event_id 1"],
    }
    assert [(row["request_id"], row["before"], row["after"]) for row in replay["diff"]] == [
        ("REQ-1001", "EXCEPTION", "PASS"),
    ]
    assert service.run_all(author)["results"] == before["results"]
    try:
        service.approve_proposal(author, proposal["proposal_id"])
    except Refused:
        pass
    else:
        raise AssertionError("The proposal author could approve their own alias")
    assert service.approve_proposal(reviewer, proposal["proposal_id"])["status"] == "published"

    after = service.run_all(author)
    assert {row["request_id"]: row["verdict"] for row in after["results"]} == initial
    assert service.suggest_case_aliases(author, "REQ-1001")["suggestions"] == []
    assert service.suggest_alias(author, "Settlement Rtg", "change_log")["status"] == "already_mapped"
    assert service.suggest_alias(author, "Settlement Rtg", "request")["status"] == "suggested"
    with service.store.transaction() as ledger:
        ruleset = active_ruleset(ledger)["raw"]
    snapshot = service._capture()
    inputs, _ = read_snapshot(snapshot, ruleset["sources"], service.ports.load_inputs)
    # Core itself must reject the new alias when the same spelling appears on the request side.
    rows = (replace(inputs.requests[0], field_label="Settlement Rtg", field_code="Settlement Rtg"), *inputs.requests[1:])
    wrong_source = validate(replace(inputs, requests=rows), parse(ruleset))[0]
    assert any(finding["code"] == "UNKNOWN_FIELD" for field in wrong_source["fields"] for finding in field["findings"])
    for item in inputs.evidence:
        snapshot.pop(item.document_ref, None)
    no_files, _ = read_snapshot(snapshot, ruleset["sources"], service.ports.load_inputs)
    missing_evidence = validate(no_files, parse(ruleset))[0]
    assert any(finding["code"] == "EVIDENCE_MISSING" for field in missing_evidence["fields"]
               for finding in field["findings"])
    return {"health": readiness(service), "proposal_id": proposal["proposal_id"],
            "before": first_case["verdict"], "after": after["results"][0]["verdict"],
            "self_approval_refused": True, "verdicts": initial, "audit": service.verify(reviewer)}


@pytest.fixture
def live_environment(tmp_path, monkeypatch):
    data = tmp_path / "inputs"
    prepare_demo_input(data)
    monkeypatch.setenv("MCV_INPUT_DIR", str(data))
    monkeypatch.setenv("MCV_EVIDENCE_DIR", str(ROOT / "code" / "data" / "simulated"))
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("DEMO_PASSWORD", secrets.token_urlsafe(32))
    monkeypatch.setenv("AUDIT_HMAC_KEY", secrets.token_hex(32))
    # These tests walk the manual two-reviewer baseline flow from a fresh start, so switch off the
    # first-start import of the recorded baseline (covered in test_baseline_first_start.py).
    from mcv.app.service import Service
    monkeypatch.setattr(Service, "import_baseline_at_first_start", lambda self: None)


def test_live_core_and_approved_scoped_alias(live_environment):
    assert exercise_live_alias()["after"] == "PASS"


def test_individual_sign_in_and_permissions_for_each_desk(live_environment, monkeypatch, tmp_path):
    from mcv.app import provision
    from mcv import cli

    people = {name: secrets.token_urlsafe(24) for name in ("maker1", "checker1", "admin1", "admin2", "admin3")}
    answers = iter(p for password in people.values() for p in (password, password))
    monkeypatch.setattr(provision, "getpass", lambda _: next(answers))
    credentials = tmp_path / "accounts.json"
    provision.main(["--output", str(credentials), *people])
    monkeypatch.setenv("MCV_WEB_PASSWORDS_FILE", str(credentials))
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    desks = {"maker": ("maker1", "intake"), "checker": ("checker1", "review"), "admin": ("admin1", "approvals")}

    with TestClient(create_app()) as client:
        def login(username, desk, password=None):
            return client.post("/api/auth/login", json={"username": username, "workspace": desk,
                                                        "password": people[username] if password is None else password})

        assert client.get("/api/cases").status_code == 401
        for desk, (name, page) in desks.items():
            assert login(name, desk, os.environ["DEMO_PASSWORD"]).status_code == 401
            for other in desks.keys() - {desk}:
                assert login(name, other).status_code == 401
            assert login(name, desk).status_code == 200
            assert client.get(f"/workspace/{desk}/{page}").status_code == 200
            for other in desks.keys() - {desk}:
                assert client.get(f"/workspace/{other}/{desks[other][1]}").status_code == 403

        baseline = client.post("/api/proposals/baseline", json={"use_inbox": True}).json()["proposal_id"]
        for name in ("admin2", "admin3"):
            assert login(name, "admin").status_code == 200
            assert client.post(f"/api/proposals/{baseline}/approve").status_code == 200
        submit = "/api/cases/REQ-1001/submit"
        assert client.post(submit, json={"submission_id": "from-admin"}).status_code == 403
        assert login("maker1", "maker").status_code == 200
        submitted = client.post(submit, json={"submission_id": "from-maker"}).json()
        decision = {"run_id": submitted["run_id"], "result_hash": submitted["result_hash"], "choice": "Approve"}
        decide = "/api/cases/REQ-1001/decide"
        assert client.post(decide, json=decision).status_code == 403
        assert login("checker1", "checker").status_code == 200
        assert client.post(submit, json={"submission_id": "from-checker"}).status_code == 403
        assert client.post(f"/api/proposals/{baseline}/approve").status_code == 403
        assert client.post(decide, json=decision).json()["status"] == "Approved"

    monkeypatch.setattr(cli, "getpass", lambda _: os.environ["DEMO_PASSWORD"])
    with pytest.raises(SystemExit) as failed:
        cli.main(["--user", "admin1", "list-cases"])
    assert failed.value.code == 2
    monkeypatch.setattr(cli, "getpass", lambda _: people["maker1"])
    cli.main(["--user", "maker1", "maker-analytics"])
    with pytest.raises(SystemExit) as forbidden:
        cli.main(["--user", "maker1", "checker-analytics"])
    assert forbidden.value.code == 2


def test_sessions_restart_signout_password_rotation_and_disabling(live_environment, monkeypatch, tmp_path):
    from mcv.app.accounts import hash_password
    from mcv.api.pages import SESSION_COOKIE

    credentials = tmp_path / "individual.json"
    password = secrets.token_urlsafe(24)
    def change(value):
        credentials.write_text(json.dumps({"admin1": hash_password(value)} if value else {}), encoding="utf-8")

    change(password)
    monkeypatch.setenv("MCV_WEB_PASSWORDS_FILE", str(credentials))
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    def login(client, value):
        assert client.post("/api/auth/login", json={"username": "admin1", "password": value}).status_code == 200
        return client.cookies[SESSION_COOKIE]

    with TestClient(create_app()) as first:
        original = login(first, password)
    with TestClient(create_app()) as client:
        client.cookies.set(SESSION_COOKIE, original, domain="testserver.local", path="/")
        assert client.get("/api/proposals").status_code == 200
        assert client.post("/api/auth/logout").status_code == 200
        client.cookies.set(SESSION_COOKIE, original, domain="testserver.local", path="/")
        assert client.get("/api/proposals").status_code == 401
        login(client, password)
        new_password = secrets.token_urlsafe(24)
        change(new_password)
        assert client.get("/api/proposals").status_code == 401
        login(client, new_password)
        change(None)
        assert client.get("/api/proposals").status_code == 401


def test_session_expires_after_eight_hours(live_environment, monkeypatch):
    from types import SimpleNamespace
    from mcv.api import access

    now = 1_800_000_000
    monkeypatch.setattr(access, "time", SimpleNamespace(time=lambda: now))
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    with TestClient(create_app()) as client:
        assert client.post("/api/auth/login", json={"username": "checker1", "workspace": "checker",
                           "password": os.environ["DEMO_PASSWORD"]}).status_code == 200
        now += 8 * 3600 - 1
        assert client.get("/api/proposals").status_code == 200
        now += 1
        assert client.get("/api/proposals").status_code == 401


def replay_service(rules=None):
    service = from_checkout()
    admins = [sign_in(name, os.environ["DEMO_PASSWORD"]) for name in ("admin1", "admin2", "admin3")]
    baseline = service.import_baseline(admins[0], rules or (CONFIG / "ruleset.yaml").read_text("utf-8-sig"))
    for admin in admins[1:]:
        service.approve_proposal(admin, baseline)
    return service, admins[0]


def replay_batch(service, name, rows):
    def upload(side, lines):
        content = "\n".join(lines).encode()
        return {"name": side+".csv", "purpose": side, "content": base64.b64encode(content).decode()}
    files = [upload("source_request", ["request_id,field,requested_value"] + [f"{rid},{fld},{a}" for rid,fld,_,a,_ in rows]),
             upload("actual_results", ["request_id,field,actual_value"] + [f"{rid},{fld},{b}" for rid,_,fld,_,b in rows])]
    return BatchReviews(service).submit("NAC800", name, files)


def test_batch_alias_replay_gate_and_publication(live_environment, monkeypatch):
    service, admin = replay_service()
    rows = [(str(i), "ACH Hold", "ACH Holdd", "Y", "Y" if i else "N") for i in range(10)]
    original = replay_batch(service, "ten", rows)
    replay_batch(service, "duplicate observations", rows)
    batch_replay.refresh(service)
    rule, = batch_replay.latest(service)["candidates"]
    assert (rule["resolved"], rule["relevant"], rule["regressions"], rule["status"]) == (9, 10, 0, "Withheld")
    assert not any(p["status"] == "pending" for p in service.list_proposals(admin))
    replay_batch(service, "one more", [("10", "ACH Hold", "ACH Holdd", "N", "N")])
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: batch_replay.refresh(service), range(2)))
    pending, = [p for p in service.list_proposals(admin) if p["status"] == "pending"]
    pid = pending["proposal_id"]
    assert pending["review_group"] == "pending" and pending["title"] == "Map “ACH Holdd” to ach_hold in actual results"
    replay = service.replay_proposal(admin, pid)["batch_replay"]
    assert replay["ranking"]["selected_field"] == "ach_hold"
    assert replay["ranking"]["candidates"][0]["score"] >= 0.38
    assert (replay["resolved"], replay["relevant"], replay["cases"], replay["regressions"]) == (10, 11, 21, 0)
    assert any(f["finding"] == "Still an exception" and f["request_id"] == "0" for f in replay["findings"])
    assert any("Alias proposed" in e["message"] for e in service.updates(admin, "admin"))
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    with TestClient(create_app()) as client:
        def login(user, role):
            assert client.post("/api/auth/login", json={"username":user,"workspace":role,"password":os.environ["DEMO_PASSWORD"]}).is_success
        login("maker1", "maker")
        assert client.get("/api/batch-replay").status_code == 403
        login("checker1","checker")
        assert client.get("/api/batch-replay").json()["candidates"][0]["proposal_id"] == pid
        assert client.post("/api/proposals/"+pid+"/approve").status_code == 403
        login("admin1","admin")
        assert client.post("/api/proposals/"+pid+"/approve").json()["status"] == "published"
    assert replay_batch(service, "after publication", [("new", "ACH Hold", "ACH Holdd", "Y", "Y")])["status"] == "Approved"
    view = BatchReviews(service).review("checker", "checker", original["id"])
    assert all(c["verdict"] == "EXCEPTION" for c in view["comparison"]["cases"])


@pytest.mark.parametrize("spelling", ["ACH Holdd", "ach hold"])
def test_batch_replay_detects_regression_and_blocks_stale_approval(live_environment, spelling):
    service, admin = replay_service()
    rows = [(str(i), "ACH Hold", spelling, "Y", "Y") for i in range(3)]
    replay_batch(service,"good",rows)
    batch_replay.refresh(service)
    pending, = [p for p in service.list_proposals(admin) if p["status"] == "pending"]
    # This spelling also has an independent meaning in an older style of file.
    replay_batch(service,"control",[("control", spelling, spelling, "Y", "Y")])
    assert next(p for p in service.list_proposals(admin) if p["proposal_id"] == pending["proposal_id"])["review_group"] == "stale"
    with pytest.raises(ValueError, match="automatic replay"):
        service.approve_proposal(admin,pending["proposal_id"])
    batch_replay.refresh(service)
    rule, = batch_replay.latest(service)["candidates"]
    assert (rule["resolved"], rule["relevant"], rule["regressions"], rule["status"]) == (3,3,1,"Withheld")
    assert service.replay_proposal(admin,pending["proposal_id"])["status"] == "rule_superseded"
    assert not any(p["status"] == "pending" for p in service.list_proposals(admin))


def test_replay_reviews_seeded_findings_and_keeps_missing_evidence(live_environment):
    service, admin = replay_service()
    files = []
    for purpose in ("source_request", "actual_results"):
        name = purpose + ".csv"
        content = (ROOT / "code" / "src" / "mcv" / "api" / "assets" / name).read_bytes()
        files.append({"name": name, "purpose": purpose, "content": base64.b64encode(content).decode()})
    BatchReviews(service).submit("maker", "seeds", files)
    batch_replay.refresh(service)
    report = batch_replay.latest(service)
    assert (report["cases"], report["exceptions"]) == (5, 4)
    assert {"Missing or invalid evidence","Missing result","Unrequested result","Value differs"} <= report["reasons"].keys()
    assert not report["candidates"]
    assert not any(p["status"] == "pending" for p in service.list_proposals(admin))


def test_batch_replay_numeric_rule_and_persistent_rejection(live_environment):
    rules = (CONFIG / "ruleset.yaml").read_text("utf-8-sig").replace("compare: exact\n\n  ach_hold:",
        "compare: exact\n\n  branch_id:\n    aliases: [Branch]\n    normalise: []\n    compare: exact\n    format: {length: 4}\n\n  ach_hold:")
    service, admin = replay_service(rules)
    rows = [(str(i),"Branch","Branch","0012","12") for i in range(3)]
    replay_batch(service,"first",rows[:1])
    batch_replay.refresh(service)
    assert batch_replay.latest(service)["candidates"][0]["status"] == "Withheld"
    replay_batch(service,"next",rows[1:])
    batch_replay.refresh(service)
    rule, = batch_replay.latest(service)["candidates"]
    assert rule["kind"] == "Leading zeros" and rule["status"] == "Sent to Admin"
    service.reject_proposal(admin, rule["proposal_id"], "Leading zeros are significant")
    replay_batch(service,"more",[("new","Branch","Branch","0012","12")])
    batch_replay.refresh(service)
    assert batch_replay.latest(service)["candidates"][0]["status"] == "Previously rejected"


def test_role_scoped_analytics_with_real_core(live_environment):
    service = from_checkout()
    password = os.environ["DEMO_PASSWORD"]
    author, admin, second_admin = [sign_in(name, password) for name in ("admin1", "admin2", "admin3")]
    baseline = service.import_baseline(author, (CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"))
    service.approve_proposal(admin, baseline)
    service.approve_proposal(second_admin, baseline)
    maker, requestor, checker = [sign_in(name, password) for name in ("maker1", "requestor101", "checker1")]

    first = service.submit(maker, "REQ-1001", "maker-submission")
    assert service.submit(maker, "REQ-1001", "maker-submission")["run_id"] == first["run_id"]
    second = service.submit(requestor, "REQ-1002", "separate-submission")
    with pytest.raises(KeyError):
        service.submit(requestor, "REQ-9999", "unknown-request")
    with pytest.raises(ValueError, match="submission ID"):
        service.submit(maker, "REQ-1001", "")
    source_dir = service.input_dir
    try:
        service.input_dir = source_dir / "missing"
        with pytest.raises(ValidationIncomplete):
            service.submit(maker, "REQ-1001", "failed-source")
    finally:
        service.input_dir = source_dir

    maker_summary = service.maker_analytics(maker)
    assert maker_summary["submitted_count"] == maker_summary["unique_case_count"] == 1
    assert [item["request_id"] for item in maker_summary["submissions"]] == ["REQ-1001"]
    assert maker_summary["intake_failures_by_reason"] == {"invalid_submission_id": 1, "validation_incomplete": 1}
    assert service.maker_analytics(requestor)["intake_failures_by_reason"] == {"unknown_request": 1}

    queue = service.checker_analytics(checker)
    assert queue["pending_case_count"] == 2
    assert queue["exception_case_count"] == queue["finding_count"] == 1
    assert queue["findings_by_reason"] == [{"reason": "VALUE_MISMATCH", "finding_count": 1,
                                            "request_count": 1, "request_ids": ["REQ-1002"]}]
    assert queue["findings_by_field"][0]["field"] == "settlement_routing"
    assert all(item["validation_age_hours"] >= 0 for item in queue["queue"])
    assert all(row["request_id"] != "REQ-1001" for row in service.checker_analytics(maker)["queue"])
    assert not service.checker_analytics(requestor)["queue"]
    with pytest.raises(Refused):
        service.checker_analytics(admin)
    with pytest.raises(Refused):
        service.maker_analytics(Agent("untrusted"))

    service.decide(checker, "REQ-1002", second["run_id"], second["result_hash"], "Investigate")
    assert [row["request_id"] for row in service.checker_analytics(checker)["queue"]] == ["REQ-1001"]
    assert service.maker_analytics(requestor)["cases_by_status"] == {"Investigate": 1}


def test_combined_workbench_bootstrap_and_live_actions(live_environment, monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    password = os.environ["DEMO_PASSWORD"]

    with TestClient(create_app()) as client:
        def post(path, payload=None):
            response = client.post(path, json=payload) if payload is not None else client.post(path)
            assert response.status_code == 200, response.text
            return response.json()

        def login(username):
            assert post("/api/auth/login", {"username": username, "password": password})["actor"]["user"] == username

        def run():
            return {result["request_id"]: result["verdict"] for result in post("/api/cases/run-all")["results"]}

        root = client.get("/")
        assert root.status_code == 200 and "Maker–Checker" in root.text
        assert client.get("/health").json() == {"status": "baseline_pending", "ready": False}
        assert client.get("/api/cases").status_code == 401
        assert client.get("/api/analytics/maker").status_code == 401
        assert client.get("/api/cases/REQ-1001/aliases").status_code == 401

        login("admin1")
        baseline_id = post("/api/proposals/baseline", {"use_inbox": True})["proposal_id"]
        baseline_approval = f"/api/proposals/{baseline_id}/approve"
        assert client.post(baseline_approval).status_code == 403
        login("admin2")
        assert post(baseline_approval)["status"] == "awaiting_second_reviewer"
        login("admin3")
        assert post(baseline_approval)["status"] == "published"
        assert client.get("/health").json() == {"status": "ok", "ready": True}
        assert client.get("/api/state").json()["health"]["ready"]

        login("maker1")
        expected = run()
        assert expected == {"REQ-1001": "PASS", **{f"REQ-{i}": "EXCEPTION" for i in range(1002, 1006)}}
        case = post("/api/cases/REQ-1001/submit", {"submission_id": "http-smoke-1001"})
        assert client.get("/api/analytics/maker").json()["submitted_count"] == 1
        assert client.get("/api/analytics/checker").status_code == 403
        own_case = client.get("/api/cases/REQ-1001").json()
        assert not own_case["can_decide"] and "expected" not in own_case["result"]["fields"][0]
        decision = {"run_id": case["run_id"], "result_hash": case["result_hash"], "choice": "Approve", "note": "Checked the approved request"}
        assert client.post("/api/cases/REQ-1001/decide", json=decision).status_code == 403
        login("checker1")
        assert client.get("/api/analytics/checker").json()["queue"][0]["request_id"] == "REQ-1001"
        opened = client.get("/api/cases/REQ-1001").json()
        assert opened["can_decide"] and opened["result"]["fields"][0]["expected"]["source"]
        assert post("/api/cases/REQ-1001/decide", decision)["status"] == "Approved"

        audit = Path(os.environ["MCV_INPUT_DIR"]) / "actual-changes-done.md"
        audit.write_text(audit.read_text(encoding="utf-8-sig").replace("| Setl Rt |", "| Settlement Rtg |", 1), encoding="utf-8")
        assert run()["REQ-1001"] == "EXCEPTION"
        path = "/api/cases/REQ-1001/aliases"
        selection = client.get(path).json()
        suggestion, = selection["suggestions"]
        payload = {"label": suggestion["finding_label"], "field": suggestion["recommended_field"],
                   "run_id": selection["run_id"], "result_hash": selection["result_hash"]}
        assert client.post(path, json={**payload, "result_hash": "stale"}).status_code == 400
        proposal = post(path, payload)
        proposal_path = f"/api/proposals/{proposal['proposal_id']}"
        replay = client.get(proposal_path).json()
        assert [(row["request_id"], row["before"], row["after"]) for row in replay["diff"]] == [
            ("REQ-1001", "EXCEPTION", "PASS"),
        ]
        assert run()["REQ-1001"] == "EXCEPTION"
        login("admin2")
        assert post(f"{proposal_path}/approve")["status"] == "published"
        assert run() == expected
        assert client.get("/api/verify").json()["ok"]
        assert {r["action"] for r in client.get("/api/audit").json()["events"]} >= {"sign_in", "result_opened", "decision"}

    # Restart the real app against the same SQLite file and keys.
    with TestClient(create_app()) as restarted:
        assert restarted.get("/health").json()["ready"]
        assert restarted.get("/api/audit").status_code == 401


def test_schema_refuses_collisions_in_the_same_source():
    from mcv.rules.loader import RulesetRefused, load_strict

    raw = load_strict((CONFIG / "ruleset.yaml").read_text(encoding="utf-8-sig"), "yaml")
    raw["fields"]["settlement_routing"]["source_aliases"] = {"change_log": [" Delivery Method "]}
    with pytest.raises(RulesetRefused, match="already an alias"):
        parse(raw)


def test_only_unknown_audit_labels_are_eligible_and_repeated_events_group():
    def field(label, code, side, event):
        return {"field": label, "actual": {"source": event, "raw": "do not return"},
                "findings": [{"code": code, "side": side}]}

    result = {"fields": [field("Settl Rtg", "UNKNOWN_FIELD", "actual", "audit_event_id 2"),
                         field("Settl Rtg", "UNKNOWN_FIELD", "actual", "audit_event_id 1"),
                         field("Request label", "UNKNOWN_FIELD", "expected", "request line 2"),
                         field("Known field", "VALUE_MISMATCH", "actual", "audit_event_id 3")]}
    assert unknown_audit_labels(result) == {"Settl Rtg": ["audit_event_id 1", "audit_event_id 2"]}


def test_cli_accepts_the_selected_run_and_result_fingerprints():
    selected = build_parser().parse_args(["--user", "admin1", "propose-case-alias", "REQ-1001", "Settlement Rtg",
                                         "--field", "settlement_routing", "--run-id", "run", "--result-hash", "hash"])
    assert (selected.request_id, selected.label, selected.field, selected.run_id, selected.result_hash) == (
        "REQ-1001", "Settlement Rtg", "settlement_routing", "run", "hash",
    )


def test_checker_compares_columns_and_replays_selected_alias(live_environment):
    service = from_checkout()
    password = os.environ["DEMO_PASSWORD"]
    admins = [sign_in(name, password) for name in ("admin1", "admin2", "admin3")]
    baseline = service.import_baseline(admins[0], (CONFIG / "ruleset.yaml").read_text("utf-8-sig"))
    for admin in admins[1:]:
        service.approve_proposal(admin, baseline)
    with TestClient(create_app(service_factory=lambda: service)) as client:
        def login(username):
            assert client.post("/api/auth/login", json={"username": username, "password": password}).is_success
        login("checker1")
        query = {"label": "Settlement Method", "comparison": "Delivery Method", "source": "change_log"}
        ranked = client.post("/api/aliases/suggest", json=query).json()
        assert 0 < ranked["pair_score"] < 1
        assert 2 <= len(ranked["candidates"]) <= 3
        selected = ranked["candidates"][1]["field"]
        payload = {**query, "base_hash": ranked["base_hash"], "field": selected}
        assert client.post("/api/aliases/propose", json={**payload, "field": "unranked"}).status_code == 400
        submitted = client.post("/api/aliases/propose", json=payload).json()
        path = "/api/proposals/" + submitted["proposal_id"]
        login("admin2")
        replay = client.get(path).json()
        assert replay["status"] == "UNAPPROVED RULESET"
        assert replay["alias_suggestion"]["selected_field"] == selected
        assert query["label"] in replay["candidate"]["fields"][selected]["source_aliases"]["change_log"]
        assert "diff" in replay
