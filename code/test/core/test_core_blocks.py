"""Building blocks: normalise steps, format checks, comparisons (AGENTS.md 8.2)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from mcv.core import blocks
from mcv.core.model import CodeTable, Step

TABLES = {"delivery_codes": CodeTable("delivery_codes", "inferred", (("01", "Mail"), ("03", "Email")))}
ROUTING = (Step("trim"), Step("digits_only"), Step("zero_pad", "9"))


def norm(value, steps):
    return blocks.normalise(value, steps, TABLES)


# --- zero_pad (the configurability demo hinges on it) --------------------------------------------

@pytest.mark.parametrize("raw, out", [
    ("0011000015", "011000015"), ("0121000248", "121000248"), ("121000248", "121000248"),
    ("21000248", "021000248"), ("000121000248", "121000248"), ("", ""),
])
def test_zero_pad(raw, out):
    assert norm(raw, (Step("zero_pad", "9"),)) == (out, None)


@pytest.mark.parametrize("raw", ["1121000248", "9999999999", "12a", "１２３"])
def test_zero_pad_never_drops_a_significant_digit(raw):
    value, code = norm(raw, (Step("zero_pad", "9"),))
    assert value is None and code == "INVALID_FORMAT"


def test_routing_pipeline_on_the_sample_values():
    assert norm(" 0121000248 ", ROUTING) == ("121000248", None)
    assert norm("0011000015", ROUTING) == ("011000015", None)
    assert norm("091000019", ROUTING) == ("091000019", None)


# --- digits_only -----------------------------------------------------------------------------------

@pytest.mark.parametrize("raw, out", [("121-000-248", "121000248"), ("121 000.248", "121000248"),
                                      ("121000248", "121000248")])
def test_digits_only_drops_separators(raw, out):
    assert norm(raw, (Step("digits_only"),)) == (out, None)


@pytest.mark.parametrize("raw", ["１２１000248", "1.21E+08", "12a000248", "121000248x", "٣"])
def test_digits_only_refuses_anything_else(raw):
    assert norm(raw, (Step("digits_only"),)) == (None, "INVALID_FORMAT")


# --- trim / case ----------------------------------------------------------------------------------

def test_trim_removes_spaces_and_invisible_characters_at_the_ends():
    assert norm("​  Y ﻿\t", (Step("trim"),)) == ("Y", None)
    assert norm("a b", (Step("trim"),)) == ("a b", None)


def test_case_steps():
    assert norm("y", (Step("upper"),)) == ("Y", None)
    assert norm("Mail", (Step("lower"),)) == ("mail", None)


def test_left_pad():
    assert norm("7", (Step("left_pad", "3"),)) == ("007", None)
    assert norm("1234", (Step("left_pad", "3"),)) == ("1234", None)


# --- decode ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("raw, out", [("01", "Mail"), ("03", "Email"), ("Mail", "Mail"), ("Email", "Email")])
def test_decode_codes_and_words_the_table_holds(raw, out):
    assert norm(raw, (Step("decode", "delivery_codes"),)) == (out, None)


@pytest.mark.parametrize("raw", ["02", "1", "3", "mail", "EMAIL", "Fax", ""])
def test_decode_anything_else_is_unknown_value(raw):
    assert norm(raw, (Step("decode", "delivery_codes"),)) == (None, "UNKNOWN_VALUE")


def test_unknown_step_is_refused_not_skipped():
    with pytest.raises(ValueError):
        norm("x", (Step("reverse"),))


# --- formats --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, ok", [("011000015", True), ("121000248", True), ("091000019", True),
                                       ("121000249", False), ("0121000248", False), ("12100024", False),
                                       ("12100024a", False), ("", False), ("１２１000248", False)])
def test_aba_routing(value, ok):
    assert blocks.format_ok(value, Step("aba_routing")) is ok


def test_digits_and_length_formats():
    assert blocks.format_ok("123", Step("digits")) and not blocks.format_ok("12a", Step("digits"))
    assert not blocks.format_ok("", Step("digits"))
    assert blocks.format_ok("abc", Step("length", "3")) and not blocks.format_ok("ab", Step("length", "3"))


# --- compare --------------------------------------------------------------------------------------

def test_exact_compare_is_case_sensitive():
    assert blocks.equal("Y", "Y", Step("exact"))
    assert not blocks.equal("y", "Y", Step("exact"))


def test_number_within():
    rule = Step("number_within", "0.01")
    assert blocks.equal("1.00", "1.005", rule)
    assert not blocks.equal("1.00", "1.02", rule)
    assert not blocks.equal("1.00", "abc", rule)
    assert not blocks.equal("NaN", "NaN", rule)
    assert not blocks.equal("Infinity", "Infinity", rule)


# --- properties -----------------------------------------------------------------------------------

STEP_SETS = [ROUTING, (Step("trim"), Step("upper")), (Step("trim"), Step("decode", "delivery_codes")),
             (Step("digits_only"),), (Step("left_pad", "5"),), (Step("trim"), Step("lower"))]


@settings(max_examples=300, database=None)
@given(st.text(max_size=16), st.sampled_from(STEP_SETS))
def test_normalising_is_idempotent(value, steps):
    out, code = norm(value, steps)
    if code is None:
        assert norm(out, steps) == (out, None)


@settings(max_examples=300, database=None)
@given(st.text(max_size=16))
def test_digits_only_output_is_ascii_digits(value):
    out, code = norm(value, (Step("digits_only"),))
    assert code in (None, "INVALID_FORMAT")
    if code is None:
        assert all(c in "0123456789" for c in out)
