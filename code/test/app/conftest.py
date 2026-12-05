"""Fixtures for the store tests (Features lane).

Everything writes under pytest's tmp_path and uses a fixed test key; nothing
touches the network, the clock or /app.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from pathlib import Path

import pytest

# Until the root pytest.ini (pythonpath = code/src) lands on main, make
# `mcv` importable from here. Harmless once it exists.
_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from mcv.store import Store  # noqa: E402

TEST_KEY = b"store-test-key-0123456789abcdef!!"  # 33 bytes, test only
OTHER_KEY = b"another-test-key-0123456789abcdef"

USERS = [
    {"user_id": "u-maker1", "username": "maker1", "staff_id": "NAC800", "role": "OPERATOR"},
    {"user_id": "u-checker1", "username": "checker1", "staff_id": "NAC905", "role": "OPERATOR"},
    {"user_id": "u-checker2", "username": "checker2", "staff_id": "NAC906", "role": "OPERATOR"},
    {"user_id": "u-checker3", "username": "checker3", "staff_id": "NAC907", "role": "OPERATOR"},
    {"user_id": "u-requestor101", "username": "requestor101", "staff_id": "NAC101", "role": "OPERATOR"},
    {"user_id": "u-approver0", "username": "approver0", "staff_id": "NAC900", "role": "OPERATOR"},
    {"user_id": "u-admin1", "username": "admin1", "staff_id": "NAC950", "role": "ADMIN"},
    {"user_id": "u-admin2", "username": "admin2", "staff_id": "NAC951", "role": "ADMIN"},
    {"user_id": "u-agent1", "username": "agent1", "staff_id": "NAC960", "role": "OPERATOR", "actor_type": "agent"},
]
for _u in USERS:
    _u.setdefault("actor_type", "person")
    _u["password_hash"] = "scrypt$test$" + _u["username"]  # not a real hash; tests only

BASELINE = {
    "schema_version": "1",
    "ruleset_version": "2026-12-05.1",
    "fields": {"settlement_routing": {"normalise": ["trim", "digits_only", {"zero_pad": "9"}]}},
}
APPROVAL_RECORD = {"approvers": [{"staff_id": "NAC950"}, {"staff_id": "NAC800"}], "label": "SIMULATED"}

FIELDS_1001 = [
    {"line_id": "1", "field": "settlement_routing", "action": "UPDATE", "old_value_raw": "011000015",
     "new_value_raw": "121000248", "evidence_required": 1, "second_approval": 0, "source_row": "request_change_id 1"},
    {"line_id": "2", "field": "delivery_method", "action": "UPDATE", "old_value_raw": "Email",
     "new_value_raw": "Mail", "evidence_required": 0, "second_approval": 0, "source_row": "request_change_id 2"},
    {"line_id": "3", "field": "ach_hold", "action": "UPDATE", "old_value_raw": "N",
     "new_value_raw": "Y", "evidence_required": 0, "second_approval": 0, "source_row": "request_change_id 3"},
]


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(obj) -> str:
    return "sha256:" + hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def actor(user_id: str | None) -> dict | None:
    if user_id is None:
        return None
    u = next(u for u in USERS if u["user_id"] == user_id)
    return {"user_id": user_id, "actor_type": u["actor_type"]}


def make_result(run_id, request_id, *, verdict="PASS", required_checkers=1, customer_id=None,
                ruleset_hash, ruleset_state="APPROVED", findings=None, case_findings=None):
    """A minimal CaseResult (contract v1) with a correct result_hash."""
    fields = []
    for f in findings or []:
        fields.append({
            "contract_version": 1, "field": f["field"], "result": "EXCEPTION",
            "checks_run": ["value"], "findings": [{"code": f["code"], "rule": f["field"] + ".compare", "reason": "x"}],
            "expected": {"raw": "121000248", "normalised": "121000248", "source": "request_change_id 4"},
            "actual": {"raw": "091000019", "normalised": "091000019", "source": "audit_event_id 4"},
            "steps": [], "labels": [],
        })
    body = {
        "contract_version": 1, "run_id": run_id, "request_id": request_id,
        "customer_id": customer_id or "CUST-9" + request_id[-3:],
        "verdict": verdict, "status": "PENDING", "required_checkers": required_checkers,
        "summary": {"requested": 3, "matched": 3, "exceptions": 0 if verdict == "PASS" else 1,
                    "unrequested": 0, "documents": 1},
        "fields": fields, "case_findings": case_findings or [],
        "labels": ["SIMULATED: evidence register"], "ruleset_state": ruleset_state,
        "engine_version": "1.0.0", "engine_hash": "sha256:" + "e" * 64,
        "ruleset_version": "2026-12-05.1", "ruleset_hash": ruleset_hash,
        "input_hash": "sha256:" + "i" * 64,
    }
    body["result_hash"] = sha(body)
    return body


class Env:
    """A migrated, seeded store plus helpers that build decidable cases.

    Constants and helpers hang off this class so test modules never `import conftest`
    (which could collide with the shared code/test/conftest.py).
    """

    KEY = TEST_KEY
    OTHER_KEY = OTHER_KEY
    USERS = USERS
    BASELINE = BASELINE
    APPROVAL_RECORD = APPROVAL_RECORD
    FIELDS_1001 = FIELDS_1001
    canonical = staticmethod(canonical)
    sha = staticmethod(sha)
    actor = staticmethod(actor)
    make_result = staticmethod(make_result)

    def __init__(self, tmp_path: Path):
        self.tmp_path = tmp_path
        self.db_path = tmp_path / "data" / "mcv.db"
        self.head_path = tmp_path / "data" / "chain_head.json"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._tick = itertools.count(1)
        self._ids = itertools.count(1)
        self.store = self.new_store()
        self.store.migrate()
        self.store.seed_users(USERS, self.at())
        self.store.import_baseline(BASELINE, APPROVAL_RECORD, None, self.at())
        self.baseline_hash = sha(BASELINE)

    def new_store(self, key: bytes = TEST_KEY) -> Store:
        return Store(self.db_path, key, self.head_path)

    def at(self) -> str:
        n = next(self._tick)
        return f"2026-12-05T{20 + n // 3600:02d}:{(n // 60) % 60:02d}:{n % 60:02d}Z"

    def next_id(self, prefix: str) -> str:
        return f"{prefix}-{next(self._ids):04d}"

    def submit(self, request_id="REQ-1001", *, submitted_by="u-maker1", requestor="NAC101",
               approver="NAC900", fields=None, submission_id=None):
        sub = {
            "submission_id": submission_id or self.next_id("S"),
            "request_id": request_id, "customer_id": "CUST-9" + request_id[-3:],
            "submitted_by": submitted_by, "requestor_staff_id": requestor, "approver_staff_id": approver,
        }
        row, created = self.store.save_submission(sub, fields or FIELDS_1001, actor(submitted_by), self.at())
        return row["submission_id"]

    def run(self, request_id="REQ-1001", *, submission_id=None, verdict="PASS", required_checkers=1,
            ruleset_state="APPROVED", ruleset_hash=None, proposal_id=None, started_by="u-maker1",
            findings=None):
        run_id = self.next_id("r")
        rh = ruleset_hash or self.baseline_hash
        res = make_result(run_id, request_id, verdict=verdict, required_checkers=required_checkers,
                          customer_id="CUST-9" + request_id[-3:], ruleset_hash=rh,
                          ruleset_state=ruleset_state, findings=findings)
        run = {
            "run_id": run_id, "submission_id": submission_id, "ruleset_hash": rh,
            "ruleset_state": ruleset_state, "proposal_id": proposal_id, "engine_version": "1.0.0",
            "engine_hash": "sha256:" + "e" * 64, "input_hash": "sha256:" + "a" * 64, "started_by": started_by,
        }
        self.store.save_run(run, [res], actor(started_by), self.at())
        return res["result_hash"]

    def decidable(self, request_id="REQ-1001", **kw):
        """Submit, run under the active ruleset, return the result_hash (case PENDING)."""
        sub_kw = {k: kw.pop(k) for k in ("submitted_by", "requestor", "approver", "fields") if k in kw}
        sid = self.submit(request_id, **sub_kw)
        return self.run(request_id, submission_id=sid, **kw)

    def decide(self, result_hash, checker="u-checker1", decision="APPROVE", note=None, store=None):
        s = store or self.store
        return s.record_decision(
            {"result_hash": result_hash, "checker_id": checker, "decision": decision, "note": note},
            actor(checker), self.at())

    def proposal(self, proposed: dict, *, author="u-admin1", direction="LOOSER", base=None):
        pid = self.next_id("P")
        self.store.save_proposal({
            "proposal_id": pid, "author_id": author,
            "author_type": next(u for u in USERS if u["user_id"] == author)["actor_type"],
            "base_ruleset_hash": base or self.store.active_ruleset()["ruleset_hash"],
            "proposed": proposed, "changes": [{"path": "x", "from": None, "to": "y"}],
            "direction": direction,
        }, actor(author), self.at())
        return pid

    def raw(self):
        """A plain connection with foreign keys on, for trigger tests that bypass the Store."""
        import sqlite3
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def count(self, table: str, where: str = "1=1", params=()) -> int:
        conn = self.raw()
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", params).fetchone()[0]  # test-only SQL
        finally:
            conn.close()


@pytest.fixture
def env(tmp_path) -> Env:
    return Env(tmp_path)
