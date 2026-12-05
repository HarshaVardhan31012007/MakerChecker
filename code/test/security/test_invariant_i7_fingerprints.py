"""I7: every result records engine_hash, ruleset_hash and input_hash, and I8's result_hash, through
the live application (real Core, real adapters, real store)."""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from mcv.app.authz import Actor
from mcv.app.service import CONFIG, from_checkout

HEX = re.compile(r"(sha256:)?[0-9a-f]{64}")
MAKER = Actor(user="maker1", staff_id="NAC800", role="operator")
ADMINS = [Actor(user=f"admin{n}", staff_id=f"NAC95{n - 1}", role="admin") for n in (1, 2, 3)]


def test_every_live_result_carries_all_four_fingerprints(tmp_path, monkeypatch):
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AUDIT_HMAC_KEY", secrets.token_hex(32))
    monkeypatch.delenv("MCV_INPUT_DIR", raising=False)
    monkeypatch.delenv("MCV_EVIDENCE_DIR", raising=False)
    service = from_checkout()
    if not service.startup()["active_ruleset"]:       # manual flow when no recorded baseline was imported
        proposal = service.import_baseline(ADMINS[0], (CONFIG / "ruleset.yaml").read_text(encoding="utf-8"))
        service.approve_proposal(ADMINS[1], proposal)
        service.approve_proposal(ADMINS[2], proposal)
    service.run_all(MAKER)
    for request_id in ("REQ-1001", "REQ-1002", "REQ-1003", "REQ-1004", "REQ-1005"):
        view = service.get_case(MAKER, request_id)
        for name in ("engine_hash", "ruleset_hash", "input_hash", "result_hash"):
            assert HEX.fullmatch(str(view[name])), (request_id, name, view[name])
        assert view["result"]["input_hash"].startswith("sha256:")      # the engine's own per-case hash
        assert view["result"]["ruleset_hash"] == view["ruleset_hash"]
