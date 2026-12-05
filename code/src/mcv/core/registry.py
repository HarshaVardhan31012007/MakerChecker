"""Reason code registry (AGENTS.md section 9). Add-only: never rename, re-mean or remove a code."""

from __future__ import annotations

MATCH = "MATCH"
VALUE_MISMATCH = "VALUE_MISMATCH"
NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
UNREQUESTED_CHANGE = "UNREQUESTED_CHANGE"
EVIDENCE_MISSING = "EVIDENCE_MISSING"
OLD_VALUE_MISMATCH = "OLD_VALUE_MISMATCH"
INVALID_FORMAT = "INVALID_FORMAT"
MULTIPLE_CHANGES = "MULTIPLE_CHANGES"
UNKNOWN_FIELD = "UNKNOWN_FIELD"
UNKNOWN_VALUE = "UNKNOWN_VALUE"
UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
KEY_CONFLICT = "KEY_CONFLICT"
INPUT_REJECTED = "INPUT_REJECTED"

# Default wording; a ruleset's `messages` block may reword any code except MATCH.
REASONS: dict[str, str] = {
    MATCH: "Check passed",
    VALUE_MISMATCH: "Entered value does not match the approved value",
    NOT_IMPLEMENTED: "Requested change has no matching change event",
    UNREQUESTED_CHANGE: "A field was changed that was not part of the request",
    EVIDENCE_MISSING: "Required supporting document is not on file",
    OLD_VALUE_MISMATCH: "Starting value differs from the request's current value",
    INVALID_FORMAT: "Value fails its format check",
    MULTIPLE_CHANGES: "More than one change or request line for this field",
    UNKNOWN_FIELD: "Field name is not in the ruleset",
    UNKNOWN_VALUE: "Value is not in its code table",
    UNSUPPORTED_ACTION: "Action is not UPDATE, ADD or DELETE, or does not match the request",
    KEY_CONFLICT: "Key columns disagree",
    INPUT_REJECTED: "Input could not be read safely; validation incomplete",
}

FINDING_CODES = frozenset(REASONS) - {MATCH}

PASS, EXCEPTION, INCOMPLETE = "PASS", "EXCEPTION", "INCOMPLETE"
VERDICTS = (PASS, EXCEPTION, INCOMPLETE)
ACTIONS = frozenset({"UPDATE", "ADD", "DELETE"})
