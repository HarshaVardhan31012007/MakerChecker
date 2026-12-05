from dataclasses import dataclass
import json
from shutil import copyfile

import pytest

from mcv.app.service import Agent, Ports, Refused, Service
from mcv.cli import main
from mcv.store import Store, digest
import validator


@dataclass(frozen=True)
class Reviewer:
    staff_id: str
    can_approve: bool = False


@pytest.fixture
def alias_service(tmp_path, test_audit_key):
    data = tmp_path / "data"
    data.mkdir()
    copyfile(validator.DATA / "source-request.md", data / "requests.md")
    copyfile(validator.EVIDENCE, data / "evidence.json")
    audit = (validator.DATA / "actual-changes-done.md").read_text(encoding="utf-8-sig")
    (data / "audit.md").write_text(audit.replace("| Setl Rt |", "| Settlement Rtg |", 1), encoding="utf-8")

    def inputs(directory, sources):
        return {"requests": validator.read_table(directory / "requests.md", validator.REQUEST_COLUMNS),
                "events": validator.read_table(directory / "audit.md", validator.AUDIT_COLUMNS),
                "evidence": json.loads((directory / "evidence.json").read_text(encoding="utf-8"))["records"]}

    def validate(dataset, rules):
        return validator.validate(dataset["requests"], dataset["events"], rules, dataset["evidence"])["requests"]

    def authorize(actor, action, target):
        if action == "approve_proposal" and not actor.can_approve:
            raise Refused("Approval requires an authorized reviewer")

    def parse(raw):
        validator.field_aliases(raw)
        return raw

    ports = Ports(inputs, None, lambda text, kind: json.loads(text), parse, digest, validate, authorize, None,
                  "legacy-engine-test", lambda old, new: ("STRICTER", []))
    service = Service(Store(tmp_path / "reviews.sqlite3", test_audit_key), ports, data)
    baseline = service.import_baseline(Reviewer("data"), validator.RULES.read_text(encoding="utf-8"), "json")
    service.approve_proposal(Reviewer("core", True), baseline)
    service.approve_proposal(Reviewer("features", True), baseline)
    return service


def test_alias_changes_one_seeded_result_only_after_independent_approval(alias_service):
    service = alias_service
    author, admin = Reviewer("author", True), Reviewer("reviewer", True)
    suggestion = service.suggest_alias(author, "Settlement Rtg")
    assert suggestion["recommended_field"] == "settlement_routing"
    report = service.run_all(author)
    cases_before = {case["request_id"]: case["verdict"] for case in report["results"]}
    assert cases_before["REQ-1001"] == "EXCEPTION"

    proposal = service.propose_alias(author, "Settlement Rtg", "settlement_routing", suggestion["base_hash"])
    assert proposal["status"] == "UNAPPROVED RULESET"
    replay = service.replay_proposal(admin, proposal["proposal_id"])
    assert replay["alias_suggestion"]["model"] == suggestion["model"]
    assert [(row["request_id"], row["before"], row["after"]) for row in replay["diff"]] == [
        ("REQ-1001", "EXCEPTION", "PASS")]
    assert service.run_all(author)["results"] == report["results"]
    with pytest.raises(Refused, match="different person"):
        service.approve_proposal(author, proposal["proposal_id"])
    service.approve_proposal(admin, proposal["proposal_id"])
    assert service.suggest_alias(author, "Settlement Rtg")["status"] == "already_mapped"
    assert {row["request_id"]: row["verdict"] for row in service.run_all(author)["results"]} == {
        **cases_before, "REQ-1001": "PASS"}
    with pytest.raises(ValueError, match="fresh alias suggestion"):
        service.propose_alias(author, "Delivery Modes", "delivery_method", suggestion["base_hash"])


def test_no_effect_suggestion_cannot_auto_publish_even_if_core_marks_it_stricter(alias_service):
    service = alias_service
    reviewer = Reviewer("author")
    suggested = service.suggest_alias(reviewer, "Delivery Modes")
    proposal = service.propose_alias(reviewer, "Delivery Modes", "delivery_method", suggested["base_hash"])
    assert service.replay_proposal(reviewer, proposal["proposal_id"])["diff"] == []
    assert proposal["status"] == "UNAPPROVED RULESET"
    assert service.startup()["active_ruleset"] == suggested["base_hash"]
    with pytest.raises(Refused, match="signed-in person"):
        service.propose_alias(Agent("test"), "Delivery Modes", "delivery_method", suggested["base_hash"])
    with pytest.raises(ValueError, match="recommended field"):
        service.propose_alias(reviewer, "Account Number", "delivery_method", suggested["base_hash"])


def test_cli_alias_preview(capsys):
    main(["suggest-alias", "Settlement Rtg", "--preview"])
    output = json.loads(capsys.readouterr().out)
    assert output["recommended_field"] == "settlement_routing"
    assert output["mode"] == "synthetic-preview" and not output["can_propose"]
