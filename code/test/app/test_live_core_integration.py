"""Exercise the checked-in Core and adapters through real app authorization and persistence."""

from dataclasses import replace
import os
import secrets
from shutil import copyfile

import pytest

from mcv.api.main import readiness
from mcv.app.accounts import sign_in
from mcv.app.cases import unknown_audit_labels
from mcv.app.intake import read_snapshot
from mcv.app.service import Agent, CONFIG, ROOT, Refused, from_checkout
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


def test_live_core_and_approved_scoped_alias(tmp_path, monkeypatch):
    data = tmp_path / "inputs"
    prepare_demo_input(data)
    monkeypatch.setenv("MCV_INPUT_DIR", str(data))
    monkeypatch.setenv("MCV_EVIDENCE_DIR", str(ROOT / "code" / "data" / "simulated"))
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("DEMO_PASSWORD", secrets.token_urlsafe(32))
    monkeypatch.setenv("AUDIT_HMAC_KEY", secrets.token_hex(32))
    assert exercise_live_alias()["after"] == "PASS"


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
