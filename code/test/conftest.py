"""Shared test settings for the Features lane."""

import pytest


@pytest.fixture
def test_audit_key():
    return b"mcv-test-audit-key-not-for-runtime"
