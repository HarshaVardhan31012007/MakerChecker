"""The known-answer self-test passes, and fails closed when the engine is wrong."""

from __future__ import annotations

import mcv.selftest as selftest
from mcv.core import engine


def test_selftest_passes():
    report = selftest.run()
    assert report.ok is True, report.failed
    assert len(report.checks) >= 10


def test_selftest_uses_its_own_ruleset_not_the_live_one():
    assert selftest.TEST_RULESET["ruleset_version"] == "selftest-1"
    assert "settlement_routing" not in selftest.TEST_RULESET["fields"]


def test_selftest_fails_when_the_engine_lies(monkeypatch):
    real = engine.validate

    def everything_passes(inputs, ruleset):
        out = real(inputs, ruleset)
        for case in out:
            case["verdict"] = "PASS"
        return out

    monkeypatch.setattr(selftest, "validate", everything_passes)
    report = selftest.run()
    assert report.ok is False and "known answer K2" in report.failed


def test_selftest_fails_closed_when_the_engine_crashes(monkeypatch):
    def boom(inputs, ruleset):
        raise RuntimeError("broken")

    monkeypatch.setattr(selftest, "validate", boom)
    report = selftest.run()
    assert report.ok is False and "engine runs" in report.failed
