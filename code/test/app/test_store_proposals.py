"""Rule-change proposals: forward-only states, second person, agents (test 9)."""

from __future__ import annotations

import sqlite3

import pytest

from mcv.store import Conflict, Refused

STATES = ["PROPOSED", "APPROVED", "REJECTED", "AUTO_PUBLISHED", "REVERTED"]
ALLOWED = {
    ("PROPOSED", "APPROVED"), ("PROPOSED", "REJECTED"), ("PROPOSED", "AUTO_PUBLISHED"),
    ("APPROVED", "REVERTED"), ("AUTO_PUBLISHED", "REVERTED"),
}


def _rs(env, label):
    return {**env.BASELINE, "ruleset_version": label}


def _row(env, pid):
    conn = env.raw()
    try:
        return dict(conn.execute("SELECT * FROM proposals WHERE proposal_id=?", (pid,)).fetchone())
    finally:
        conn.close()


def _move(env, pid, state, reviewer=None):
    who = reviewer or "u-admin2"
    env.store.set_proposal_state(pid, state, reviewer if state in ("APPROVED", "REJECTED") else None,
                                 env.actor(who), env.at())


def _in_state(env, state):
    """A STRICTER proposal by an operator, moved to `state` by legal steps."""
    pid = env.proposal(_rs(env, f"in-{state}"), author="u-checker1", direction="STRICTER")
    path = {"PROPOSED": [], "APPROVED": ["APPROVED"], "REJECTED": ["REJECTED"],
            "AUTO_PUBLISHED": ["AUTO_PUBLISHED"], "REVERTED": ["APPROVED", "REVERTED"]}[state]
    for s in path:
        _move(env, pid, s, reviewer="u-admin2")
    return pid


# --- creation ------------------------------------------------------------------------------

def test_save_proposal_stores_it_as_proposed(env):
    rs = _rs(env, "p1")
    pid = env.proposal(rs, author="u-admin1", direction="LOOSER")
    row = _row(env, pid)
    assert row["state"] == "PROPOSED" and row["reviewer_id"] is None and row["decided_at"] is None
    assert row["proposed_ruleset_hash"] == env.sha(rs)
    assert row["proposed_json"] == env.canonical(rs)
    assert row["base_ruleset_hash"] == env.baseline_hash
    assert row["author_type"] == "person"
    assert env.count("audit_log", "action='RULE_PROPOSED' AND object=?", (pid,)) == 1


def test_duplicate_proposal_id_is_a_conflict(env):
    rs = _rs(env, "p1")
    prop = {"proposal_id": "P-dup", "author_id": "u-admin1", "author_type": "person",
            "base_ruleset_hash": env.baseline_hash, "proposed": rs, "changes": [], "direction": "LOOSER"}
    env.store.save_proposal(prop, env.actor("u-admin1"), env.at())
    with pytest.raises(Conflict):
        env.store.save_proposal(prop, env.actor("u-admin1"), env.at())


def test_author_type_must_match_the_account(env):
    prop = {"proposal_id": "P-lie", "author_id": "u-agent1", "author_type": "person",
            "base_ruleset_hash": env.baseline_hash, "proposed": _rs(env, "x"), "changes": [],
            "direction": "STRICTER"}
    with pytest.raises(Refused) as ei:
        env.store.save_proposal(prop, {"user_id": "u-agent1", "actor_type": "agent"}, env.at())
    assert ei.value.code == "refused: author type mismatch"


def test_proposal_must_start_as_proposed(env):
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: new proposal must be proposed$"):
            conn.execute(
                "INSERT INTO proposals (proposal_id, author_id, author_type, base_ruleset_hash, "
                "proposed_ruleset_hash, proposed_json, changes_json, direction, state, created_at) "
                "VALUES ('P-raw','u-admin1','person',?,?, '{}','[]','LOOSER','APPROVED','2026-12-05T21:00:00Z')",
                (env.baseline_hash, "sha256:" + "1" * 64))
    finally:
        conn.close()


def test_proposal_base_must_be_a_known_ruleset(env):
    prop = {"proposal_id": "P-base", "author_id": "u-admin1", "author_type": "person",
            "base_ruleset_hash": "sha256:" + "7" * 64, "proposed": _rs(env, "x"), "changes": [],
            "direction": "LOOSER"}
    with pytest.raises(Refused):
        env.store.save_proposal(prop, env.actor("u-admin1"), env.at())


# --- forward-only states -------------------------------------------------------------------

@pytest.mark.parametrize("src", STATES)
@pytest.mark.parametrize("dst", STATES)
def test_only_forward_transitions(env, src, dst):
    if src == dst:
        pytest.skip("not a transition")
    pid = _in_state(env, src)
    before = _row(env, pid)
    if (src, dst) in ALLOWED:
        _move(env, pid, dst, reviewer="u-admin2")
        assert _row(env, pid)["state"] == dst
    else:
        with pytest.raises(Refused) as ei:
            _move(env, pid, dst, reviewer="u-admin2")
        assert ei.value.code == "refused: proposal state"
        assert _row(env, pid) == before


