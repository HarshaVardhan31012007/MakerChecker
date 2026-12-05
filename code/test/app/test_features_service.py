from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3

import pytest

from mcv.api.main import create_app, initialize
from mcv.adapters import load_header, load_inputs
from mcv.app.intake import capture, read_snapshot
from mcv.app.service import Agent, Ports, Refused, Service, Unavailable, ValidationIncomplete
from mcv.cli import main
from mcv.rules.loader import load_strict_file
from mcv.store import IntegrityError, Store, digest


@dataclass(frozen=True)
class Person:
    staff_id: str
    role: str = "operator"


@pytest.fixture
def backend(tmp_path, test_audit_key):
    source = tmp_path / "sources"
    source.mkdir()
    (source / "inputs.json").write_text(json.dumps({
        "requests": [{"request_id": "REQ-1001", "secondary_approval_required": "1"}],
        "header": [{"request_id": "REQ-1001", "requestor_id": "requestor", "approver_id": "upstream"}],
    }), encoding="utf-8")

    def load(directory, sources):
        return json.loads((directory / "inputs.json").read_text(encoding="utf-8"))

    def validate(inputs, rules):
        for row in inputs["requests"]:
            yield {"request_id": row["request_id"], "verdict": "EXCEPTION" if rules["strict"] else "PASS",
                   "fields": [{"field": "settlement", "result": "EXCEPTION" if rules["strict"] else "PASS",
                               "findings": [{"code": "FORMAT"}] if rules["strict"] else []}]}

    def authorize(actor, action, obj):
        admin = {"approve_proposal", "reject_proposal", "revert", "verify", "issue_agent_token", "revoke_agent_token"}
        if action in admin and actor.role != "admin" or action == "decide" and actor.role != "operator":
            raise Refused("Test Core authorization refused")

    def duty(actor, header, submitter):
        if actor.staff_id in {header["requestor_id"], header["approver_id"], submitter}:
            raise Refused("Test Core separation of duty refused")

    ports = Ports(load, lambda directory, sources: load(directory, sources)["header"],
                  lambda text, kind: json.loads(text), lambda raw: raw, digest, validate, authorize, duty,
                  "test-core", lambda old, new: ("STRICTER" if new["strict"] else "LOOSER", []))
    return Service(Store(tmp_path / "test.sqlite3", test_audit_key), ports, source)


DATA_OWNER = Person("data")
ADMIN = Person("admin", "admin")
OTHER_ADMIN = Person("other-admin", "admin")
MAKER = Person("maker")
CHECKER = Person("checker")
SECOND = Person("checker-2")


def test_snapshot_replays_with_the_data_lane_baseline():
    root = Path(__file__).resolve().parents[3]
    rules = load_strict_file(root / "code" / "config" / "ruleset.yaml")
    original = root / "docs" / "Data and FAQs"
    simulated = root / "code" / "data" / "simulated"
    archived = capture(original, simulated)
    inputs, headers = read_snapshot(archived, rules["sources"], load_inputs, load_header)
    direct = load_inputs({"default": original, "evidence": simulated / "evidence_register.csv"}, rules["sources"])
    # The adapters now fingerprint documents too; both paths must agree exactly.
    assert inputs == direct
    assert {doc.document_ref: doc.sha256 for doc in inputs.documents} == {
        row.document_ref: row.document_sha256 for row in direct.evidence
    }
    assert len(headers) == 5


@pytest.mark.parametrize("source_path", ["../outside.csv", "/outside.csv", "C:/outside.csv"])
def test_replay_refuses_source_paths_outside_the_snapshot(source_path):
    def unexpected_read(*_):
        pytest.fail("An invalid source path must be rejected before calling an adapter")

    with pytest.raises(ValueError, match="relative to the saved snapshot"):
        read_snapshot({}, {"request": {"file": source_path}}, unexpected_read)


def baseline(service):
    proposal = service.import_baseline(DATA_OWNER, '{"strict": false}', "json")
    assert service.approve_proposal(ADMIN, proposal)["status"] == "awaiting_second_reviewer"
    assert service.approve_proposal(OTHER_ADMIN, proposal)["status"] == "published"


def decide(service, case, actor=CHECKER, choice="Approve", note=""):
    return service.decide(actor, case["request_id"], case["run_id"], case["result_hash"], choice, note)


