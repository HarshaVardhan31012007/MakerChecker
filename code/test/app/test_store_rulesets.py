"""Approved rulesets, activations, publish, revert and previews (test 8)."""

from __future__ import annotations

import sqlite3

import pytest

from mcv.store import NotFound, Refused
from mcv.store.store import Store


def _rs(env, label: str) -> dict:
    return {**env.BASELINE, "ruleset_version": label}


def _approve(env, label: str, *, author="u-admin1", reviewer="u-admin2"):
    """Propose a looser change and publish it with a second person's approval."""
    rs = _rs(env, label)
    pid = env.proposal(rs, author=author, direction="LOOSER")
    env.store.publish_ruleset(rs, pid, reviewer, "APPROVED", env.actor(reviewer), env.at())
    return env.sha(rs), pid


def _auto(env, label: str, *, author="u-checker1"):
    rs = _rs(env, label)
    pid = env.proposal(rs, author=author, direction="STRICTER")
    env.store.publish_ruleset(rs, pid, None, "AUTO_PUBLISHED", None, env.at())
    return env.sha(rs), pid


def _proposal_state(env, pid):
    conn = env.raw()
    try:
        return conn.execute("SELECT state, reviewer_id FROM proposals WHERE proposal_id=?", (pid,)).fetchone()
    finally:
        conn.close()


# --- baseline ----------------------------------------------------------------------------

def test_baseline_is_active_after_import(env):
    act = env.store.active_ruleset()
    assert act["ruleset_hash"] == env.baseline_hash
    assert act["reason"] == "BASELINE_IMPORT"
    assert act["ruleset"] == env.BASELINE
    assert act["approval_record"] == env.APPROVAL_RECORD
    assert act["proposal_id"] is None and act["approved_by"] is None
    assert env.count("audit_log", "action='RULESET_IMPORTED'") == 1


def test_baseline_import_is_idempotent(env):
    head = env.store.chain_head()
    env.store.import_baseline(env.BASELINE, env.APPROVAL_RECORD, None, env.at())
    assert env.count("ruleset_activations") == 1
    assert env.store.chain_head() == head


def test_a_second_different_baseline_is_refused(env):
    with pytest.raises(Refused) as ei:
        env.store.import_baseline(_rs(env, "other"), env.APPROVAL_RECORD, None, env.at())
    assert ei.value.code == "refused: baseline exists"


def test_baseline_needs_an_approval_record(tmp_path, env):
    s = Store(tmp_path / "b" / "mcv.db", env.KEY, tmp_path / "b" / "head.json")
    s.migrate()
    with pytest.raises(ValueError):
        s.import_baseline(env.BASELINE, {}, None, env.at())


def test_no_active_ruleset_on_an_empty_store(tmp_path, env):
    s = Store(tmp_path / "e" / "mcv.db", env.KEY, tmp_path / "e" / "head.json")
    s.migrate()
    with pytest.raises(NotFound):
        s.active_ruleset()


def test_ruleset_hash_is_sha256_of_canonical_json(env):
    conn = env.raw()
    row = conn.execute("SELECT * FROM rulesets").fetchone()
    conn.close()
    assert row["ruleset_hash"] == env.sha(env.BASELINE)
    assert row["canonical_json"] == env.canonical(env.BASELINE)
    assert row["ruleset_version"] == "2026-12-05.1" and row["schema_version"] == "1"


# --- activations ------------------------------------------------------------------------

def test_activations_are_append_only(env):
    _approve(env, "h1")
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^append-only: ruleset_activations$"):
            conn.execute("UPDATE ruleset_activations SET ruleset_hash = ?", (env.baseline_hash,))
        with pytest.raises(sqlite3.IntegrityError, match="^append-only: ruleset_activations$"):
            conn.execute("DELETE FROM ruleset_activations WHERE activation_id = "
                         "(SELECT MAX(activation_id) FROM ruleset_activations)")
    finally:
        conn.close()


