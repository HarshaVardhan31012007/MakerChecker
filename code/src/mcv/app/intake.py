"""Capture the configured source directory for deterministic validation and replay."""

from base64 import b64decode, b64encode
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory


MAX_SNAPSHOT_BYTES = 20 * 1024 * 1024
MAX_SNAPSHOT_FILES = 128
SOURCE_EXTENSIONS = {".md", ".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xlsx", ".pdf", ".txt"}


def capture(directory):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError("Validation incomplete: configured input directory is unavailable")
    files, total = {}, 0
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("Source directory contains a symbolic link")
        if not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        with path.open("rb") as stream:
            body = stream.read(MAX_SNAPSHOT_BYTES - total + 1)
        total += len(body)
        if total > MAX_SNAPSHOT_BYTES or len(files) == MAX_SNAPSHOT_FILES:
            raise ValueError("Validation incomplete: source snapshot exceeds application limits")
        files[path.relative_to(directory).as_posix()] = b64encode(body).decode("ascii")
    if not files:
        raise ValueError("Validation incomplete: no supported input files were found")
    return files


def read_snapshot(snapshot, sources, load_inputs, load_header=None):
    with TemporaryDirectory(prefix="mcv-inputs-") as directory:
        root = Path(directory).resolve()
        for name, encoded in snapshot.items():
            relative = PurePosixPath(name)
            if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
                raise ValueError("Unsafe path in saved snapshot")
            path = root.joinpath(*relative.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b64decode(encoded, validate=True))
        headers = load_header(root, sources) if load_header else []
        return load_inputs(root, sources), list(headers)
