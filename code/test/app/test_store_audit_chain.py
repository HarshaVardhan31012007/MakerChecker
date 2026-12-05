"""The HMAC audit chain and its head file (test 3)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import sqlite3
import stat
import string
import tempfile
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from mcv.store import audit
from mcv.store.store import Store

PROMPT_ACTIONS = {
    "SUBMITTED", "VALIDATION_RUN", "RESULT_OPENED", "DECISION_RECORDED", "ACTION_REFUSED",
    "RULE_PROPOSED", "RULE_REPLAYED", "RULE_APPROVED", "RULE_REJECTED", "RULE_AUTO_PUBLISHED", "RULE_REVERTED",
    "RULESET_IMPORTED", "RULESET_REFUSED",
    "SIGN_IN", "SIGN_OUT", "SIGN_IN_FAILED",
    "INPUT_LOADED", "AGENT_ACTION", "STARTUP", "SELFTEST", "CHAIN_VERIFIED",
}
TEXT_FIELDS = ["at", "actor_id", "actor_type", "action", "object", "details_hash", "prev", "entry"]


def _busy_chain(env) -> int:
    """A chain with every kind of writer in it; returns its length."""
    rh = env.decidable(verdict="EXCEPTION",
                       findings=[{"field": "settlement_routing", "code": "VALUE_MISMATCH"}])
    env.decide(rh, note="looked at the source document")
    env.store.append_audit(env.actor("u-checker2"), "SIGN_IN", "checker2", {"ip": "127.0.0.1"}, env.at())
    env.store.append_audit(None, "STARTUP", "app", {"step": "selftest", "ok": True}, env.at())
    return env.store.chain_head()[0]


def _copy(env, dest_dir: Path) -> tuple[Path, Path]:
    """Copy the DB (WAL-safe, via the backup API) and the head file into dest_dir."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    db_copy, head_copy = dest_dir / "mcv.db", dest_dir / "chain_head.json"
    src, dst = sqlite3.connect(env.db_path), sqlite3.connect(db_copy)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    shutil.copy2(env.head_path, head_copy)
    return db_copy, head_copy


def _tamper_conn(db_copy: Path) -> sqlite3.Connection:
    """Open the copy with triggers dropped and checks/FKs off, as an attacker with file access would."""
    conn = sqlite3.connect(db_copy, isolation_level=None)
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("PRAGMA ignore_check_constraints=ON")
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
        conn.execute(f'DROP TRIGGER "{name}"')
    return conn


# --- the chain formula is exactly the prompt's --------------------------------------

def test_entries_follow_the_prompt_formula(env):
    _busy_chain(env)
    conn = env.raw()
    rows = conn.execute("SELECT * FROM audit_log ORDER BY seq").fetchall()
    conn.close()
    prev = "genesis"
    for i, r in enumerate(rows, start=1):
        assert r["seq"] == i
        assert r["prev"] == prev
        record = {k: r[k] for k in ("seq", "at", "actor_id", "actor_type", "action", "object", "details_hash")}
        canon = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        expect = "hmac:" + hmac.new(env.KEY, prev.encode() + canon, hashlib.sha256).hexdigest()
        assert r["entry"] == expect
        prev = r["entry"]


def test_details_hash_is_sha256_of_canonical_details(env):
    details = {"b": [1, "two"], "a": "é", "n": None}
    seq = env.store.append_audit(None, "STARTUP", "app", details, env.at())
    conn = env.raw()
    got = conn.execute("SELECT details_hash FROM audit_log WHERE seq=?", (seq,)).fetchone()[0]
    conn.close()
    assert got == env.sha(details)
    assert audit.details_hash(details) == got


def test_decision_audit_carries_note_hash_not_note(env):
    note = "UNIQUE-NOTE-TEXT the routing number was confirmed by phone"
    rh = env.decidable(verdict="EXCEPTION", findings=[{"field": "settlement_routing", "code": "VALUE_MISMATCH"}])
    env.decide(rh, note=note)
    conn = env.raw()
    row = conn.execute("SELECT * FROM audit_log WHERE action='DECISION_RECORDED'").fetchone()
    dec = conn.execute("SELECT * FROM decisions").fetchone()
    conn.close()
    assert dec["audit_seq"] == row["seq"]
    assert all(note not in str(row[k]) for k in row.keys())
    expect = {"result_hash": rh, "decision": "APPROVE", "checker_staff_id": "NAC905",
              "note_hash": "sha256:" + hashlib.sha256(note.encode("utf-8")).hexdigest()}
    assert row["details_hash"] == env.sha(expect)


def test_audit_actions_are_a_superset_of_the_prompt_list():
    assert PROMPT_ACTIONS <= set(audit.AUDIT_ACTIONS)
    assert isinstance(audit.AUDIT_ACTIONS, frozenset)


