"""Metamorphic format-invariance test: Markdown vs CSV vs TSV vs JSON vs JSONL vs XML.

Proves that representing the exact same REQ-1001..REQ-1005 request feed in any
supported structured format yields identical verdicts, summaries, and findings
from mcv.core.engine.validate.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from mcv.adapters import load_inputs
from mcv.core.engine import validate
from mcv.core.model import DocumentFile, Inputs
from mcv.rules.loader import load_strict_file
from mcv.rules.schema import parse as parse_ruleset

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DATA = REPO_ROOT / "docs" / "Data and FAQs"
SIMULATED = REPO_ROOT / "code" / "data" / "simulated"
RAW_RULESET = load_strict_file(REPO_ROOT / "code" / "config" / "ruleset.yaml")

_REQ_COLUMNS = [
    "request_change_id",
    "request_id",
    "customer_id",
    "field_code",
    "field_label",
    "change_action",
    "current_value",
    "requested_value",
    "data_type",
    "is_required",
    "secondary_approval_required",
    "supporting_document_required",
    "sequence_number",
]


def _baseline_inputs() -> Inputs:
    loaded = load_inputs(
        {"default": DOCS_DATA, "evidence": SIMULATED / "evidence_register.csv"},
        RAW_RULESET["sources"],
    )
    docs = tuple(
        DocumentFile(
            row.document_ref,
            hashlib.sha256((SIMULATED / row.document_ref).read_bytes()).hexdigest(),
        )
        for row in loaded.evidence
    )
    return replace(loaded, documents=docs)


def _row_to_dict(r) -> dict[str, str]:
    return {
        "request_change_id": r.line_id,
        "request_id": r.request_id,
        "customer_id": r.customer_id,
        "field_code": r.field_code,
        "field_label": r.field_label,
        "change_action": r.action,
        "current_value": r.old_value,
        "requested_value": r.new_value,
        "data_type": r.data_type,
        "is_required": r.required,
        "secondary_approval_required": r.second_approval,
        "supporting_document_required": r.evidence_required,
        "sequence_number": r.order,
    }


def _semantic_snapshot(results: list[dict]) -> dict[str, dict]:
    return {
        case["request_id"]: {
            "verdict": case["verdict"],
            "summary": case["summary"],
            "case_findings": [f["code"] for f in case["case_findings"]],
            "fields": [
                {
                    "field": fld["field"],
                    "result": fld["result"],
                    "codes": [f["code"] for f in fld["findings"]],
                }
                for fld in case["fields"]
            ],
        }
        for case in results
    }


@pytest.mark.parametrize("fmt", ["csv", "tsv", "json", "jsonl", "xml"])
def test_m7_cross_format_invariance_gives_identical_verdicts(tmp_path: Path, fmt: str) -> None:
    base = _baseline_inputs()
    ruleset = parse_ruleset(RAW_RULESET)
    expected = _semantic_snapshot(validate(base, ruleset))
    records = [_row_to_dict(r) for r in base.requests]

    req_path = tmp_path / f"requests.{fmt}"
    if fmt in {"csv", "tsv"}:
        delim = "," if fmt == "csv" else "\t"
        with req_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=_REQ_COLUMNS, delimiter=delim)
            writer.writeheader()
            writer.writerows(records)
    elif fmt == "json":
        req_path.write_text(json.dumps(records), encoding="utf-8")
    elif fmt == "jsonl":
        req_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    elif fmt == "xml":
        root = ET.Element("Requests")
        for rec in records:
            item = ET.SubElement(root, "Record")
            for k, v in rec.items():
                child = ET.SubElement(item, k)
                child.text = v
        req_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")

    alt_sources = copy.deepcopy(RAW_RULESET["sources"])
    alt_sources["request"]["file"] = req_path.name
    alt_sources["request"]["format"] = fmt

    reloaded = load_inputs(
        {
            "request": req_path,
            "change_log": DOCS_DATA / "actual-changes-done.md",
            "evidence": SIMULATED / "evidence_register.csv",
        },
        alt_sources,
    )
    reloaded = replace(reloaded, documents=base.documents)
    actual = _semantic_snapshot(validate(reloaded, ruleset))

    assert actual == expected
