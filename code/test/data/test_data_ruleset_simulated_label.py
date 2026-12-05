"""AGENTS.md 0 rule 8: simulated data is labelled SIMULATED in results. The evidence register is
simulated, so the live baseline must say so and every evidence-backed field must carry the label."""

from __future__ import annotations

from pathlib import Path

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")
SIMULATED = ROOT / "code" / "data" / "simulated"


def test_baseline_marks_the_evidence_source_simulated():
    assert RAW["sources"]["evidence"].get("status") == "simulated"


def test_every_evidence_checked_field_is_labelled_simulated():
    inputs = load_inputs({"default": ROOT / "docs" / "Data and FAQs",
                          "evidence": SIMULATED / "evidence_register.csv"}, RAW["sources"])
    checked = [(case["request_id"], f) for case in validate(inputs, parse(RAW))
               for f in case["fields"] if "evidence" in f["checks_run"]]
    # Routing on REQ-1001, 1002 and 1005. REQ-1003 has no event (only NOT_IMPLEMENTED) and
    # REQ-1004's routing change was unrequested, so neither runs the evidence check.
    assert sorted(rid for rid, _ in checked) == ["REQ-1001", "REQ-1002", "REQ-1005"]
    for request_id, field in checked:
        assert "SIMULATED: evidence register" in field["labels"], request_id