def test_unknown_action_and_bad_timestamp_are_refused(env):
    n = env.store.chain_head()[0]
    with pytest.raises(ValueError):
        env.store.append_audit(None, "DROP_TABLES", "x", {}, env.at())
    for bad in ("2026-12-05 21:00:00", "2026-12-05T21:00:00+01:00", "yesterday", ""):
        with pytest.raises(ValueError):
            env.store.append_audit(None, "STARTUP", "x", {}, bad)
    assert env.store.chain_head()[0] == n


def test_append_audit_returns_contiguous_seq(env):
    start = env.store.chain_head()[0]
    seqs = [env.store.append_audit(None, "SELFTEST", "selftest", {"i": i}, env.at()) for i in range(5)]
    assert seqs == list(range(start + 1, start + 6))


# --- DB-level guards on the chain ------------------------------------------------------

def test_db_refuses_out_of_order_seq_and_broken_prev(env):
    seq, entry = env.store.chain_head()
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: audit seq$"):
            conn.execute("INSERT INTO audit_log VALUES (?,?,?,?,?,?,?,?,?)",
                         (seq + 2, "2026-12-05T22:00:00Z", None, "system", "STARTUP", "x",
                          "sha256:" + "0" * 64, entry, "hmac:" + "0" * 64))
        with pytest.raises(sqlite3.IntegrityError, match="^refused: audit prev$"):
            conn.execute("INSERT INTO audit_log VALUES (?,?,?,?,?,?,?,?,?)",
                         (seq + 1, "2026-12-05T22:00:00Z", None, "system", "STARTUP", "x",
                          "sha256:" + "0" * 64, "hmac:" + "f" * 64, "hmac:" + "0" * 64))
    finally:
        conn.close()


def test_db_refuses_actor_type_that_does_not_match_the_user(env):
    from mcv.store import Refused
    with pytest.raises(Refused) as ei:
        env.store.append_audit({"user_id": "u-agent1", "actor_type": "person"}, "AGENT_ACTION", "x", {}, env.at())
    assert ei.value.code == "refused: audit actor"
    assert env.store.verify().ok


# --- verify(): healthy chains ----------------------------------------------------------

def test_fresh_chain_verifies(env):
    n = _busy_chain(env)
    rep = env.store.verify()
    assert rep.ok and rep.problem is None
    assert rep.checked == n
    ok, checked, problem = rep  # a plain (ok, checked, problem) triple
    assert (ok, checked, problem) == (True, n, None)


def test_empty_store_verifies(tmp_path, env):
    s = Store(tmp_path / "empty" / "mcv.db", env.KEY, tmp_path / "empty" / "head.json")
    s.migrate()
    assert tuple(s.verify()) == (True, 0, None)


def test_chain_head_matches_head_file(env):
    _busy_chain(env)
    seq, entry = env.store.chain_head()
    head = json.loads(env.head_path.read_text())
    assert head["seq"] == seq and head["entry"] == entry


def test_head_file_is_0600_and_written_atomically(env):
    _busy_chain(env)
    assert stat.S_IMODE(os.stat(env.head_path).st_mode) == 0o600
    leftovers = [p.name for p in env.head_path.parent.iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []


def test_head_behind_the_db_is_not_tampering(env):
    """A crash between COMMIT and the head write leaves the head one step behind: still OK."""
    _busy_chain(env)
    conn = env.raw()
    seq, entry = conn.execute("SELECT seq, entry FROM audit_log ORDER BY seq DESC LIMIT 1 OFFSET 1").fetchone()
    conn.close()
    head = json.loads(env.head_path.read_text())
    head.update(seq=seq, entry=entry)
    env.head_path.write_text(json.dumps(head))
    assert env.store.verify().ok


def test_head_is_never_moved_backwards(env):
    _busy_chain(env)
    seq, entry = env.store.chain_head()
    audit.write_head(env.head_path, 1, "hmac:" + "0" * 64, audit.key_id(env.KEY))  # an older writer finishing late
    head = json.loads(env.head_path.read_text())
    assert (head["seq"], head["entry"]) == (seq, entry)


# --- verify(): every kind of damage ----------------------------------------------------

def test_wrong_key_is_caught(env):
    _busy_chain(env)
    rep = env.new_store(env.OTHER_KEY).verify()
    assert not rep.ok
    assert rep.problem.startswith("wrong key")


def test_wrong_key_is_caught_even_without_key_id_in_head(env):
    _busy_chain(env)
    head = json.loads(env.head_path.read_text())
    head.pop("key_id")
    env.head_path.write_text(json.dumps(head))
    rep = env.new_store(env.OTHER_KEY).verify()
    assert not rep.ok and "seq 1" in rep.problem


def test_deleted_tail_is_caught_via_head_file(env, tmp_path):
    n = _busy_chain(env)
    db_copy, head_copy = _copy(env, tmp_path / "tail")
    conn = _tamper_conn(db_copy)
    conn.execute("DELETE FROM audit_log WHERE seq > ?", (n - 2,))
    conn.close()
    rep = Store(db_copy, env.KEY, head_copy).verify()
    assert not rep.ok
    assert rep.problem.startswith("tail deleted")
    assert rep.checked == n - 2


def test_whole_log_deleted_is_caught(env, tmp_path):
    _busy_chain(env)
    db_copy, head_copy = _copy(env, tmp_path / "wipe")
    conn = _tamper_conn(db_copy)
    conn.execute("DELETE FROM audit_log")
    conn.close()
    rep = Store(db_copy, env.KEY, head_copy).verify()
    assert not rep.ok and rep.problem.startswith("tail deleted")


def test_missing_head_file_is_caught(env):
    _busy_chain(env)
    env.head_path.unlink()
    rep = env.store.verify()
    assert not rep.ok and rep.problem.startswith("head missing")


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"seq": "x", "entry": 1}'])
def test_unreadable_head_file_is_caught(env, content):
    _busy_chain(env)
    env.head_path.write_text(content)
    rep = env.store.verify()
    assert not rep.ok and rep.problem.startswith("head unreadable")


