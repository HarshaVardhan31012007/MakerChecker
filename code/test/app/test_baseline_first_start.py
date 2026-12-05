"""AGENTS.md 8.5 "First start" and 12.3 step 2: on an empty data folder the app imports the baseline
ruleset together with its approval record, so a fresh container can validate at once.

The record (code/config/approvals/baseline.yaml) names the ruleset hash two team members approved.
If ruleset.yaml no longer has that hash, nothing is imported (fail closed) and the app waits for the
normal two-reviewer flow.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mcv.app import service as service_module
from mcv.app.authz import Actor
from mcv.app.service import Unavailable
from mcv.rules.fingerprint import ruleset_hash
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
RULESET = ROOT / "code" / "config" / "ruleset.yaml"
RECORD = ROOT / "code" / "config" / "approvals" / "baseline.yaml"
MAKER = Actor(user="maker1", staff_id="NAC800", role="operator")


def record():
    return load_strict(RECORD.read_text(encoding="utf-8"), "yaml")


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("MCV_INPUT_DIR", raising=False)
    monkeypatch.delenv("MCV_EVIDENCE_DIR", raising=False)
    monkeypatch.delenv("AUDIT_HMAC_KEY", raising=False)
    return service_module.from_checkout


def empty_twin(service, tmp_path):
    """Same ports and inputs, empty database: nothing imported yet."""
    from mcv.store import Store
    return service_module.Service(Store(tmp_path / "twin.sqlite3", b"k" * 32), service.ports, service.input_dir,
                                  evidence_dir=service.evidence_dir)


def published(service):
    with service.store.transaction() as ledger:
        return ledger.events("ruleset_published")


def test_the_record_matches_the_committed_ruleset():
    # Editing ruleset.yaml without a new approval record fails here, before anyone ships it.
    assert record()["ruleset_hash"] == ruleset_hash(parse(load_strict(RULESET.read_text(encoding="utf-8"), "yaml")))
    assert len(set(record()["approvers"])) >= 2


def test_a_fresh_start_imports_the_baseline_and_can_validate(fresh):
    service = fresh()
    (entry,) = published(service)
    assert entry["body"]["hash"] == record()["ruleset_hash"]
    assert entry["body"]["reviewers"] == record()["approvers"]
    assert service.startup()["active_ruleset"] == record()["ruleset_hash"]
    results = service.run_all(MAKER)
    verdicts = {r["request_id"]: r["verdict"] for r in (results.get("results") if isinstance(results, dict) else results)}
    assert verdicts == {"REQ-1001": "PASS", "REQ-1002": "EXCEPTION", "REQ-1003": "EXCEPTION",
                        "REQ-1004": "EXCEPTION", "REQ-1005": "EXCEPTION"}


def test_a_second_start_imports_nothing_more(fresh):
    fresh()
    assert len(published(fresh())) == 1


def test_a_record_for_another_ruleset_imports_nothing(fresh, tmp_path):
    twin = empty_twin(fresh(), tmp_path)
    edited = RULESET.read_text(encoding="utf-8").replace("zero_pad: 9", "zero_pad: 10")
    with pytest.raises(Unavailable, match="does not match"):
        twin.import_recorded_baseline(edited, record())
    assert published(twin) == []


@pytest.mark.parametrize("approvers", [[], ["team:core"], ["team:core", "team:core"], "team:core"])
def test_a_record_needs_two_different_approvers(fresh, tmp_path, approvers):
    twin = empty_twin(fresh(), tmp_path)
    bad = {**record(), "approvers": approvers}
    with pytest.raises(Unavailable, match="two different approvers"):
        twin.import_recorded_baseline(RULESET.read_text(encoding="utf-8"), bad)
    assert published(twin) == []
