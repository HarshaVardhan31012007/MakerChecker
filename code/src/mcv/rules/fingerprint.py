"""`ruleset_hash`: SHA-256 of the ruleset's canonical JSON form (AGENTS.md 8.1), as `sha256:<hex>`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from mcv.core.canonical import fingerprint
from mcv.core.model import Ruleset


def ruleset_hash(ruleset: Ruleset | Mapping[str, Any]) -> str:
    """Fingerprint of a parsed ruleset (its validated document) or of a raw ruleset document."""
    document = ruleset.document if isinstance(ruleset, Ruleset) else ruleset
    if not isinstance(document, Mapping) or not document:
        raise ValueError("ruleset_hash needs a ruleset document")
    return fingerprint(dict(document))
