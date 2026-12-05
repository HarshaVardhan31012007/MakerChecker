"""Decisions: every refusal, counting, status, atomicity and concurrency (tests 5, 6, 7)."""

from __future__ import annotations

import sqlite3
import threading

import pytest

from mcv.store import Refused
from mcv.store.store import Store

EXC = [{"field": "settlement_routing", "code": "VALUE_MISMATCH"}]


def _case_status(env, request_id="REQ-1001"):
    conn = env.raw()
    try:
        return conn.execute("SELECT status FROM cases WHERE request_id=?", (request_id,)).fetchone()[0]
    finally:
        conn.close()


def _assert_refused(env, rh, code, **kw):
    """Refused with `code`; nothing written except the ACTION_REFUSED audit row."""
    decisions = env.count("decisions")
    recorded = env.count("audit_log", "action='DECISION_RECORDED'")
    refused = env.count("audit_log", "action='ACTION_REFUSED'")
    status = _case_status(env) if env.count("cases") else None
    with pytest.raises(Refused) as ei:
        env.decide(rh, **kw)
    assert ei.value.code == code, ei.value
    assert env.count("decisions") == decisions
    assert env.count("audit_log", "action='DECISION_RECORDED'") == recorded
    assert env.count("audit_log", "action='ACTION_REFUSED'") == refused + 1
    assert ei.value.audit_seq == env.store.chain_head()[0]
    if status is not None:
        assert _case_status(env) == status
    assert env.store.verify().ok
    return ei.value


# --- the happy path -------------------------------------------------------------------

def test_single_approve_on_pass_approves_the_case(env):
    rh = env.decidable()
    assert env.decide(rh) == "APPROVED"
    assert _case_status(env) == "APPROVED"
    res = env.store.get_result(rh)
    assert res["case_status"] == "APPROVED" and res["superseded"] is False
    assert [d["checker_staff_id"] for d in res["decisions"]] == ["NAC905"]


def test_decision_row_is_tied_to_its_audit_row(env):
    rh = env.decidable()
    env.decide(rh)
    conn = env.raw()
    d = conn.execute("SELECT * FROM decisions").fetchone()
    a = conn.execute("SELECT * FROM audit_log WHERE seq=?", (d["audit_seq"],)).fetchone()
    conn.close()
    assert a["action"] == "DECISION_RECORDED" and a["object"] == "REQ-1001"
    assert a["actor_id"] == "u-checker1" and d["checker_staff_id"] == "NAC905"
    assert d["decided_at"] == a["at"]


def test_approving_an_exception_with_a_note_is_allowed(env):
    rh = env.decidable(verdict="EXCEPTION", findings=EXC)
    assert env.decide(rh, note="Confirmed with the requestor by phone") == "APPROVED"


def test_investigate_is_allowed_on_incomplete(env):
    rh = env.decidable(verdict="INCOMPLETE")
    assert env.decide(rh, decision="INVESTIGATE") == "INVESTIGATE"


# --- each refusal (test 5) ----------------------------------------------------------

def test_refused_superseded_result(env):
    sid = env.submit()
    old = env.run(submission_id=sid)
    new = env.run(submission_id=sid)
    _assert_refused(env, old, "refused: superseded result")
    assert env.store.get_result(old)["superseded"] is True
    assert env.store.get_result(new)["superseded"] is False
    assert env.decide(new) == "APPROVED"


def test_refused_unapproved_result(env):
    sid = env.submit()
    env.run(submission_id=sid)
    proposed = {**env.BASELINE, "ruleset_version": "preview"}
    pid = env.proposal(proposed)
    preview = env.run(submission_id=sid, ruleset_state="UNAPPROVED", ruleset_hash=env.sha(proposed),
                      proposal_id=pid)
    _assert_refused(env, preview, "refused: unapproved result")
    _assert_refused(env, preview, "refused: unapproved result", decision="INVESTIGATE")
    res = env.store.get_result(preview)
    assert res["preview"] is True and res["ruleset_state"] == "UNAPPROVED"


def test_refused_approve_on_incomplete(env):
    rh = env.decidable(verdict="INCOMPLETE")
    _assert_refused(env, rh, "refused: approve incomplete")
    _assert_refused(env, rh, "refused: approve incomplete", note="I looked at it anyway")


BLANK_NOTES = [None, "", "   ", "\n\t ", "\u00a0", "\u200b", "\ufeff", "\u3000", "\u2028", "\u2029", "\u0085",
               "\u2060", "\u200d", "\u180e", "\u1680", "\u202f", "\u205f", " \u200b\u00a0\u3000 "]


