"""Phase 1 tests for mcv.rules.loader (strict YAML BaseLoader + strict JSON)."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcv.rules.loader import RulesetRefused, load_strict, load_strict_file

REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_RULESET = REPO_ROOT / "code" / "config" / "ruleset.yaml"
EDGE_DIR = REPO_ROOT / "code" / "test" / "fixtures" / "edge"


def test_baseline_ruleset_loads_and_preserves_strings() -> None:
    data = load_strict_file(BASELINE_RULESET)

    assert data["schema_version"] == "1"
    assert isinstance(data["schema_version"], str)
    assert data["ruleset_version"] == "2026-12-05.1"

    # BaseLoader must keep leading-zero codes and booleans as strings.
    codes = data["code_tables"]["delivery_codes"]["values"]
    assert codes == {"01": "Mail", "03": "Email"}
    assert all(isinstance(k, str) and isinstance(v, str) for k, v in codes.items())

    assert data["policies"]["old_value_must_match"] == "true"
    assert isinstance(data["policies"]["old_value_must_match"], str)
    assert data["policies"]["min_checkers"] == "1"
    assert isinstance(data["policies"]["min_checkers"], str)

    # All four source sections must be present.
    assert set(data["sources"]) == {"request", "change_log", "request_header", "evidence"}


def test_yaml_traps_from_architecture_stay_exact_strings() -> None:
    yaml_text = """
code: 03
routing_9: 011000015
routing_10: 0011000015
routing_leading_zero: 0121000248
country: NO
flag_yes: yes
flag_true: true
empty_word: null
"""
    parsed = load_strict(yaml_text, "yaml")
    assert parsed["code"] == "03"
    assert parsed["routing_9"] == "011000015"
    assert parsed["routing_10"] == "0011000015"
    assert parsed["routing_9"] != parsed["routing_10"]
    assert parsed["routing_leading_zero"] == "0121000248"
    assert parsed["country"] == "NO"
    assert parsed["flag_yes"] == "yes"
    assert parsed["flag_true"] == "true"
    assert parsed["empty_word"] == "null"


def test_yaml_edge_fixture_strings_stay_text() -> None:
    data = load_strict_file(EDGE_DIR / "ruleset_strings_stay_text.yaml")
    assert data["schema_version"] == "1"
    assert data["code_tables"]["delivery_codes"]["values"] == {"01": "Mail", "03": "Email"}
    assert data["flag"] == "true"
    assert isinstance(data["flag"], str)


@pytest.mark.parametrize(
    ("filename", "expected_reason"),
    [
        ("ruleset_duplicate_keys.yaml", "duplicate_key"),
        ("ruleset_anchor_alias.yaml", "anchor_or_alias"),
        ("ruleset_type_tag.yaml", "explicit_type_tag"),
    ],
)
def test_yaml_edge_fixtures_refused(filename: str, expected_reason: str) -> None:
    with pytest.raises(RulesetRefused) as exc_info:
        load_strict_file(EDGE_DIR / filename)
    assert exc_info.value.code == "RULESET_REFUSED"
    assert exc_info.value.reason == expected_reason


def test_yaml_rejects_nested_duplicate_keys() -> None:
    text = """
schema_version: 1
fields:
  ach_hold:
    compare: exact
    compare: case_insensitive
"""
    with pytest.raises(RulesetRefused) as exc_info:
        load_strict(text, "yaml")
    assert exc_info.value.reason == "duplicate_key"


def test_yaml_rejects_unused_anchor() -> None:
    text = """
schema_version: 1
base: &unused
  compare: exact
"""
    with pytest.raises(RulesetRefused) as exc_info:
        load_strict(text, "yaml")
    assert exc_info.value.reason == "anchor_or_alias"


def test_yaml_rejects_custom_tag() -> None:
    text = "schema_version: !custom 1\n"
    with pytest.raises(RulesetRefused) as exc_info:
        load_strict(text, "yaml")
    assert exc_info.value.reason == "explicit_type_tag"


def test_yaml_rejects_multi_document_stream() -> None:
    text = "schema_version: 1\n---\nschema_version: 2\n"
    with pytest.raises(RulesetRefused) as exc_info:
        load_strict(text, "yaml")
    assert exc_info.value.reason == "multiple_documents"


def test_yaml_rejects_non_mapping_root() -> None:
    with pytest.raises(RulesetRefused):
        load_strict("- a\n- b\n", "yaml")


def test_yaml_rejects_size_and_depth_limits() -> None:
    with pytest.raises(RulesetRefused) as size_exc:
        load_strict("a: " + ("x" * 200), "yaml", max_bytes=50)
    assert size_exc.value.reason == "size_limit_exceeded"

    deep = "a:\n" + "".join("  " * i + f"k{i}:\n" for i in range(1, 8)) + "  " * 8 + "v: 1\n"
    with pytest.raises(RulesetRefused) as depth_exc:
        load_strict(deep, "yaml", max_depth=4)
    assert depth_exc.value.reason == "depth_limit_exceeded"


def test_json_strict_valid_and_rejections() -> None:
    valid = load_strict('{"schema_version": "1", "codes": {"01": "Mail"}}', "json")
    assert valid == {"schema_version": "1", "codes": {"01": "Mail"}}

    with pytest.raises(RulesetRefused) as dup_exc:
        load_strict('{"a": "1", "a": "2"}', "json")
    assert dup_exc.value.reason == "duplicate_key"

    with pytest.raises(RulesetRefused) as nested_dup:
        load_strict('{"outer": {"x": 1, "x": 2}}', "json")
    assert nested_dup.value.reason == "duplicate_key"

    with pytest.raises(RulesetRefused) as nan_exc:
        load_strict('{"val": NaN}', "json")
    assert nan_exc.value.reason == "invalid_json_constant"


def test_unsupported_kind_and_invalid_utf8_file(tmp_path: Path) -> None:
    with pytest.raises(RulesetRefused) as kind_exc:
        load_strict("a: 1", "toml")
    assert kind_exc.value.reason == "unsupported_kind"

    bad_file = tmp_path / "bad.yaml"
    bad_file.write_bytes(b"schema_version: \xff\xfe\n")
    with pytest.raises(RulesetRefused) as utf_exc:
        load_strict_file(bad_file)
    assert utf_exc.value.reason == "invalid_utf8"