def test_baseline_requires_two_distinct_reviewers(backend):
    proposal = backend.import_baseline(DATA_OWNER, '{"strict": false}', "json")
    first, = backend.list_proposals(ADMIN)
    assert first["title"] == "Publish the initial validation rules" and first["review_group"] == "pending"
    assert backend.list_proposals(DATA_OWNER)[0]["review_group"] == "independent"
    with pytest.raises(Unavailable, match="No baseline"):
        backend.run_all(MAKER)
    with pytest.raises(Refused):
        backend.approve_proposal(Person("data", "admin"), proposal)
    backend.approve_proposal(ADMIN, proposal)
    assert backend.list_proposals(ADMIN)[0]["review_group"] == "independent"
    assert backend.list_proposals(OTHER_ADMIN)[0]["review_group"] == "pending"
    with pytest.raises(Refused, match="already signed"):
        backend.approve_proposal(ADMIN, proposal)
    backend.approve_proposal(OTHER_ADMIN, proposal)
    assert backend.list_proposals(ADMIN)[0]["review_group"] == "history"
    assert backend.startup()["active_ruleset"]


def test_retry_duty_and_two_checkers(backend):
    baseline(backend)
    case = backend.submit(MAKER, "REQ-1001", "submission-1")
    assert backend.submit(MAKER, "REQ-1001", "submission-1")["run_id"] == case["run_id"]
    with pytest.raises(ValueError, match="different submission"):
        backend.submit(CHECKER, "REQ-1001", "submission-1")
    for person in (MAKER, Person("requestor"), Person("upstream"), ADMIN):
        with pytest.raises(Refused):
            decide(backend, case, person)
    with backend.store.transaction() as ledger:
        assert len(ledger.events("decision_refused")) == 4
    assert decide(backend, case)["status"] == "Pending"
    with pytest.raises(ValueError, match="already recorded"):
        decide(backend, case)
    assert decide(backend, case, SECOND)["status"] == "Approved"
    assert backend.replay(ADMIN, case["run_id"])["matches"]


def test_bulk_rerun_preserves_duty_and_invalidates_old_result(backend):
    baseline(backend)
    case = backend.submit(MAKER, "REQ-1001", "old")
    backend.run_all(ADMIN)
    with pytest.raises(ValueError, match="stale"):
        decide(backend, case)
    latest = backend.get_case(CHECKER, "REQ-1001")
    with pytest.raises(Refused):
        decide(backend, latest, MAKER)
    assert decide(backend, latest, choice="Investigate")["status"] == "Investigate"


def test_concurrent_checkers_count_once_each(backend):
    baseline(backend)
    case = backend.submit(MAKER, "REQ-1001", "concurrent")
    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(lambda actor: decide(backend, case, actor), (CHECKER, SECOND)))
    assert sorted(row["approvals"] for row in outcomes) == [1, 2]
    assert backend.get_case(CHECKER, "REQ-1001")["status"] == "Approved"


def test_rules_replay_auto_tightening_human_loosening_and_revert(backend):
    baseline(backend)
    pending_case = backend.submit(MAKER, "REQ-1001", "baseline-case")
    tightened = backend.propose(MAKER, '{"strict": true}', "json")
    assert tightened["status"] == "published"
    preview = backend.replay_proposal(ADMIN, tightened["proposal_id"])
    assert preview["diff"][0]["before"] == "PASS"
    assert preview["diff"][0]["after"] == "EXCEPTION"
    with pytest.raises(Refused, match="changed"):
        decide(backend, pending_case)
    strict_case = backend.submit(MAKER, "REQ-1001", "strict-case")
    with pytest.raises(ValueError, match="written reason"):
        decide(backend, strict_case)
    assert decide(backend, strict_case, note="Reviewed with the source owner")
    proposal = backend.propose(ADMIN, '{"strict": false}', "json")
    assert proposal["status"] == "UNAPPROVED RULESET"
    with pytest.raises(Refused):
        backend.approve_proposal(ADMIN, proposal["proposal_id"])
    backend.reject_proposal(OTHER_ADMIN, proposal["proposal_id"], "Keep the stronger condition")
    assert backend.revert(ADMIN)["status"] == "reverted"
    assert backend.replay(ADMIN, strict_case["run_id"])["matches"]