@pytest.mark.parametrize("note", BLANK_NOTES)
def test_refused_exception_approval_without_note(env, note):
    rh = env.decidable(verdict="EXCEPTION", findings=EXC)
    _assert_refused(env, rh, "refused: exception needs note", note=note)


def test_refused_when_case_is_not_pending(env):
    rh = env.decidable(required_checkers=2)
    assert env.decide(rh, checker="u-checker1", decision="INVESTIGATE") == "INVESTIGATE"
    _assert_refused(env, rh, "refused: case not pending", checker="u-checker2")
    _assert_refused(env, rh, "refused: case not pending", checker="u-checker2", decision="INVESTIGATE")


def test_refused_when_case_is_already_approved(env):
    rh = env.decidable()
    env.decide(rh)
    _assert_refused(env, rh, "refused: case not pending", checker="u-checker2")


def test_refused_when_run_has_no_submission(env):
    rh = env.run()  # validate --all style: no Maker submission
    _assert_refused(env, rh, "refused: no submission")


@pytest.mark.parametrize("checker,why", [
    ("u-requestor101", "requestor"),
    ("u-approver0", "approver"),
    ("u-maker1", "submitter"),
])
def test_refused_separation_of_duty(env, checker, why):
    rh = env.decidable()
    _assert_refused(env, rh, "refused: separation of duty", checker=checker)
    _assert_refused(env, rh, "refused: separation of duty", checker=checker, decision="INVESTIGATE")


def test_separation_of_duty_ignores_case_in_header_ids(env):
    rh = env.decidable(requestor="nac905")
    _assert_refused(env, rh, "refused: separation of duty", checker="u-checker1")


@pytest.mark.parametrize("staff", [" NAC905", "NAC905 ", "\tNAC905", "NAC905\u00a0", "NAC 905", "NAC905\u200b",
                                   "NAC9O5\u0410", "", "N" * 33])
@pytest.mark.parametrize("column", ["requestor", "approver"])
def test_header_staff_ids_must_be_canonical(env, staff, column):
    """Whitespace or look-alike characters in a header ID would slip past the duty check, so intake refuses them."""
    with pytest.raises((Refused, ValueError)):
        env.submit(**{column: staff})
    assert env.count("submissions") == 0


@pytest.mark.parametrize("staff", ["NAC905 ", "\tNAC999", "NAC\u00a0999", ""])
def test_account_staff_ids_must_be_canonical(env, staff):
    user = {"user_id": "u-x", "username": "x", "staff_id": staff, "role": "OPERATOR", "password_hash": "h"}
    with pytest.raises((Refused, ValueError)):
        env.store.seed_users([user], env.at())
    assert env.store.get_user(user_id="u-x") is None


def test_separation_of_duty_covers_every_submission_of_the_request(env):
    """maker1 submits; someone else re-submits and that run becomes latest; maker1 is still refused."""
    env.submit(submitted_by="u-maker1")
    sid2 = env.submit(submitted_by="u-checker2")
    rh = env.run(submission_id=sid2, started_by="u-checker2")
    _assert_refused(env, rh, "refused: separation of duty", checker="u-maker1")
    _assert_refused(env, rh, "refused: separation of duty", checker="u-checker2")
    assert env.decide(rh, checker="u-checker1") == "APPROVED"


def test_separation_of_duty_covers_header_ids_of_every_submission(env):
    env.submit(requestor="NAC905")                     # an earlier submission named checker1 as requestor
    sid2 = env.submit(requestor="NAC101")
    rh = env.run(submission_id=sid2)
    _assert_refused(env, rh, "refused: separation of duty", checker="u-checker1")


def test_refused_agent_decision(env):
    rh = env.decidable()
    _assert_refused(env, rh, "refused: agent cannot decide", checker="u-agent1")


def test_refused_admin_decision(env):
    rh = env.decidable()
    _assert_refused(env, rh, "refused: admin cannot decide", checker="u-admin1")


def test_refused_staff_id_that_is_not_the_checkers(env):
    rh = env.decidable()
    with pytest.raises(Refused) as ei:
        env.store.record_decision({"result_hash": rh, "checker_id": "u-checker1", "checker_staff_id": "NAC906",
                                   "decision": "APPROVE"}, env.actor("u-checker1"), env.at())
    assert ei.value.code == "refused: staff id mismatch"
    assert env.count("decisions") == 0


