"""Strict text decoding, identifier normalisation, and shared RawTable type."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from mcv.adapters.errors import InputRejected
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits

_UTF8_BOM = b"\xef\xbb\xbf"
_INVISIBLE_EXTRA = frozenset({"\u00a0", "\ufeff", "\u200b", "\u200c", "\u200d", "\u2060"})


@dataclass(frozen=True)
class RawTable:
    """Uniform intermediate representation produced by every format reader."""

    headers: tuple[str, ...]
    rows: tuple[dict[str, str], ...]
    source_name: str


def decode_strict_bytes(
    raw: bytes,
    *,
    encoding: str = "utf-8",
    source_name: str | None = None,
) -> str:
    """Decode bytes strictly using ``encoding`` (default UTF-8), stripping UTF-8 BOM.

    Invalid byte sequences always raise InputRejected and are never replaced.
    """
    enc = encoding.strip().lower()
    payload = raw
    if enc in {"utf-8", "utf8", "utf-8-sig"} and payload.startswith(_UTF8_BOM):
        payload = payload[len(_UTF8_BOM) :]
        enc = "utf-8"

    try:
        text = payload.decode(enc, errors="strict")
    except (UnicodeDecodeError, LookupError) as exc:
        raise InputRejected(
            f"Invalid {encoding} bytes in {source_name or 'input'}: {exc}",
            source=source_name,
            reason="invalid_encoding",
        ) from exc

    if text.startswith("\ufeff"):
        text = text[1:]
    return text


def normalise_identifier(value: str) -> str:
    """Normalise an identifier to NFC and strip invisible characters.

    Look-alike letters (e.g. Cyrillic 'а') are never folded or transliterated.
    """
    nfc = unicodedata.normalize("NFC", value)
    cleaned = "".join(
        ch
        for ch in nfc
        if ch not in _INVISIBLE_EXTRA and unicodedata.category(ch) != "Cf"
    )
    return cleaned.strip()


def validate_headers(
    headers: list[str],
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> tuple[str, ...]:
    """Validate header count, cell lengths, non-emptiness, and exact-case uniqueness."""
    if not headers:
        raise InputRejected(
            f"Source {source_name or 'input'} has no header columns",
            source=source_name,
            reason="empty_headers",
        )
    if len(headers) > limits.max_columns:
        raise InputRejected(
            f"Source {source_name or 'input'} has {len(headers)} columns (limit {limits.max_columns})",
            source=source_name,
            reason="column_limit_exceeded",
        )

    cleaned: list[str] = []
    seen: set[str] = set()
    for idx, raw_name in enumerate(headers, start=1):
        name = raw_name.strip()
        if not name:
            raise InputRejected(
                f"Empty column header at position {idx} in {source_name or 'input'}",
                source=source_name,
                reason="empty_header_name",
                column=str(idx),
            )
        if len(name) > limits.max_cell_length:
            raise InputRejected(
                f"Column header at position {idx} exceeds max cell length ({limits.max_cell_length})",
                source=source_name,
                reason="cell_length_limit_exceeded",
                column=name[:64],
            )
        # Exact case-sensitive match: request_id and Request_id stay distinct.
        if name in seen:
            raise InputRejected(
                f"Duplicate column header {name!r} in {source_name or 'input'}",
                source=source_name,
                reason="duplicate_column",
                column=name,
            )
        seen.add(name)
        cleaned.append(name)

    return tuple(cleaned)


def check_cell_length(
    value: str,
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
    row_number: int | None = None,
    column: str | None = None,
) -> str:
    """Enforce maximum cell length on a parsed string value."""
    if len(value) > limits.max_cell_length:
        raise InputRejected(
            f"Cell length ({len(value)}) exceeds limit ({limits.max_cell_length}) "
            f"in {source_name or 'input'}",
            source=source_name,
            reason="cell_length_limit_exceeded",
            row=row_number,
            column=column,
        )
    return value