def test_head_mismatch_is_caught(env):
    _busy_chain(env)
    head = json.loads(env.head_path.read_text())
    head["entry"] = "hmac:" + "0" * 64
    env.head_path.write_text(json.dumps(head))
    rep = env.store.verify()
    assert not rep.ok and rep.problem.startswith("head mismatch")


def test_gap_in_seq_is_caught(env, tmp_path):
    _busy_chain(env)
    db_copy, head_copy = _copy(env, tmp_path / "gap")
    conn = _tamper_conn(db_copy)
    conn.execute("DELETE FROM audit_log WHERE seq = 3")
    conn.close()
    rep = Store(db_copy, env.KEY, head_copy).verify()
    assert not rep.ok and rep.problem.startswith("gap")
    assert rep.checked == 2


def test_rewritten_chain_without_key_is_caught(env, tmp_path):
    """An attacker who rewrites a row and recomputes the chain with a guessed key still fails."""
    _busy_chain(env)
    db_copy, head_copy = _copy(env, tmp_path / "rewrite")
    conn = _tamper_conn(db_copy)
    rows = conn.execute("SELECT seq, at, actor_id, actor_type, action, object, details_hash FROM audit_log "
                        "ORDER BY seq").fetchall()
    prev = "genesis"
    for r in rows:
        rec = dict(zip(("seq", "at", "actor_id", "actor_type", "action", "object", "details_hash"), r))
        if rec["action"] == "DECISION_RECORDED":
            rec["details_hash"] = "sha256:" + "0" * 64
        entry = audit.compute_entry(env.OTHER_KEY, prev, rec)
        conn.execute("UPDATE audit_log SET details_hash=?, prev=?, entry=? WHERE seq=?",
                     (rec["details_hash"], prev, entry, rec["seq"]))
        prev = entry
    conn.close()
    rep = Store(db_copy, env.KEY, head_copy).verify()
    assert not rep.ok


@settings(max_examples=80, deadline=None, database=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(data=st.data())
def test_any_single_byte_change_in_any_field_is_caught(env, data):
    if env.store.chain_head()[0] < 5:
        _busy_chain(env)
    n = env.store.chain_head()[0]
    seq = data.draw(st.integers(1, n), label="seq")
    field = data.draw(st.sampled_from(TEXT_FIELDS + ["seq"]), label="field")
    with tempfile.TemporaryDirectory(dir=env.tmp_path) as d:
        db_copy, head_copy = _copy(env, Path(d))
        conn = _tamper_conn(db_copy)
        if field == "seq":
            new_seq = data.draw(st.integers(n + 1, n + 1000) | st.integers(-1000, 0), label="new_seq")
            conn.execute("UPDATE audit_log SET seq=? WHERE seq=?", (new_seq, seq))
        else:
            old = conn.execute(f"SELECT {field} FROM audit_log WHERE seq=?", (seq,)).fetchone()[0]
            if old is None:
                new = data.draw(st.sampled_from(string.printable.strip()), label="new")
            else:
                pos = data.draw(st.integers(0, len(old) - 1), label="pos")
                choices = [c for c in string.ascii_letters + string.digits + ":-_" if c != old[pos]]
                c = data.draw(st.sampled_from(choices), label="char")
                new = old[:pos] + c + old[pos + 1:]
                assert new != old and len(new.encode()) == len(old.encode())
            conn.execute(f"UPDATE audit_log SET {field}=? WHERE seq=?", (new, seq))
        conn.close()
        rep = Store(db_copy, env.KEY, head_copy).verify()
        assert not rep.ok, (seq, field)
        assert rep.problem


@settings(max_examples=40, deadline=None, database=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(details=st.dictionaries(st.text(max_size=8), st.one_of(st.none(), st.integers(), st.text(max_size=20),
                                                               st.booleans()), max_size=5))
def test_any_details_round_trip_through_the_chain(env, details):
    env.store.append_audit(None, "AGENT_ACTION", "obj", details, env.at())
    assert env.store.verify().ok
