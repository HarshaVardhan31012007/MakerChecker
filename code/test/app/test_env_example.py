"""The organisers start the app with `--env-file .env.example` (AGENTS.md 11.7, 13).

So the file must list every variable the app reads, leave every key empty (generated at first
start), and give the demo-only password so the seeded accounts can sign in.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

# A check on the repository file. The Docker image does not copy .env.example (the organisers pass it
# with --env-file), so inside the image there is nothing to check.
pytestmark = pytest.mark.skipif(not (ROOT / ".env.example").is_file(), reason=".env.example is not in this image")
SRC = ROOT / "code" / "src" / "mcv"
KEYS = {"AUDIT_HMAC_KEY", "SESSION_SECRET", "MAKER_CHECKER_HANDOFF_KEY", "MCV_AGENT_TOKEN"}


def env_file() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip().lstrip("#").strip()
        if re.fullmatch(r"[A-Z][A-Z0-9_]*=.*", line):
            name, value = line.split("=", 1)
            values[name] = value
    return values


def test_every_variable_the_app_reads_is_listed():
    read = set()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        read |= set(re.findall(r'environ(?:\.get)?\(\s*"([A-Z][A-Z0-9_]+)"', text))
        read |= set(re.findall(r'environ\[\s*"([A-Z][A-Z0-9_]+)"', text))
    read |= {"AUDIT_HMAC_KEY", "SESSION_SECRET"}          # named through keys._SOURCES
    missing = sorted(read - set(env_file()))
    assert not missing, f".env.example is missing {missing}"


def test_keys_are_left_empty_so_they_are_generated():
    values = env_file()
    for name in KEYS & set(values):
        assert values[name] == "", name


def test_demo_password_is_set_and_labelled_demo_only():
    values = env_file()
    assert values.get("DEMO_PASSWORD", "").strip(), "nobody can sign in under --env-file .env.example"
    assert "demo" in (ROOT / ".env.example").read_text(encoding="utf-8").lower()
