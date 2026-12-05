"""Schema, pragmas, append-only triggers and the answer-column rule (tests 1, 2, 10)."""

from __future__ import annotations

import os
import re
import sqlite3
import stat
from pathlib import Path

import pytest

from mcv.store import db as store_db

APPEND_ONLY = [
    "users", "submissions", "snapshot_fields", "rulesets", "ruleset_activations",
    "runs", "results", "findings", "decisions", "audit_log",
]
ALL_TABLES = set(APPEND_ONLY) | {"cases", "proposals"}


def _filled(env):
    """Put at least one row in every table."""
    rh = env.decidable(verdict="EXCEPTION",
                       findings=[{"field": "settlement_routing", "code": "VALUE_MISMATCH"}])
    env.decide(rh, note="checked with the requestor")
    env.proposal({**env.BASELINE, "ruleset_version": "p1"})
    return rh


# --- 1. migrate ---------------------------------------------------------------

def test_migrate_twice_is_harmless_and_keeps_data(env):
    _filled(env)
    before = {t: env.count(t) for t in ALL_TABLES}
    env.store.migrate()
    env.store.migrate()
    assert {t: env.count(t) for t in ALL_TABLES} == before
    assert env.store.verify().ok


def test_migrate_creates_every_table(env):
    conn = env.raw()
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert ALL_TABLES <= names


def test_connection_pragmas(env):
    conn = store_db.connect(env.db_path)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    finally:
        conn.close()


def test_db_file_is_private(env):
    mode = stat.S_IMODE(os.stat(env.db_path).st_mode)
    assert mode & 0o077 == 0


def test_migrate_on_fresh_directory(tmp_path, env):
    from mcv.store.store import Store
    s = Store(tmp_path / "new" / "mcv.db", env.KEY, tmp_path / "new" / "head.json")
    s.migrate()
    assert s.verify().ok
    assert s.chain_head() == (0, "genesis")


@pytest.mark.parametrize("bad", [b"", b"short", "a-string-key-that-is-long-enough-000"])
def test_store_refuses_weak_or_wrong_type_key(tmp_path, bad):
    from mcv.store.store import Store
    with pytest.raises(ValueError):
        Store(tmp_path / "mcv.db", bad, tmp_path / "head.json")


# --- 2. append-only tables -----------------------------------------------------

@pytest.mark.parametrize("table", APPEND_ONLY)
def test_append_only_refuses_update(env, table):
    _filled(env)
    conn = env.raw()
    try:
        col = conn.execute(f"PRAGMA table_info({table})").fetchall()[1][1]
        with pytest.raises(sqlite3.IntegrityError, match=f"^append-only: {table}$"):
            conn.execute(f"UPDATE {table} SET {col} = {col}")
    finally:
        conn.close()


@pytest.mark.parametrize("table", APPEND_ONLY)
def test_append_only_refuses_delete(env, table):
    _filled(env)
    conn = env.raw()
    try:
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0
        with pytest.raises(sqlite3.IntegrityError, match=f"^append-only: {table}$"):
            conn.execute(f"DELETE FROM {table}")
    finally:
        conn.close()


@pytest.mark.parametrize("table", ["cases", "proposals"])
def test_mutable_tables_refuse_delete(env, table):
    _filled(env)
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: delete not allowed$"):
            conn.execute(f"DELETE FROM {table}")
    finally:
        conn.close()


@pytest.mark.parametrize("col,value", [("request_id", "REQ-9999"), ("customer_id", "CUST-0000")])
def test_cases_fixed_columns(env, col, value):
    _filled(env)
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="^refused: case columns fixed$"):
            conn.execute(f"UPDATE cases SET {col} = ?", (value,))
    finally:
        conn.close()


@pytest.mark.parametrize("col", ["author_id", "author_type", "base_ruleset_hash", "proposed_ruleset_hash",
                                 "proposed_json", "changes_json", "direction", "created_at"])
