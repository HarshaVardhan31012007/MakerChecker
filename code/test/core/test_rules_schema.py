"""Ruleset schema v1: strict validation, explicit conversion, refusal of anything unknown (AGENTS 8.1)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from mcv.core.model import Ruleset, Step
from mcv.rules.fingerprint import ruleset_hash
from mcv.rules.loader import RulesetRefused, load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
BASELINE = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def raw():
    return copy.deepcopy(BASELINE)


def refused(doc, match=None):
    with pytest.raises(RulesetRefused) as ei:
        parse(doc)
    if match:
        assert match in str(ei.value), str(ei.value)
    return ei.value


# --- the baseline ------------------------------------------------------------------------------

def test_baseline_parses_into_typed_ruleset():
    rs = parse(raw())
    assert isinstance(rs, Ruleset)
    assert rs.schema_version == 1 and rs.ruleset_version == "2026-12-05.1"
    assert rs.match_key == ("request_id", "customer_id")
    routing = next(f for f in rs.fields if f.name == "settlement_routing")
    assert routing.normalise == (Step("trim"), Step("digits_only"), Step("zero_pad", "9"))
    assert routing.format == Step("aba_routing") and routing.evidence_required is True
    assert routing.compare == Step("exact")
    table = rs.code_tables[0]
    assert table.name == "delivery_codes" and table.status == "inferred"
    assert dict(table.values) == {"01": "Mail", "03": "Email"}       # leading zeros kept
    assert rs.policies.old_value_must_match is True and rs.policies.min_checkers == 1
    assert rs.sources["change_log"]["actions"] == {"CHANGE": "UPDATE"}


def test_parse_does_not_mutate_its_input():
    doc = raw()
    parse(doc)
    assert doc == BASELINE


def test_fingerprint_is_sha256_of_canonical_document():
    import hashlib
    import json
    expected = "sha256:" + hashlib.sha256(json.dumps(BASELINE, sort_keys=True, separators=(",", ":"),
                                                     ensure_ascii=False).encode()).hexdigest()
    assert ruleset_hash(parse(raw())) == expected
    assert ruleset_hash(raw()) == expected                 # raw document gives the same fingerprint


def test_fingerprint_changes_with_any_change():
    doc = raw()
    doc["fields"]["settlement_routing"]["normalise"] = ["trim", "digits_only"]
    assert ruleset_hash(parse(doc)) != ruleset_hash(parse(raw()))


def test_ruleset_without_zero_pad_still_parses():
    doc = raw()
    doc["fields"]["settlement_routing"]["normalise"] = ["trim", "digits_only"]
    assert parse(doc).fields[0].normalise == (Step("trim"), Step("digits_only"))


# --- refusals ----------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["2", "0", "", "1.0", 1, None])
def test_only_schema_version_1(value):
    doc = raw()
    doc["schema_version"] = value
    refused(doc, "schema_version")


def test_unknown_top_level_key():
    doc = raw()
    doc["scripts"] = "rm -rf"
    refused(doc, "scripts")


def test_missing_required_top_level_key():
    for key in ("ruleset_version", "sources", "match_key", "fields"):
        doc = raw()
        del doc[key]
        refused(doc, key)


def test_unknown_field_key():
    doc = raw()
    doc["fields"]["ach_hold"]["regex"] = ".*"
    refused(doc, "regex")


@pytest.mark.parametrize("step", ["strip_all", {"zero_pad": "x"}, {"zero_pad": "0"}, {"decode": "nope"},
                                  {"zero_pad": "9", "trim": ""}, {"trim": "1"}, 5, ["trim"]])
def test_unknown_or_malformed_normalise_step(step):
    doc = raw()
    doc["fields"]["ach_hold"]["normalise"] = ["trim", step]
    refused(doc)


@pytest.mark.parametrize("compare", ["fuzzy", "", {"number_within": "abc"}, {"one_of": ["a"]}])
def test_unknown_compare(compare):
    doc = raw()
    doc["fields"]["ach_hold"]["compare"] = compare
    refused(doc)


@pytest.mark.parametrize("fmt", ["iban", "", {"length": "0"}, {"length": "x"}])
def test_unknown_format(fmt):
    doc = raw()
    doc["fields"]["ach_hold"]["format"] = fmt
    refused(doc)


@pytest.mark.parametrize("value", ["yes", "1", "True", "", True])
def test_booleans_are_exactly_true_or_false_text(value):
    doc = raw()
    doc["fields"]["settlement_routing"]["evidence_required"] = value
    refused(doc, "evidence_required")


@pytest.mark.parametrize("value", ["0", "-1", "two", "", "1.5"])
def test_min_checkers_is_a_positive_whole_number(value):
    doc = raw()
    doc["policies"]["min_checkers"] = value
    refused(doc, "min_checkers")


def test_alias_used_by_two_fields_is_refused():
    doc = raw()
    doc["fields"]["ach_hold"]["aliases"].append("Setl Rt")
    refused(doc, "Setl Rt")


@pytest.mark.parametrize("variant", [" Setl Rt", "Setl Rt ", "\u200bSetl Rt", "Setl\u00a0Rt"])
def test_alias_that_engine_reads_as_another_fields_alias_is_refused(variant):
    # The engine strips outer spaces and invisible characters, and reads a non-breaking space as a
    # space, before resolving a name. Two aliases that resolve alike would silently pick one field.
    doc = raw()
    doc["fields"]["ach_hold"]["aliases"].append(variant)
    refused(doc, "already an alias")


def test_field_needs_an_alias():
    doc = raw()
    doc["fields"]["ach_hold"]["aliases"] = []
    refused(doc, "aliases")


def test_field_name_must_be_a_plain_identifier():
    doc = raw()
    doc["fields"]["Bad Name"] = doc["fields"].pop("ach_hold")
    refused(doc)


def test_unknown_standard_name_in_a_source():
    doc = raw()
    doc["sources"]["request"]["columns"]["mood"] = "section_name"
    refused(doc, "mood")


def test_missing_required_standard_name_in_a_source():
    doc = raw()
    del doc["sources"]["change_log"]["columns"]["old_value"]
    refused(doc, "old_value")


@pytest.mark.parametrize("column", ["request_status", "requestor_name", "scenario_key", "scenario_title",
                                    "scenario_description"])
def test_header_can_never_map_an_answer_column(column):
    doc = raw()
    doc["sources"]["request_header"]["columns"]["requestor"] = column
    refused(doc, "answer column")


@pytest.mark.parametrize("name", ["../secrets.md", "/etc/passwd", "a\\b.md", "http://x/y.md", "", "a/b.md"])
def test_source_file_is_a_plain_file_name(name):
    doc = raw()
    doc["sources"]["request"]["file"] = name
    refused(doc, "file")


def test_unknown_source_and_missing_source():
    doc = raw()
    doc["sources"]["extra"] = doc["sources"]["evidence"]
    refused(doc, "extra")
    doc = raw()
    del doc["sources"]["evidence"]
    refused(doc, "evidence")


@pytest.mark.parametrize("target", ["MODIFY", "", "update"])
def test_action_map_targets_only_known_actions(target):
    doc = raw()
    doc["sources"]["change_log"]["actions"] = {"CHANGE": target}
    refused(doc, "actions")


def test_match_key_uses_known_names():
    doc = raw()
    doc["match_key"] = ["request_id", "colour"]
    refused(doc, "colour")


def test_decode_table_must_exist_and_codes_be_unique_text():
    doc = raw()
    doc["code_tables"]["delivery_codes"]["status"] = "guessed"
    refused(doc, "status")
    doc = raw()
    doc["code_tables"]["delivery_codes"]["values"] = {}
    refused(doc, "values")


def test_messages_only_for_known_codes_and_never_match():
    doc = raw()
    doc["messages"] = {"VALUE_MISMATCH": "Different", "MADE_UP": "x"}
    refused(doc, "MADE_UP")
    doc = raw()
    doc["messages"] = {"MATCH": "fine"}
    refused(doc, "MATCH")
    doc = raw()
    doc["messages"] = {"VALUE_MISMATCH": "Different"}
    assert dict(parse(doc).messages) == {"VALUE_MISMATCH": "Different"}


def test_non_mapping_document_is_refused():
    refused([], "mapping")
    refused("schema_version: 1", "mapping")
