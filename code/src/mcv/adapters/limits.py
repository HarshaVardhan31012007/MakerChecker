"""Uniform resource limits enforced by every input reader."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mcv.adapters.errors import InputRejected


@dataclass(frozen=True)
class ReaderLimits:
    """Shared safety bounds for file size, row count, cell length, and nesting."""

    max_file_bytes: int = 10 * 1024 * 1024  # 10 MiB
    max_rows: int = 100_000
    max_cell_length: int = 10_000
    max_json_depth: int = 16
    max_columns: int = 256


DEFAULT_LIMITS = ReaderLimits()


def read_bytes_limited(
    path: Path,
    *,
    limits: ReaderLimits = DEFAULT_LIMITS,
    source_name: str | None = None,
) -> bytes:
    """Read raw bytes from ``path``, failing safe on OS errors or size overruns."""
    label = source_name or str(path)
    try:
        if not path.is_file():
            raise InputRejected(
                f"Source file not found or not a regular file: {label}",
                source=label,
                reason="missing_file",
            )
        size = path.stat().st_size
        if size > limits.max_file_bytes:
            raise InputRejected(
                f"Source file {label} ({size} bytes) exceeds limit ({limits.max_file_bytes} bytes)",
                source=label,
                reason="file_size_limit_exceeded",
            )
        with path.open("rb") as fh:
            data = fh.read(limits.max_file_bytes + 1)
    except InputRejected:
        raise
    except OSError as exc:
        raise InputRejected(
            f"Unable to read source file {label}: {exc}",
            source=label,
            reason="unreadable_file",
        ) from exc

    if len(data) > limits.max_file_bytes:
        raise InputRejected(
            f"Source file {label} exceeds limit ({limits.max_file_bytes} bytes)",
            source=label,
            reason="file_size_limit_exceeded",
        )
    return data