def test_refused_deciding_as_someone_else(env):
    rh = env.decidable()
    with pytest.raises(Refused) as ei:
        env.store.record_decision({"result_hash": rh, "checker_id": "u-checker1", "decision": "APPROVE"},
                                  env.actor("u-checker2"), env.at())
    assert ei.value.code == "refused: actor mismatch"
    assert env.count("decisions") == 0


def test_refused_unknown_result(env):
    env.decidable()
    _assert_refused(env, "sha256:" + "0" * 64, "refused: unknown result")


def test_refused_system_actor_decision(env):
    rh = env.decidable()
    with pytest.raises(Refused):
        env.store.record_decision({"result_hash": rh, "checker_id": "u-checker1", "decision": "APPROVE"},
                                  None, env.at())
    assert env.count("decisions") == 0


def test_invalid_decision_word_is_refused(env):
    rh = env.decidable()
    with pytest.raises((Refused, ValueError)):
        env.decide(rh, decision="AUTO_APPROVE")
    assert env.count("decisions") == 0


# --- the triggers hold even when the Store is bypassed ----------------------------------

def test_raw_insert_bypassing_the_store_is_still_refused(env):
    rh = env.decidable()
    seq = env.store.append_audit(env.actor("u-requestor101"), "DECISION_RECORDED", "REQ-1001", {}, env.at())
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: separation of duty$"):
            conn.execute("INSERT INTO decisions (result_hash, checker_id, checker_staff_id, decision, note, "
                         "audit_seq, decided_at) VALUES (?,?,?,?,?,?,?)",
                         (rh, "u-requestor101", "NAC101", "APPROVE", None, seq, "2026-12-05T23:00:00Z"))
    finally:
        conn.close()


def test_decision_must_link_to_a_decision_audit_row(env):
    rh = env.decidable()
    seq = env.store.append_audit(env.actor("u-checker1"), "RESULT_OPENED", "REQ-1001", {}, env.at())
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: audit link$"):
            conn.execute("INSERT INTO decisions (result_hash, checker_id, checker_staff_id, decision, note, "
                         "audit_seq, decided_at) VALUES (?,?,?,?,?,?,?)",
                         (rh, "u-checker1", "NAC905", "APPROVE", None, seq, "2026-12-05T23:00:00Z"))
    finally:
        conn.close()


@pytest.mark.parametrize("status,code", [
    ("APPROVED", "refused: not enough approvals"),
    ("INVESTIGATE", "refused: no investigate decision"),
])
def test_case_status_cannot_be_set_without_decisions(env, status, code):
    env.decidable()
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match=f"^{code}$"):
            conn.execute("UPDATE cases SET status=?", (status,))
    finally:
        conn.close()


def test_decided_case_cannot_be_reopened_without_a_new_result(env):
    rh = env.decidable()
    env.decide(rh)
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: case already decided$"):
            conn.execute("UPDATE cases SET status='PENDING'")
    finally:
        conn.close()


# --- counting --------------------------------------------------------------------------

def test_same_staff_id_twice_counts_once(env):
    rh = env.decidable(required_checkers=2)
    assert env.decide(rh, checker="u-checker1") == "PENDING"
    _assert_refused(env, rh, "refused: duplicate decision", checker="u-checker1")
    assert _case_status(env) == "PENDING"
    assert env.count("decisions") == 1
    assert env.store.list_cases()[0]["approvals"] == 1


def test_two_checkers_needed_when_required_is_two(env):
    rh = env.decidable(required_checkers=2)
    assert env.decide(rh, checker="u-checker1") == "PENDING"
    assert _case_status(env) == "PENDING"
    assert env.decide(rh, checker="u-checker2") == "APPROVED"
    assert _case_status(env) == "APPROVED"


def test_one_investigate_makes_the_case_investigate(env):
    rh = env.decidable(required_checkers=2)
    assert env.decide(rh, checker="u-checker1") == "PENDING"
    assert env.decide(rh, checker="u-checker2", decision="INVESTIGATE") == "INVESTIGATE"
    assert _case_status(env) == "INVESTIGATE"


def test_second_approval_flag_cannot_be_waived(env):
    import copy
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[0]["second_approval"] = 1
    sid = env.submit(fields=fields)
    with pytest.raises(Refused) as ei:
        env.run(submission_id=sid, required_checkers=1)
    assert ei.value.code == "refused: second approval waived"
    rh = env.run(submission_id=sid, required_checkers=2)
    assert env.decide(rh) == "PENDING"


