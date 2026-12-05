"""Adapter exception hierarchy for fail-safe input rejection."""

from __future__ import annotations


class InputRejected(ValueError):
    """Raised whenever a source file cannot be safely read or mapped.

    Callers treat this as ``VALIDATION_INCOMPLETE`` (``INPUT_REJECTED``):
    never guess, realign, or silently drop malformed input.
    """

    code: str = "INPUT_REJECTED"

    def __init__(
        self,
        message: str,
        *,
        source: str | None = None,
        reason: str | None = None,
        row: int | None = None,
        column: str | None = None,
    ) -> None:
        super().__init__(message)
        self.source = source
        self.reason = reason or message
        self.row = row
        self.column = column
