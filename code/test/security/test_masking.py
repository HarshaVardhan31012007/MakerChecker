"""Masking shows only the last four characters (AGENTS 11.6)."""

import pytest

from mcv.app.masking import mask


def test_routing_number_shows_last_four_like_the_spec():
    assert mask("121000248") == "••••••0248"


def test_mask_width_does_not_reveal_length():
    assert mask("12345") == "••••••2345"
    assert mask("1234567890123456") == "••••••3456"


@pytest.mark.parametrize("value", ["", "1", "12", "123", "1234"])
def test_short_values_are_fully_masked(value):
    assert mask(value) == "••••"


def test_none_is_empty():
    assert mask(None) == ""


def test_non_text_is_masked_as_text():
    assert mask(121000248) == "••••••0248"


def test_mask_is_pure():
    value = "091000019"
    assert mask(value) == mask(value) == "••••••0019"
    assert value == "091000019"