def test_agent_cannot_self_publish_or_decide_and_can_be_revoked(backend):
    baseline(backend)
    saved = backend.submit(MAKER, "REQ-1001", "saved-before-agent")
    issued = backend.issue_agent_token(ADMIN)
    agent = Agent(issued["token"])
    proposal = backend.propose(agent, '{"strict": true}', "json")
    assert proposal["status"] == "UNAPPROVED RULESET"
    assert backend.run_all(agent)["results"] == [{"verdict": "PASS"}]
    assert backend.get_case(CHECKER, "REQ-1001")["run_id"] == saved["run_id"]
    with pytest.raises(Refused):
        backend.approve_proposal(agent, proposal["proposal_id"])
    backend.approve_proposal(ADMIN, proposal["proposal_id"])
    backend.revoke_agent_token(ADMIN, issued["token_id"])
    with pytest.raises(Refused, match="revoked"):
        backend.list_cases(agent)


def test_proposal_replays_a_saved_case_after_its_source_leaves_current_feed(backend):
    baseline(backend)
    backend.submit(MAKER, "REQ-1001", "saved")
    path = backend.input_dir / "inputs.json"
    source = json.loads(path.read_text(encoding="utf-8"))
    source["requests"][0]["request_id"] = "REQ-1002"
    path.write_text(json.dumps(source), encoding="utf-8")
    proposal = backend.propose(ADMIN, '{"strict": true}', "json")
    changes = backend.replay_proposal(ADMIN, proposal["proposal_id"])["diff"]
    assert {row["request_id"] for row in changes} == {"REQ-1001", "REQ-1002"}
    assert next(row for row in changes if row["request_id"] == "REQ-1001")["saved_snapshot"]


def test_append_only_and_tampering_detected(backend):
    baseline(backend)
    baseline_head = backend.verify(ADMIN)["head"]
    backend.run_all(MAKER)
    with pytest.raises(IntegrityError, match="checkpoint"):
        backend.verify(ADMIN, baseline_head)
    assert "REQ-1001,PASS" in backend.export_csv(ADMIN)
    with closing(sqlite3.connect(backend.store.path)) as database, database:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            database.execute("UPDATE records SET body = '{}' ")
        database.execute("DROP TRIGGER records_no_update")
        database.execute("UPDATE records SET body = '{}' WHERE id = (SELECT record_id FROM audit WHERE seq = 1)")
    with pytest.raises(IntegrityError, match="entry 1"):
        backend.verify(ADMIN)


def test_unavailable_source_is_incomplete_and_retryable(backend):
    baseline(backend)
    configured = backend.input_dir
    backend.input_dir = configured / "absent"
    with pytest.raises(ValidationIncomplete):
        backend.submit(MAKER, "REQ-1001", "try-again")
    with backend.store.transaction() as ledger:
        assert not ledger.events("validation")
    backend.input_dir = configured
    assert backend.submit(MAKER, "REQ-1001", "try-again")["status"] == "Pending"


def test_changed_feed_blocks_old_decision_and_monitor_runs_once(backend):
    baseline(backend)
    backend.refresh_sources()
    case = backend.submit(MAKER, "REQ-1001", "first")
    path = backend.input_dir / "inputs.json"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(Refused, match="Source files changed"):
        decide(backend, case)
    backend.refresh_sources()
    backend.refresh_sources()
    with backend.store.transaction() as ledger:
        assert len(ledger.events("validation")) == 3
    current = backend.get_case(CHECKER, "REQ-1001")
    assert current["run_id"] != case["run_id"] and current["can_decide"]


def test_preview_and_pending_startup(backend, capsys):
    main(["validate", "--all", "--preview"])
    preview = json.loads(capsys.readouterr().out)
    assert preview["mode"] == "synthetic-preview" and not preview["decisions_enabled"]
    assert len(preview["results"]) == 5

    def pending():
        raise Unavailable("Core hand-off is pending")

    app = create_app(pending)
    initialize(app, pending)
    assert app.state.service is None
    assert app.state.health["ready"] is False
    initialize(app, lambda: backend)
    assert app.state.health["status"] == "baseline_pending"