def test_rerun_after_approval_needs_a_new_decision(env):
    sid = env.submit()
    old = env.run(submission_id=sid)
    assert env.decide(old) == "APPROVED"
    new = env.run(submission_id=sid)
    assert _case_status(env) == "PENDING"
    assert env.store.get_result(old)["superseded"] is True
    cases = env.store.list_cases()
    assert cases[0]["latest_result_hash"] == new and cases[0]["approvals"] == 0


# --- atomicity (test 6) ------------------------------------------------------------------

def test_crash_after_insert_before_commit_leaves_nothing(env, monkeypatch):
    rh = env.decidable()
    head = env.store.chain_head()
    head_file = env.head_path.read_bytes()

    def crash(*a, **k):
        raise RuntimeError("simulated crash after the decision insert")

    monkeypatch.setattr(Store, "_set_case_status", crash)
    with pytest.raises(RuntimeError, match="simulated crash"):
        env.decide(rh)
    assert env.count("decisions") == 0
    assert env.count("audit_log", "action='DECISION_RECORDED'") == 0
    assert env.count("audit_log", "action='ACTION_REFUSED'") == 0
    assert env.store.chain_head() == head
    assert env.head_path.read_bytes() == head_file
    assert _case_status(env) == "PENDING"
    assert env.store.verify().ok
    monkeypatch.undo()
    assert env.decide(rh) == "APPROVED"


# --- concurrency (test 7) ----------------------------------------------------------------