def test_active_ruleset_is_the_latest_activation(env):
    h1, p1 = _approve(env, "h1")
    assert env.store.active_ruleset()["ruleset_hash"] == h1
    a2, p2 = _auto(env, "a2")
    act = env.store.active_ruleset()
    assert act["ruleset_hash"] == a2 and act["reason"] == "AUTO_PUBLISHED"
    assert _proposal_state(env, p1)["state"] == "APPROVED"
    assert _proposal_state(env, p2)["state"] == "AUTO_PUBLISHED"
    assert env.count("audit_log", "action='RULE_APPROVED'") == 1
    assert env.count("audit_log", "action='RULE_AUTO_PUBLISHED'") == 1


def test_publish_records_who_approved(env):
    h1, pid = _approve(env, "h1")
    act = env.store.active_ruleset()
    assert act["approved_by"] == "u-admin2" and act["proposal_id"] == pid
    assert act["reason"] == "APPROVED" and act["actor_id"] == "u-admin2"
    assert _proposal_state(env, pid)["reviewer_id"] == "u-admin2"


def test_publish_after_set_proposal_state_is_accepted(env):
    rs = _rs(env, "h1")
    pid = env.proposal(rs)
    env.store.set_proposal_state(pid, "APPROVED", "u-admin2", env.actor("u-admin2"), env.at())
    env.store.publish_ruleset(rs, pid, "u-admin2", "APPROVED", env.actor("u-admin2"), env.at())
    assert env.store.active_ruleset()["ruleset_hash"] == env.sha(rs)


# --- revert -------------------------------------------------------------------------------

def test_revert_returns_to_the_last_human_approved_ruleset(env):
    h1, p1 = _approve(env, "h1")
    a2, p2 = _auto(env, "a2")
    a3, p3 = _auto(env, "a3")
    assert env.store.revert_ruleset(env.actor("u-admin1"), env.at()) == h1
    act = env.store.active_ruleset()
    assert act["ruleset_hash"] == h1 and act["reason"] == "REVERTED" and act["actor_id"] == "u-admin1"
    assert _proposal_state(env, p3)["state"] == "REVERTED"
    assert env.count("audit_log", "action='RULE_REVERTED'") == 1


def test_revert_walks_back_to_the_baseline_then_stops(env):
    h1, p1 = _approve(env, "h1")
    assert env.store.revert_ruleset(env.actor("u-admin1"), env.at()) == env.baseline_hash
    assert _proposal_state(env, p1)["state"] == "REVERTED"
    with pytest.raises(Refused) as ei:
        env.store.revert_ruleset(env.actor("u-admin1"), env.at())
    assert ei.value.code == "refused: nothing to revert"
    assert env.store.active_ruleset()["ruleset_hash"] == env.baseline_hash


def test_revert_never_lands_on_an_auto_published_ruleset(env):
    a1, _ = _auto(env, "a1")
    a2, _ = _auto(env, "a2")
    assert env.store.revert_ruleset(env.actor("u-admin1"), env.at()) == env.baseline_hash


def test_revert_on_baseline_only_is_refused(env):
    with pytest.raises(Refused) as ei:
        env.store.revert_ruleset(env.actor("u-admin1"), env.at())
    assert ei.value.code == "refused: nothing to revert"


@pytest.mark.parametrize("who", ["u-checker1", "u-agent1"])
def test_revert_needs_an_admin_person(env, who):
    _auto(env, "a1")
    with pytest.raises(Refused) as ei:
        env.store.revert_ruleset(env.actor(who), env.at())
    assert ei.value.code == "refused: revert needs admin"


# --- publish refusals ----------------------------------------------------------------------

def test_publish_refuses_a_stale_proposal(env):
    stale_rs = _rs(env, "stale")
    stale = env.proposal(stale_rs)          # based on the baseline
    _approve(env, "h1")                     # the active ruleset moves on
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(stale_rs, stale, "u-admin2", "APPROVED", env.actor("u-admin2"), env.at())
    assert ei.value.code == "refused: stale proposal"
    assert _proposal_state(env, stale)["state"] == "PROPOSED"


