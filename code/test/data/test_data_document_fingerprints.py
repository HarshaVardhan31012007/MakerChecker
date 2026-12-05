"""The adapters fingerprint the evidence documents they actually read (AGENTS.md 3.5).

`Inputs.documents` is a tuple whenever the files were checked, even if none was found, so the
engine compares the register against real file bytes instead of trusting it ("UNVERIFIED").
"""

from __future__ import annotations

import csv
import hashlib
import shutil
from pathlib import Path

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs" / "Data and FAQs"
SIMULATED = ROOT / "code" / "data" / "simulated"
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def load(evidence_dir: Path):
    return load_inputs({"default": DATA, "evidence": evidence_dir / "evidence_register.csv"}, RAW["sources"])


def copy_simulated(tmp_path: Path) -> Path:
    target = tmp_path / "simulated"
    shutil.copytree(SIMULATED, target)
    return target


def rewrite_ref(register: Path, request_id: str, ref: str) -> None:
    with register.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    for row in rows[1:]:
        if row[0] == request_id:
            row[2] = ref
    with register.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)


def by_case(inputs):
    return {case["request_id"]: case for case in validate(inputs, parse(RAW))}


def routing(case):
    (found,) = [f for f in case["fields"] if f["field"] == "settlement_routing"]
    return found


def test_documents_are_fingerprinted_from_their_bytes():
    inputs = load(SIMULATED)
    assert inputs.documents is not None
    hashes = {d.document_ref: d.sha256 for d in inputs.documents}
    for row in inputs.evidence:
        path = SIMULATED / row.document_ref
        if path.is_file():
            assert hashes[row.document_ref] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_golden_verdicts_hold_and_evidence_is_verified_not_trusted():
    cases = by_case(load(SIMULATED))
    assert {rid: c["verdict"] for rid, c in cases.items()} == {
        "REQ-1001": "PASS", "REQ-1002": "EXCEPTION", "REQ-1003": "EXCEPTION",
        "REQ-1004": "EXCEPTION", "REQ-1005": "EXCEPTION"}
    labels = routing(cases["REQ-1001"])["labels"]
    assert "UNVERIFIED: document files not checked" not in labels
    assert [d["status"] for d in routing(cases["REQ-1001"])["evidence"]] == ["valid"]


def test_altered_document_is_evidence_missing(tmp_path):
    evidence = copy_simulated(tmp_path)
    row = next(r for r in load(evidence).evidence if r.request_id == "REQ-1001")
    (evidence / row.document_ref).write_text("altered", encoding="utf-8")
    field = routing(by_case(load(evidence))["REQ-1001"])
    assert [f["code"] for f in field["findings"]] == ["EVIDENCE_MISSING"]
    assert "altered" in field["findings"][0]["detail"]


def test_missing_document_file_is_evidence_missing_and_documents_is_still_a_tuple(tmp_path):
    evidence = copy_simulated(tmp_path)
    shutil.rmtree(evidence / "docs")
    inputs = load(evidence)
    assert inputs.documents == ()
    field = routing(by_case(inputs)["REQ-1001"])
    assert [f["code"] for f in field["findings"]] == ["EVIDENCE_MISSING"]


def test_a_reference_outside_the_evidence_folder_is_never_read(tmp_path):
    evidence = copy_simulated(tmp_path)
    secret = tmp_path / "outside.txt"
    secret.write_text("not evidence", encoding="utf-8")
    rewrite_ref(evidence / "evidence_register.csv", "REQ-1001", "../outside.txt")
    inputs = load(evidence)
    assert "../outside.txt" not in {d.document_ref for d in inputs.documents}
    assert [f["code"] for f in routing(by_case(inputs)["REQ-1001"])["findings"]] == ["EVIDENCE_MISSING"]


def test_a_symlinked_document_is_never_read(tmp_path):
    evidence = copy_simulated(tmp_path)
    row = next(r for r in load(evidence).evidence if r.request_id == "REQ-1001")
    target = evidence / row.document_ref
    real = tmp_path / "real.txt"
    real.write_bytes(target.read_bytes())
    target.unlink()
    target.symlink_to(real)
    assert row.document_ref not in {d.document_ref for d in load(evidence).documents}