def _race(env, attempts):
    """Run (checker, decision) attempts at the same moment, each on its own Store and connection.

    Returns each attempt's status string or Refused. Any other exception fails the test with its
    real cause; the barrier times out and threads are daemons, so a failure can never hang pytest.
    """
    rh, jobs = attempts
    barrier = threading.Barrier(len(jobs), timeout=10)
    out: list = [None] * len(jobs)
    errors: list = []

    def go(i, checker, decision):
        try:
            store = env.new_store()
            barrier.wait()
            out[i] = store.record_decision({"result_hash": rh, "checker_id": checker, "decision": decision},
                                           env.actor(checker), f"2026-12-05T23:00:{i:02d}Z")
        except Refused as r:
            out[i] = r
        except BaseException as exc:  # noqa: BLE001 - reported below with its traceback text
            errors.append((checker, repr(exc)))
            barrier.abort()

    threads = [threading.Thread(target=go, args=(i, c, d), daemon=True) for i, (c, d) in enumerate(jobs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not any(t.is_alive() for t in threads), "a racing decision did not finish"
    assert errors == []
    assert all(o is not None for o in out)
    return out


def test_two_checkers_at_once_both_count(env):
    rh = env.decidable(required_checkers=2)
    out = _race(env, (rh, [("u-checker1", "APPROVE"), ("u-checker2", "APPROVE")]))
    assert sorted(out) == ["APPROVED", "PENDING"]
    assert _case_status(env) == "APPROVED"
    assert env.count("decisions") == 2
    assert env.store.verify().ok


def test_many_racing_attempts_keep_counts_right(env):
    rh = env.decidable(required_checkers=2)
    jobs = [(c, "APPROVE") for c in ("u-checker1", "u-checker2", "u-checker3") for _ in range(3)]
    out = _race(env, (rh, jobs))
    ok = [o for o in out if isinstance(o, str)]
    refused = [o for o in out if isinstance(o, Refused)]
    assert len(ok) == 2 and len(refused) == 7
    assert {r.code for r in refused} <= {"refused: case not pending", "refused: duplicate decision"}
    assert _case_status(env) == "APPROVED"
    conn = env.raw()
    staff = [r[0] for r in conn.execute("SELECT checker_staff_id FROM decisions")]
    seqs = [r[0] for r in conn.execute("SELECT seq FROM audit_log ORDER BY seq")]
    conn.close()
    assert len(staff) == len(set(staff)) == 2
    assert seqs == list(range(1, len(seqs) + 1))
    assert env.count("audit_log", "action='DECISION_RECORDED'") == 2
    rep = env.store.verify()
    assert rep.ok, rep
    assert env.store.chain_head()[0] == rep.checked


def test_approve_racing_investigate_always_ends_investigate(env):
    rh = env.decidable(required_checkers=2)
    _race(env, (rh, [("u-checker1", "APPROVE"), ("u-checker2", "INVESTIGATE")]))
    assert _case_status(env) == "INVESTIGATE"
    assert env.store.verify().ok


# --- reads ------------------------------------------------------------------------------

def test_list_cases_reports_latest_result_and_counts(env):
    a = env.decidable("REQ-1001")
    b = env.decidable("REQ-1002", requestor="NAC120", approver="NAC901", required_checkers=2,
                      verdict="EXCEPTION", findings=EXC)
    env.decide(b, checker="u-checker1", note="ok")
    cases = {c["request_id"]: c for c in env.store.list_cases()}
    assert cases["REQ-1001"]["latest_result_hash"] == a and cases["REQ-1001"]["status"] == "PENDING"
    assert cases["REQ-1002"]["approvals"] == 1 and cases["REQ-1002"]["required_checkers"] == 2
    assert cases["REQ-1002"]["verdict"] == "EXCEPTION"


def test_get_result_includes_findings_and_body(env):
    rh = env.decidable(verdict="EXCEPTION", findings=EXC)
    res = env.store.get_result(rh)
    assert res["verdict"] == "EXCEPTION"
    assert res["body"]["result_hash"] == rh
    f = res["findings"][0]
    assert (f["field"], f["code"], f["expected_raw"], f["actual_raw"]) == \
        ("settlement_routing", "VALUE_MISMATCH", "121000248", "091000019")
    assert f["expected_source"] == "request_change_id 4" and f["actual_source"] == "audit_event_id 4"
    assert env.store.get_result("sha256:" + "0" * 64) is None


# --- tighter decision and case guards (review findings) --------------------------------------

def _raw_decision(env, rh, checker, staff, decision="APPROVE", audit_by=None):
    """Insert a decision on a raw connection, with a DECISION_RECORDED audit row by `audit_by`."""
    seq = env.store.append_audit(env.actor(audit_by or checker), "DECISION_RECORDED", "REQ-1001", {}, env.at())
    conn = env.raw()
    try:
        conn.execute("INSERT INTO decisions (result_hash, checker_id, checker_staff_id, decision, note, audit_seq, "
                     "decided_at) VALUES (?, ?, ?, ?, NULL, ?, '2026-12-05T23:30:00Z')",
                     (rh, checker, staff, decision, seq))
    finally:
        conn.close()


def test_duplicate_decision_has_its_own_trigger_code(env):
    rh = env.decidable(required_checkers=2)
    env.decide(rh, checker="u-checker1")
    with pytest.raises(sqlite3.IntegrityError, match="^refused: duplicate decision$"):
        _raw_decision(env, rh, "u-checker1", "NAC905")


def test_audit_link_must_be_the_deciders_own_entry(env):
    rh = env.decidable()
    with pytest.raises(sqlite3.IntegrityError, match="^refused: audit link$"):
        _raw_decision(env, rh, "u-checker1", "NAC905", audit_by="u-checker2")


def test_case_cannot_be_approved_while_an_investigate_exists(env):
    rh = env.decidable(required_checkers=1)
    _raw_decision(env, rh, "u-checker2", "NAC906", decision="INVESTIGATE")  # bypassed the status update
    _raw_decision(env, rh, "u-checker1", "NAC905", decision="APPROVE")
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: investigate decision exists$"):
            conn.execute("UPDATE cases SET status = 'APPROVED'")
    finally:
        conn.close()


def test_store_reports_investigate_when_any_investigate_exists(env):
    rh = env.decidable(required_checkers=2)
    _raw_decision(env, rh, "u-checker2", "NAC906", decision="INVESTIGATE")
    assert env.decide(rh, checker="u-checker1") == "INVESTIGATE"
    assert _case_status(env) == "INVESTIGATE"


def test_latest_cannot_move_back_to_a_reviewed_result(env):
    sid = env.submit()
    old = env.run(submission_id=sid, required_checkers=2)
    env.decide(old, checker="u-checker1")                 # one of two approvals
    env.run(submission_id=sid, required_checkers=2)       # re-run: new latest
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: result already reviewed$"):
            conn.execute("UPDATE cases SET latest_result_hash = ?, status = 'PENDING'", (old,))
    finally:
        conn.close()


def test_a_real_note_wrapped_in_invisible_characters_is_accepted(env):
    rh = env.decidable(verdict="EXCEPTION", findings=EXC)
    assert env.decide(rh, note="\u200b Confirmed by phone \u00a0") == "APPROVED"