def test_publish_refuses_a_ruleset_that_differs_from_the_proposal(env):
    pid = env.proposal(_rs(env, "p"))
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(_rs(env, "something else"), pid, "u-admin2", "APPROVED",
                                  env.actor("u-admin2"), env.at())
    assert ei.value.code == "refused: ruleset differs from proposal"


def test_publish_refuses_self_approval(env):
    rs = _rs(env, "p")
    pid = env.proposal(rs, author="u-admin1")
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(rs, pid, "u-admin1", "APPROVED", env.actor("u-admin1"), env.at())
    assert ei.value.code == "refused: self review"
    assert env.store.active_ruleset()["ruleset_hash"] == env.baseline_hash


def test_publish_refuses_a_non_admin_approver(env):
    rs = _rs(env, "p")
    pid = env.proposal(rs, author="u-admin1")
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(rs, pid, "u-checker1", "APPROVED", env.actor("u-checker1"), env.at())
    assert ei.value.code == "refused: reviewer not admin"


def test_auto_publish_refuses_a_looser_change(env):
    rs = _rs(env, "loose")
    pid = env.proposal(rs, direction="LOOSER")
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(rs, pid, None, "AUTO_PUBLISHED", None, env.at())
    assert ei.value.code == "refused: looser change cannot auto-publish"


def test_auto_publish_refuses_an_agents_proposal(env):
    rs = _rs(env, "agent")
    pid = env.proposal(rs, author="u-agent1", direction="STRICTER")
    with pytest.raises(Refused) as ei:
        env.store.publish_ruleset(rs, pid, None, "AUTO_PUBLISHED", None, env.at())
    assert ei.value.code == "refused: agent proposal cannot auto-publish"


@pytest.mark.parametrize("reason,approved_by,pid", [
    ("APPROVED", None, "x"),          # APPROVED needs a person
    ("AUTO_PUBLISHED", "u-admin2", "x"),  # auto has no approver
    ("BASELINE_IMPORT", None, "x"),   # only via import_baseline
    ("REVERTED", None, "x"),          # only via revert_ruleset
    ("APPROVED", "u-admin2", None),   # needs a proposal
])
def test_publish_argument_rules(env, reason, approved_by, pid):
    rs = _rs(env, "args")
    real = env.proposal(rs)
    with pytest.raises((ValueError, Refused)):
        env.store.publish_ruleset(rs, real if pid else None, approved_by, reason, env.actor("u-admin2"), env.at())
    assert env.store.active_ruleset()["ruleset_hash"] == env.baseline_hash


# --- runs and previews ----------------------------------------------------------------------

def test_unapproved_run_never_becomes_the_latest_result(env):
    sid = env.submit()
    live = env.run(submission_id=sid)
    rs = _rs(env, "preview")
    pid = env.proposal(rs)
    preview = env.run(submission_id=sid, ruleset_state="UNAPPROVED", ruleset_hash=env.sha(rs), proposal_id=pid)
    cases = env.store.list_cases()
    assert [c["latest_result_hash"] for c in cases] == [live]
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: preview cannot be latest$"):
            conn.execute("UPDATE cases SET latest_result_hash=?, status='PENDING'", (preview,))
    finally:
        conn.close()
    assert env.store.list_cases()[0]["latest_result_hash"] == live


def test_preview_alone_creates_no_case(env):
    rs = _rs(env, "preview")
    pid = env.proposal(rs)
    env.run("REQ-1003", ruleset_state="UNAPPROVED", ruleset_hash=env.sha(rs), proposal_id=pid)
    assert env.store.list_cases() == []


def test_approved_run_needs_a_known_ruleset(env):
    with pytest.raises(Refused) as ei:
        env.run(ruleset_hash="sha256:" + "9" * 64)
    assert ei.value.code == "refused: unknown ruleset"
    assert env.count("runs") == 0


def test_approved_run_needs_the_active_ruleset(env):
    _approve(env, "h1")
    with pytest.raises(Refused) as ei:
        env.run(ruleset_hash=env.baseline_hash)  # approved once, but no longer active
    assert ei.value.code == "refused: ruleset not active"


