"""Direction table (AGENTS.md 8.5): only changes the core can prove stricter are STRICTER."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from mcv.rules.direction import classify
from mcv.rules.loader import load_strict
from mcv.rules.schema import parse

ROOT = Path(__file__).resolve().parents[3]
BASE = load_strict((ROOT / "code/config/ruleset.yaml").read_text(encoding="utf-8"), "yaml")


def edit(fn):
    doc = copy.deepcopy(BASE)
    fn(doc)
    return doc


def direction(fn):
    outcome, changes = classify(parse(BASE), parse(edit(fn)))
    return outcome, changes


def _set(path, value):
    def apply(doc):
        node = doc
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return apply


STRICTER = {
    "add evidence_required": _set(["fields", "ach_hold", "evidence_required"], "true"),
    "raise min_checkers": _set(["policies", "min_checkers"], "2"),
    "add a format": _set(["fields", "ach_hold", "format"], {"length": "1"}),
    "remove an alias": lambda d: d["fields"]["settlement_routing"]["aliases"].remove("Settlement Rate"),
    "remove a code": lambda d: d["code_tables"]["delivery_codes"]["values"].pop("03"),
}
LOOSER = {
    "add an alias": lambda d: d["fields"]["ach_hold"]["aliases"].append("ACH Hold Flag"),
    "add a code": lambda d: d["code_tables"]["delivery_codes"]["values"].__setitem__("02", "Fax"),
    "add a field": lambda d: d["fields"].__setitem__("fax", {"aliases": ["FAX"], "normalise": ["trim"],
                                                             "compare": "exact"}),
    "remove zero_pad": _set(["fields", "settlement_routing", "normalise"], ["trim", "digits_only"]),
    "add a normalise step": _set(["fields", "ach_hold", "normalise"], ["trim", "upper", "lower"]),
    "change a comparison": _set(["fields", "ach_hold", "compare"], {"number_within": "1"}),
    "drop evidence_required": lambda d: d["fields"]["settlement_routing"].pop("evidence_required"),
    "evidence_required to false": _set(["fields", "settlement_routing", "evidence_required"], "false"),
    "turn old_value_must_match off": _set(["policies", "old_value_must_match"], "false"),
    "remove a format": lambda d: d["fields"]["settlement_routing"].pop("format"),
    "change a format": _set(["fields", "settlement_routing", "format"], "digits"),
    "change message wording": lambda d: d.__setitem__("messages", {"VALUE_MISMATCH": "Different"}),
    "change a source mapping": _set(["sources", "change_log", "columns", "field"], "updated_column"),
    "change an action map": _set(["sources", "change_log", "actions"], {"CHANGE": "UPDATE", "EDIT": "UPDATE"}),
    "change a code meaning": lambda d: d["code_tables"]["delivery_codes"]["values"].__setitem__("03", "Mail2"),
    "table inferred to confirmed": _set(["code_tables", "delivery_codes", "status"], "confirmed"),
    "change match_key": _set(["match_key"], ["request_id"]),
    "remove a field": lambda d: d["fields"].pop("ach_hold"),
}


@pytest.mark.parametrize("name", sorted(STRICTER))
def test_stricter_only_changes(name):
    outcome, changes = direction(STRICTER[name])
    assert outcome == "STRICTER", changes
    assert changes and all(c["direction"] == "STRICTER" for c in changes)


@pytest.mark.parametrize("name", sorted(LOOSER))
def test_everything_else_is_looser(name):
    outcome, changes = direction(LOOSER[name])
    assert outcome == "LOOSER", changes
    assert any(c["direction"] == "LOOSER" for c in changes)


def test_evidence_false_to_true_is_stricter():
    old = edit(_set(["fields", "ach_hold", "evidence_required"], "false"))
    new = edit(_set(["fields", "ach_hold", "evidence_required"], "true"))
    assert classify(parse(old), parse(new))[0] == "STRICTER"


def test_lowering_min_checkers_is_looser():
    old = edit(_set(["policies", "min_checkers"], "3"))
    assert classify(parse(old), parse(BASE))[0] == "LOOSER"


def test_old_value_must_match_on_is_stricter():
    old = edit(_set(["policies", "old_value_must_match"], "false"))
    assert classify(parse(old), parse(BASE))[0] == "STRICTER"


def test_one_looser_change_makes_the_whole_proposal_looser():
    def both(d):
        d["policies"]["min_checkers"] = "2"
        d["fields"]["ach_hold"]["aliases"].append("Hold")
    outcome, changes = direction(both)
    assert outcome == "LOOSER"
    assert sorted(c["direction"] for c in changes) == ["LOOSER", "STRICTER"]


def test_relabelling_the_version_alone_is_neutral_and_never_auto_publishes():
    outcome, changes = direction(_set(["ruleset_version"], "2026-12-06.1"))
    assert outcome == "LOOSER"                      # nothing provably stricter: not auto-published
    assert [c["direction"] for c in changes] == ["NEUTRAL"]
    outcome, changes = direction(lambda d: (_set(["ruleset_version"], "x")(d), _set(["policies", "min_checkers"], "2")(d)))
    assert outcome == "STRICTER"


def test_no_change_is_not_stricter():
    assert classify(parse(BASE), parse(copy.deepcopy(BASE))) == ("LOOSER", [])


def test_changes_name_path_from_and_to():
    _, changes = direction(_set(["policies", "min_checkers"], "3"))
    assert changes == [{"path": "policies.min_checkers", "from": "1", "to": "3", "direction": "STRICTER"}]


def test_alias_reorder_is_not_a_change_but_alias_swap_is_looser():
    outcome, changes = direction(lambda d: d["fields"]["ach_hold"]["aliases"].reverse())
    assert (outcome, changes) == ("LOOSER", [])
    outcome, _ = direction(_set(["fields", "ach_hold", "aliases"], ["ACH_HOLD", "Hold"]))
    assert outcome == "LOOSER"


def test_classify_accepts_raw_documents_too():
    assert classify(BASE, edit(_set(["policies", "min_checkers"], "2")))[0] == "STRICTER"