def test_proposals_fixed_columns(env, col):
    _filled(env)
    conn = env.raw()
    try:
        new = {"author_id": "u-admin2", "author_type": "agent", "direction": "STRICTER"}.get(col, "x")
        with pytest.raises(sqlite3.IntegrityError, match="^refused: proposal columns fixed$"):
            conn.execute(f"UPDATE proposals SET {col} = ?", (new,))
    finally:
        conn.close()


def test_trigger_refusal_surfaces_as_refused_not_sqlite_error(env):
    """Through the Store, a refusal is a Refused with the stable code; never a raw sqlite3 error."""
    from mcv.store import Refused
    rh = env.decidable()
    with pytest.raises(Refused) as ei:
        env.decide(rh, checker="u-requestor101")
    assert ei.value.code == "refused: separation of duty"
    assert not isinstance(ei.value, sqlite3.Error)


# --- 10. answer columns ----------------------------------------------------------

FORBIDDEN = re.compile(r"^(request_status|requestor_name|scenario_.*)$", re.IGNORECASE)


def test_no_answer_columns_in_live_schema(env):
    conn = env.raw()
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        cols = {(t, r[1]) for t in tables for r in conn.execute(f"PRAGMA table_info({t})")}
    finally:
        conn.close()
    assert cols
    assert [c for c in cols if FORBIDDEN.match(c[1])] == []


def test_no_answer_columns_in_schema_file():
    sql = (Path(store_db.__file__).with_name("schema.sql")).read_text(encoding="utf-8")
    for word in ("request_status", "requestor_name", "scenario_"):
        assert word not in sql.lower()


# --- REPLACE must not get around append-only (review finding) ------------------------------
# INSERT OR REPLACE deletes the conflicting row without firing DELETE triggers unless
# recursive_triggers is on, so every table refuses a conflicting insert outright.

@pytest.mark.parametrize("table", APPEND_ONLY)
def test_insert_or_replace_cannot_rewrite_append_only_rows(env, table):
    _filled(env)
    conn = env.raw()  # a plain connection: recursive_triggers is OFF here
    try:
        before = [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")]
        with pytest.raises(sqlite3.IntegrityError, match=f"^append-only: {table}$"):
            conn.execute(f"INSERT OR REPLACE INTO {table} SELECT * FROM {table} LIMIT 1")
        assert [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")] == before
    finally:
        conn.close()


@pytest.mark.parametrize("table,code", [("cases", "refused: case exists"),
                                        ("proposals", "refused: proposal exists")])
def test_insert_or_replace_cannot_rewrite_mutable_rows(env, table, code):
    _filled(env)
    conn = env.raw()
    try:
        with pytest.raises(sqlite3.IntegrityError, match=f"^{code}$"):
            conn.execute(f"INSERT OR REPLACE INTO {table} SELECT * FROM {table} LIMIT 1")
    finally:
        conn.close()


def test_replace_of_an_audit_row_by_entry_is_refused(env):
    """REPLACE with a new seq but an existing entry would silently delete that row."""
    _filled(env)
    seq, entry = env.store.chain_head()
    conn = env.raw()
    try:
        row2 = conn.execute("SELECT entry FROM audit_log WHERE seq = 2").fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError, match="^append-only: audit_log$"):
            conn.execute("INSERT OR REPLACE INTO audit_log VALUES (?,?,?,?,?,?,?,?,?)",
                         (seq + 1, "2026-12-05T23:00:00Z", None, "system", "STARTUP", "x",
                          "sha256:" + "0" * 64, entry, row2))
        assert [r[0] for r in conn.execute("SELECT seq FROM audit_log ORDER BY seq")] == list(range(1, seq + 1))
    finally:
        conn.close()


def test_store_connections_turn_on_recursive_triggers(env):
    conn = store_db.connect(env.db_path)
    try:
        assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 1
    finally:
        conn.close()
