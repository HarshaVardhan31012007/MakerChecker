"""AGENTS.md 7 and 10: an action word the ruleset does not map is UNSUPPORTED_ACTION.

The change log's mapping is `{CHANGE: UPDATE}`. A log row that says `UPDATE` (or anything else not in
the mapping) was passed through as-is, so a literal `UPDATE` slipped past the mapping unchecked.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs" / "Data and FAQs"
EVIDENCE = ROOT / "code" / "data" / "simulated" / "evidence_register.csv"
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def run_with_first_event_action(tmp_path: Path, word: str):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    log = data / "actual-changes-done.md"
    lines = log.read_text(encoding="utf-8").splitlines(keepends=True)
    first_row = next(i for i, line in enumerate(lines) if "REQ-1001" in line and "| CHANGE |" in line)
    lines[first_row] = lines[first_row].replace("| CHANGE |", f"| {word} |", 1)
    log.write_text("".join(lines), encoding="utf-8")
    inputs = load_inputs({"default": data, "evidence": EVIDENCE}, RAW["sources"])
    return {c["request_id"]: c for c in validate(inputs, parse(RAW))}


@pytest.mark.parametrize("word", ["UPDATE", "MODIFY", "change"])
def test_an_unmapped_action_word_is_unsupported(tmp_path, word):
    case = run_with_first_event_action(tmp_path, word)["REQ-1001"]
    codes = {f["code"] for field in case["fields"] for f in field["findings"]}
    assert "UNSUPPORTED_ACTION" in codes and case["verdict"] == "EXCEPTION"


def test_the_mapped_word_still_passes(tmp_path):
    assert run_with_first_event_action(tmp_path, "CHANGE")["REQ-1001"]["verdict"] == "PASS"
