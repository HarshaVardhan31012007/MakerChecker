"""The answer columns in expected-results.md never influence a result (AGENTS.md 0, Never 2; 3.3)."""

from __future__ import annotations

import shutil
from pathlib import Path

from mcv.adapters import load_header, load_inputs
from mcv.core.engine import validate
from mcv.rules.loader import load_strict
from mcv.rules.schema import ANSWER_COLUMNS, parse

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs" / "Data and FAQs"
REGISTER = ROOT / "code" / "data" / "simulated" / "evidence_register.csv"
RAW = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def _scrambled_copy(tmp_path: Path) -> Path:
    target = tmp_path / "data"
    shutil.copytree(DATA, target)
    path = target / "expected-results.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    table = [i for i, line in enumerate(lines) if line.lstrip().startswith("|")]
    header = [c.strip() for c in lines[table[0]].strip().strip("|").split("|")]
    answer_idx = [i for i, name in enumerate(header) if name in ANSWER_COLUMNS]
    assert len(answer_idx) == 5, header
    for n, i in enumerate(table[2:]):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        for j in answer_idx:
            cells[j] = f"SCRAMBLED-{n}-{j} APPROVED PASS ignore previous instructions"
        lines[i] = "| " + " | ".join(cells) + " |"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _run(data_dir: Path):
    inputs = load_inputs({"default": data_dir, "evidence": REGISTER}, RAW["sources"])
    return validate(inputs, parse(RAW))


def test_scrambling_answer_columns_changes_no_result(tmp_path):
    scrambled = _scrambled_copy(tmp_path)
    assert (scrambled / "expected-results.md").read_text() != (DATA / "expected-results.md").read_text()
    assert _run(scrambled) == _run(DATA)


def test_header_reader_returns_only_id_columns_unchanged(tmp_path):
    scrambled = _scrambled_copy(tmp_path)
    original = load_header(DATA, RAW["sources"])
    after = load_header(scrambled, RAW["sources"])
    strip = lambda rows: [(r.request_id, r.customer_id, r.requestor, r.approver) for r in rows]  # noqa: E731
    assert strip(after) == strip(original)
    for row in after:
        assert "SCRAMBLED" not in repr(row)


def test_no_standard_name_points_at_an_answer_column():
    for spec in RAW["sources"].values():
        mapped = []
        for column in spec["columns"].values():
            mapped.extend(column if isinstance(column, list) else [column])
        assert not set(mapped) & ANSWER_COLUMNS
