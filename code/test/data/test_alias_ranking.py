import json

import pytest

from mcv.suggest import propose_alias_change, suggest_alias
from validator import RULES


@pytest.fixture
def dictionary():
    return json.loads(RULES.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("label", "expected"), [
    ("Settlement Rtg", "settlement_routing"),
    ("Settle Rate", "settlement_routing"),
    ("Routing Identifier", "settlement_routing"),
    ("Delivery Modes", "delivery_method"),
    ("Mail Delivery", "delivery_method"),
    ("Deliv Method", "delivery_method"),
    ("ACH Hold Flag", "ach_hold"),
    ("ACH Holding", "ach_hold"),
    ("Settlement Method", None),
    ("ACH / Delivery", None),
    ("Institution", None),
    ("Account Number", None),
    ("???", None),
])
def test_synthetic_alias_holdout(dictionary, label, expected):
    result = suggest_alias(dictionary, label)
    assert result["recommended_field"] == expected
    assert result["status"] == ("suggested" if expected else "abstain")


def test_known_and_unprintable_label(dictionary):
    assert suggest_alias(dictionary, " SETL rt ")["status"] == "already_mapped"
    with pytest.raises(ValueError, match="printable"):
        suggest_alias(dictionary, "Setl\nRt")


def test_candidate_cannot_broaden_a_source_scoped_alias(dictionary):
    dictionary["sources"] = {"change_log": {}, "request": {}}
    with pytest.raises(ValueError, match="cannot store a source-scoped alias"):
        propose_alias_change(dictionary, label="Settlement Routing", source="change_log", field="settlement_routing")
    dictionary["fields"]["settlement_routing"]["aliases"] = {"*": ["Setl Rt"], "request": ["Settlement Rate"]}
    candidate, suggestion = propose_alias_change(dictionary, label="Settlement Routing", source="change_log", field="settlement_routing")
    assert suggestion["source"] == "change_log"
    assert "change_log" not in dictionary["fields"]["settlement_routing"]["aliases"]
    assert candidate["fields"]["settlement_routing"]["aliases"]["change_log"] == ["Settlement Routing"]
    assert suggest_alias(candidate, "Settlement Routing", "request")["status"] == "suggested"
    assert suggest_alias(candidate, "Settlement Routing", "change_log")["status"] == "already_mapped"
