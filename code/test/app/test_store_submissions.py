"""Maker intake: idempotent submissions and raw snapshots (test 4)."""

from __future__ import annotations

import copy

import pytest

from mcv.store import Conflict, Refused


def _sub(env, **over):
    sub = {"submission_id": "S-0001", "request_id": "REQ-1001", "customer_id": "CUST-9001",
           "submitted_by": "u-maker1", "requestor_staff_id": "NAC101", "approver_staff_id": "NAC900"}
    sub.update(over)
    return sub


def test_first_submission_is_created_and_audited(env):
    row, created = env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    assert created is True
    assert row["submission_id"] == "S-0001"
    assert row["snapshot_hash"].startswith("sha256:")
    assert len(row["fields"]) == 3
    assert env.count("audit_log", "action='SUBMITTED' AND object='REQ-1001'") == 1


def test_repeat_submission_returns_existing_row_and_writes_nothing(env):
    first, _ = env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    head = env.store.chain_head()
    again, created = env.store.save_submission(_sub(env), copy.deepcopy(env.FIELDS_1001),
                                               env.actor("u-maker1"), env.at())
    assert created is False
    assert again == first
    assert env.count("submissions") == 1
    assert env.count("snapshot_fields") == 3
    assert env.store.chain_head() == head


def test_repeat_with_fields_in_another_order_is_the_same_submission(env):
    env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    _, created = env.store.save_submission(_sub(env), list(reversed(env.FIELDS_1001)),
                                           env.actor("u-maker1"), env.at())
    assert created is False


@pytest.mark.parametrize("change", [
    {"request_id": "REQ-1002"},
    {"customer_id": "CUST-9002"},
    {"requestor_staff_id": "NAC999"},
    {"approver_staff_id": "NAC999"},
])
def test_same_id_different_header_is_a_conflict(env, change):
    env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    with pytest.raises(Conflict):
        env.store.save_submission(_sub(env, **change), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    assert env.count("submissions") == 1


def test_same_id_different_fields_is_a_conflict(env):
    env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[0]["new_value_raw"] = "091000019"
    with pytest.raises(Conflict):
        env.store.save_submission(_sub(env), fields, env.actor("u-maker1"), env.at())
    assert env.count("snapshot_fields") == 3


def test_same_id_from_another_maker_is_a_conflict(env):
    env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    with pytest.raises(Conflict):
        env.store.save_submission(_sub(env, submitted_by="u-checker1"), env.FIELDS_1001,
                                  env.actor("u-checker1"), env.at())


def test_raw_values_are_kept_unmodified(env):
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[0]["old_value_raw"] = " 0011000015 "   # leading space, NBSP, extra zero: all kept
    fields[1]["new_value_raw"] = None
    fields[1]["action"] = "DELETE"
    env.store.save_submission(_sub(env), fields, env.actor("u-maker1"), env.at())
    conn = env.raw()
    rows = {r["line_id"]: r for r in conn.execute("SELECT * FROM snapshot_fields")}
    conn.close()
    assert rows["1"]["old_value_raw"] == " 0011000015 "
    assert rows["2"]["new_value_raw"] is None
    assert rows["1"]["source_row"] == "request_change_id 1"


def test_snapshot_hash_covers_the_fields(env):
    a, _ = env.store.save_submission(_sub(env), env.FIELDS_1001, env.actor("u-maker1"), env.at())
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[2]["new_value_raw"] = "N"
    b, _ = env.store.save_submission(_sub(env, submission_id="S-0002"), fields, env.actor("u-maker1"), env.at())
    assert a["snapshot_hash"] != b["snapshot_hash"]


@pytest.mark.parametrize("bad", [
    {"action": "CHANGE"},
    {"evidence_required": 2},
    {"second_approval": "yes"},
])
def test_invalid_field_values_are_refused(env, bad):
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[0].update(bad)
    with pytest.raises((Refused, ValueError)):
        env.store.save_submission(_sub(env), fields, env.actor("u-maker1"), env.at())
    assert env.count("submissions") == 0


def test_duplicate_line_ids_are_refused(env):
    fields = copy.deepcopy(env.FIELDS_1001)
    fields[1]["line_id"] = "1"
    with pytest.raises(ValueError):
        env.store.save_submission(_sub(env), fields, env.actor("u-maker1"), env.at())
    assert env.count("submissions") == 0


def test_empty_submission_is_refused(env):
    with pytest.raises(ValueError):
        env.store.save_submission(_sub(env), [], env.actor("u-maker1"), env.at())


@pytest.mark.parametrize("who", ["u-agent1", "u-admin1"])
def test_only_operator_people_can_submit(env, who):
    with pytest.raises(Refused) as ei:
        env.store.save_submission(_sub(env, submitted_by=who), env.FIELDS_1001, env.actor(who), env.at())
    assert ei.value.code == "refused: submitter not an operator"
    assert env.count("submissions") == 0


def test_submitter_must_be_the_actor(env):
    with pytest.raises(Refused) as ei:
        env.store.save_submission(_sub(env, submitted_by="u-maker1"), env.FIELDS_1001,
                                  env.actor("u-checker1"), env.at())
    assert ei.value.code == "refused: actor mismatch"


def test_unknown_submitter_is_refused(env):
    with pytest.raises(Refused):
        env.store.save_submission(_sub(env, submitted_by="u-nobody"), env.FIELDS_1001,
                                  {"user_id": "u-nobody", "actor_type": "person"}, env.at())


def test_header_staff_ids_are_required(env):
    with pytest.raises((Refused, ValueError)):
        env.store.save_submission(_sub(env, requestor_staff_id=None), env.FIELDS_1001,
                                  env.actor("u-maker1"), env.at())


def test_snapshot_is_frozen_once_a_run_uses_it(env):
    """A line added after the run (e.g. second_approval = 1) would silently change what was checked."""
    import sqlite3
    sid = env.submit()
    env.run(submission_id=sid)
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: submission frozen$"):
            conn.execute("INSERT INTO snapshot_fields VALUES (?, '99', 'ach_hold', 'UPDATE', 'N', 'Y', 0, 1, 'x')",
                         (sid,))
    finally:
        conn.close()
