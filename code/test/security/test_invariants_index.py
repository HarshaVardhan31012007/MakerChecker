"""AGENTS.md 4: invariants I1–I12 live in code, never configurable, one test each (at least).

This index names the tests that prove each invariant. It fails if an invariant has no test or a named
test is renamed or deleted, so the proof cannot quietly disappear.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

TEST_ROOT = Path(__file__).resolve().parents[1]

INVARIANTS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "I1": ("The system never approves; only a person records Approve or Investigate", [
        ("app/test_store_decisions.py", "test_case_status_cannot_be_set_without_decisions"),
        ("app/test_store_rulesets.py", "test_preview_alone_creates_no_case"),
    ]),
    "I2": ("Nobody checks a case they requested, approved or submitted (by staff ID)", [
        ("security/test_duty.py", "test_requestor_approver_and_submitter_are_refused"),
        ("app/test_store_decisions.py", "test_refused_separation_of_duty"),
    ]),
    "I3": ("Anything unrecognised is an exception; an unreadable source is Validation incomplete", [
        ("core/test_core_engine_cases.py", "test_a_random_unknown_field_never_passes"),
        ("core/test_core_engine_cases.py", "test_unknown_field_in_the_log"),
        ("core/test_core_engine_cases.py", "test_unsupported_action_in_the_log"),
        ("data/test_data_unmapped_action.py", "test_an_unmapped_action_word_is_unsupported"),
    ]),
    "I4": ("PASS means requested found and matching, evidence present, nothing unrequested", [
        ("core/test_core_engine_cases.py", "test_pass_if_and_only_if_no_findings_and_match_never_a_finding"),
    ]),
    "I5": ("Rules add requirements, never waive one; a second-approval flag means two Checkers", [
        ("core/test_core_engine_cases.py", "test_ruleset_cannot_waive_evidence_the_request_asks_for"),
        ("core/test_core_engine_cases.py", "test_ruleset_min_checkers_applies_and_can_only_add"),
        ("app/test_store_decisions.py", "test_second_approval_flag_cannot_be_waived"),
    ]),
    "I6": ("A possibly looser rule needs a different person; only provable stricter auto-publishes", [
        ("core/test_rules_direction.py", "test_one_looser_change_makes_the_whole_proposal_looser"),
        ("app/test_store_proposals.py", "test_looser_proposal_cannot_be_auto_published"),
        ("app/test_store_proposals.py", "test_author_cannot_review_their_own_proposal"),
        ("app/test_store_decisions.py", "test_refused_unapproved_result"),
    ]),
    "I7": ("Every result records engine_hash, ruleset_hash and input_hash", [
        ("security/test_invariant_i7_fingerprints.py", "test_every_live_result_carries_all_four_fingerprints"),
    ]),
    "I8": ("A decision is tied to the exact result_hash; a re-run needs a new decision", [
        ("app/test_store_decisions.py", "test_refused_superseded_result"),
        ("app/test_store_decisions.py", "test_refused_unknown_result"),
    ]),
    "I9": ("Audit entries are only ever added", [
        ("app/test_store_schema.py", "test_append_only_refuses_update"),
        ("app/test_store_schema.py", "test_append_only_refuses_delete"),
        ("app/test_store_schema.py", "test_insert_or_replace_cannot_rewrite_append_only_rows"),
        ("app/test_store_audit_chain.py", "test_rewritten_chain_without_key_is_caught"),
    ]),
    "I10": ("AI agents never decide, approve rules or manage users", [
        ("security/test_authz.py", "test_agent_never_decides_approves_reverts_or_manages_users"),
        ("app/test_store_decisions.py", "test_refused_agent_decision"),
        ("app/test_store_rulesets.py", "test_auto_publish_refuses_an_agents_proposal"),
    ]),
    "I11": ("Approving a case with an exception needs a written note", [
        ("app/test_store_decisions.py", "test_refused_exception_approval_without_note"),
    ]),
    "I12": ("A frozen-core change fails until its new fingerprint is reviewed", [
        ("contracts/test_core_lock.py", "test_core_lock_matches_the_frozen_roots"),
        ("contracts/test_core_lock.py", "test_one_byte_change_in_a_frozen_file_fails_the_check"),
        ("contracts/test_core_lock.py", "test_malformed_or_missing_lock_fails_closed"),
    ]),
}


def test_all_twelve_invariants_are_indexed():
    assert list(INVARIANTS) == [f"I{n}" for n in range(1, 13)]


@pytest.mark.parametrize("invariant", list(INVARIANTS))
def test_every_named_proof_exists(invariant):
    _, proofs = INVARIANTS[invariant]
    assert proofs, f"{invariant} has no test"
    for relative, name in proofs:
        path = TEST_ROOT / relative
        assert path.is_file(), f"{invariant}: {relative} is missing"
        assert re.search(rf"^def {re.escape(name)}\(", path.read_text(encoding="utf-8"), re.M), \
            f"{invariant}: {relative}::{name} is missing"