def test_preview_run_needs_a_proposal(env):
    with pytest.raises(Refused) as ei:
        env.run(ruleset_state="UNAPPROVED", ruleset_hash="sha256:" + "8" * 64, proposal_id=None)
    assert ei.value.code == "refused: preview needs proposal"


def test_result_body_must_agree_with_its_run(env):
    rs = _rs(env, "preview")
    pid = env.proposal(rs)
    run = {"run_id": "r-x", "submission_id": None, "ruleset_hash": env.sha(rs), "ruleset_state": "UNAPPROVED",
           "proposal_id": pid, "engine_version": "1.0.0", "engine_hash": "sha256:" + "e" * 64,
           "input_hash": "sha256:" + "a" * 64, "started_by": "u-maker1"}
    lying = env.make_result("r-x", "REQ-1001", ruleset_hash=env.sha(rs), ruleset_state="APPROVED")
    with pytest.raises(ValueError):
        env.store.save_run(run, [lying], env.actor("u-maker1"), env.at())
    assert env.count("runs") == 0 and env.count("results") == 0


def test_results_must_belong_to_the_submitted_request(env):
    sid = env.submit("REQ-1001")
    with pytest.raises(Refused) as ei:
        env.run("REQ-1002", submission_id=sid)
    assert ei.value.code == "refused: submission mismatch"
    assert env.count("runs") == 0


def test_one_result_per_case_per_run(env):
    run = {"run_id": "r-dup", "submission_id": None, "ruleset_hash": env.baseline_hash,
           "ruleset_state": "APPROVED", "proposal_id": None, "engine_version": "1.0.0",
           "engine_hash": "sha256:" + "e" * 64, "input_hash": "sha256:" + "a" * 64, "started_by": "u-maker1"}
    a = env.make_result("r-dup", "REQ-1001", ruleset_hash=env.baseline_hash)
    b = env.make_result("r-dup", "REQ-1001", ruleset_hash=env.baseline_hash, verdict="EXCEPTION")
    with pytest.raises((Refused, ValueError)):
        env.store.save_run(run, [a, b], env.actor("u-maker1"), env.at())
    assert env.count("runs") == 0


def test_validate_all_run_saves_every_case(env):
    run = {"run_id": "r-all", "submission_id": None, "ruleset_hash": env.baseline_hash,
           "ruleset_state": "APPROVED", "proposal_id": None, "engine_version": "1.0.0",
           "engine_hash": "sha256:" + "e" * 64, "input_hash": "sha256:" + "a" * 64, "started_by": "u-maker1"}
    results = [env.make_result("r-all", f"REQ-100{i}", ruleset_hash=env.baseline_hash) for i in range(1, 6)]
    env.store.save_run(run, results, env.actor("u-maker1"), env.at())
    assert [c["request_id"] for c in env.store.list_cases()] == [f"REQ-100{i}" for i in range(1, 6)]
    assert env.count("audit_log", "action='VALIDATION_RUN' AND object='r-all'") == 1


def test_case_customer_cannot_change_on_rerun(env):
    env.run("REQ-1001")
    run = {"run_id": "r-cust", "submission_id": None, "ruleset_hash": env.baseline_hash,
           "ruleset_state": "APPROVED", "proposal_id": None, "engine_version": "1.0.0",
           "engine_hash": "sha256:" + "e" * 64, "input_hash": "sha256:" + "a" * 64, "started_by": "u-maker1"}
    other = env.make_result("r-cust", "REQ-1001", customer_id="CUST-0000", ruleset_hash=env.baseline_hash)
    with pytest.raises(Refused) as ei:
        env.store.save_run(run, [other], env.actor("u-maker1"), env.at())
    assert ei.value.code == "refused: customer mismatch"


# --- the database alone never lets an unapproved ruleset go live (review finding) ------------

def _raw_ruleset(conn, rh, *, proposal_id=None, approved_by=None, record=None):
    conn.execute("INSERT INTO rulesets (ruleset_hash, ruleset_version, schema_version, canonical_json, proposal_id, "
                 "approved_by, approval_record, created_at) VALUES (?, 'x', '1', '{}', ?, ?, ?, "
                 "'2026-12-05T23:00:00Z')", (rh, proposal_id, approved_by, record))


