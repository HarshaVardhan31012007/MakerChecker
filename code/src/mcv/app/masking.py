"""Mask values for lists, logs and CLI output (AGENTS 11.6).

Only the last four characters are shown, behind a fixed-width prefix so the
mask does not reveal the value's length. Values of four characters or fewer
are hidden completely. Pure: no state, no I/O.
"""

PREFIX = "••••••"
SHORT = "••••"
VISIBLE = 4


def mask(value) -> str:
    if value is None:
        return ""
    text = value if isinstance(value, str) else str(value)
    if len(text) <= VISIBLE:
        return SHORT
    return PREFIX + text[-VISIBLE:]