def test_state_changes_are_audited(env):
    pid = _in_state(env, "PROPOSED")
    _move(env, pid, "APPROVED", reviewer="u-admin2")
    _move(env, pid, "REVERTED")
    actions = [r for r in ("RULE_APPROVED", "RULE_REVERTED")
               if env.count("audit_log", "action=? AND object=?", (r, pid)) == 1]
    assert actions == ["RULE_APPROVED", "RULE_REVERTED"]
    row = _row(env, pid)
    assert row["reviewer_id"] == "u-admin2" and row["decided_at"]


def test_unknown_proposal_is_not_found(env):
    from mcv.store import NotFound
    with pytest.raises(NotFound):
        env.store.set_proposal_state("P-none", "REJECTED", "u-admin2", env.actor("u-admin2"), env.at())


# --- second person --------------------------------------------------------------------------

@pytest.mark.parametrize("state", ["APPROVED", "REJECTED"])
def test_author_cannot_review_their_own_proposal(env, state):
    pid = env.proposal(_rs(env, "own"), author="u-admin1")
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, state, "u-admin1", env.actor("u-admin1"), env.at())
    assert ei.value.code == "refused: self review"
    assert _row(env, pid)["state"] == "PROPOSED"
    assert env.count("audit_log", "action='ACTION_REFUSED'") == 1


@pytest.mark.parametrize("state", ["APPROVED", "REJECTED"])
def test_review_needs_a_reviewer(env, state):
    pid = env.proposal(_rs(env, "nobody"))
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, state, None, env.actor("u-admin2"), env.at())
    assert ei.value.code == "refused: reviewer required"


def test_agent_cannot_approve(env):
    pid = env.proposal(_rs(env, "a"))
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, "APPROVED", "u-agent1", env.actor("u-agent1"), env.at())
    assert ei.value.code == "refused: agent cannot approve"


def test_operator_cannot_approve(env):
    pid = env.proposal(_rs(env, "op"))
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, "APPROVED", "u-checker1", env.actor("u-checker1"), env.at())
    assert ei.value.code == "refused: reviewer not admin"


def test_reviewer_is_fixed_once_set(env):
    pid = _in_state(env, "APPROVED")
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: reviewer fixed$"):
            conn.execute("UPDATE proposals SET reviewer_id='u-admin1' WHERE proposal_id=?", (pid,))
    finally:
        conn.close()


# --- agents and auto-publish ---------------------------------------------------------------

def test_agent_proposal_cannot_be_auto_published(env):
    pid = env.proposal(_rs(env, "agent"), author="u-agent1", direction="STRICTER")
    assert _row(env, pid)["author_type"] == "agent"
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, "AUTO_PUBLISHED", None, None, env.at())
    assert ei.value.code == "refused: agent proposal cannot auto-publish"
    assert _row(env, pid)["state"] == "PROPOSED"


def test_agent_proposal_can_still_be_approved_by_an_admin(env):
    pid = env.proposal(_rs(env, "agent"), author="u-agent1", direction="LOOSER")
    env.store.set_proposal_state(pid, "APPROVED", "u-admin2", env.actor("u-admin2"), env.at())
    assert _row(env, pid)["state"] == "APPROVED"


def test_looser_proposal_cannot_be_auto_published(env):
    pid = env.proposal(_rs(env, "loose"), direction="LOOSER")
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, "AUTO_PUBLISHED", None, None, env.at())
    assert ei.value.code == "refused: looser change cannot auto-publish"


# --- replay ---------------------------------------------------------------------------------

def test_replay_is_saved_while_proposed_and_audited(env):
    pid = env.proposal(_rs(env, "r"))
    replay = {"cases_changed": [{"request_id": "REQ-1001", "old_verdict": "PASS", "new_verdict": "EXCEPTION",
                                 "findings_added": ["VALUE_MISMATCH"], "findings_removed": []}]}
    env.store.save_replay(pid, replay, env.actor("u-admin2"), env.at())
    assert _row(env, pid)["replay_json"] == env.canonical(replay)
    assert env.count("audit_log", "action='RULE_REPLAYED' AND object=?", (pid,)) == 1


def test_replay_cannot_change_after_a_decision(env):
    pid = _in_state(env, "APPROVED")
    with pytest.raises(Refused) as ei:
        env.store.save_replay(pid, {"cases_changed": []}, env.actor("u-admin2"), env.at())
    assert ei.value.code == "refused: replay after decision"


def test_auto_publication_has_no_reviewer(env):
    pid = env.proposal(_rs(env, "auto"), author="u-checker1", direction="STRICTER")
    with pytest.raises(Refused) as ei:
        env.store.set_proposal_state(pid, "AUTO_PUBLISHED", "u-admin2", env.actor("u-admin2"), env.at())
    assert ei.value.code == "refused: auto-publish has no reviewer"
    assert _row(env, pid)["state"] == "PROPOSED"