def _raw_activation(conn, rh, reason, actor=None):
    conn.execute("INSERT INTO ruleset_activations (ruleset_hash, reason, actor_id, at) "
                 "VALUES (?, ?, ?, '2026-12-05T23:00:00Z')", (rh, reason, actor))


def test_db_refuses_a_second_baseline(env):
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: baseline exists$"):
            _raw_ruleset(conn, "sha256:" + "b" * 64, record='{"approvers":[{"staff_id":"A"},{"staff_id":"B"}]}')
    finally:
        conn.close()


@pytest.mark.parametrize("record", [None, "", "x", "{}", '{"approvers": []}', '{"approvers": [{"staff_id": "A"}]}',
                                    '{"approvers": "A,B"}'])
def test_db_baseline_needs_a_two_person_record(tmp_path, env, record):
    s = Store(tmp_path / "f" / "mcv.db", env.KEY, tmp_path / "f" / "head.json")
    s.migrate()
    conn = sqlite3.connect(tmp_path / "f" / "mcv.db", isolation_level=None)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: (approval record|invalid value)"):
            _raw_ruleset(conn, "sha256:" + "c" * 64, record=record)
    finally:
        conn.close()


@pytest.mark.parametrize("record", [{"approvers": []}, {"approvers": [{"staff_id": "NAC950"}]}, {"label": "x"}])
def test_store_baseline_needs_two_approvers(tmp_path, env, record):
    s = Store(tmp_path / "g" / "mcv.db", env.KEY, tmp_path / "g" / "head.json")
    s.migrate()
    with pytest.raises(ValueError):
        s.import_baseline(env.BASELINE, record, None, env.at())


def test_db_refuses_a_second_baseline_activation(env):
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: activation reason$"):
            _raw_activation(conn, env.baseline_hash, "BASELINE_IMPORT")
    finally:
        conn.close()


def test_db_refuses_reactivating_an_old_approved_ruleset(env):
    h1, _ = _approve(env, "h1")
    _approve(env, "h2")
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: stale proposal$"):
            _raw_activation(conn, h1, "APPROVED", "u-admin2")
    finally:
        conn.close()
    assert env.store.active_ruleset()["ruleset_version"] == "h2"


def test_db_refuses_reactivating_a_reverted_auto_published_ruleset(env):
    a1, _ = _auto(env, "a1")
    env.store.revert_ruleset(env.actor("u-admin1"), env.at())
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: activation reason$"):
            _raw_activation(conn, a1, "AUTO_PUBLISHED")
        with pytest.raises(sqlite3.IntegrityError, match="^refused: activation reason$"):
            _raw_activation(conn, a1, "REVERTED", "u-admin1")
    finally:
        conn.close()


def test_db_refuses_a_ruleset_for_a_rejected_proposal(env):
    rs = _rs(env, "rejected")
    pid = env.proposal(rs)
    env.store.set_proposal_state(pid, "REJECTED", "u-admin2", env.actor("u-admin2"), env.at())
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: proposal not approved$"):
            _raw_ruleset(conn, env.sha(rs), proposal_id=pid, approved_by="u-admin2")
        # as an auto-publication it is also a looser change, which that guard reports first
        with pytest.raises(sqlite3.IntegrityError,
                           match="^refused: (proposal not approved|looser change cannot auto-publish)$"):
            _raw_ruleset(conn, env.sha(rs), proposal_id=pid, approved_by=None)
    finally:
        conn.close()


def test_db_refuses_a_ruleset_approved_by_someone_other_than_the_reviewer(env):
    rs = _rs(env, "approved")
    pid = env.proposal(rs, author="u-checker1")
    env.store.set_proposal_state(pid, "APPROVED", "u-admin2", env.actor("u-admin2"), env.at())
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: proposal not approved$"):
            _raw_ruleset(conn, env.sha(rs), proposal_id=pid, approved_by="u-admin1")
    finally:
        conn.close()
