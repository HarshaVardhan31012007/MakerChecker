"""Capture the configured source directory for deterministic validation and replay."""

from base64 import b64decode, b64encode
from collections.abc import Mapping
from dataclasses import replace
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from mcv.core.model import DocumentFile, Inputs


MAX_SNAPSHOT_BYTES = 20 * 1024 * 1024
MAX_SNAPSHOT_FILES = 128
SOURCE_EXTENSIONS = {".md", ".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xlsx", ".pdf", ".txt"}


def capture(directory, *supplements):
    files, total = {}, 0
    for source in (directory, *supplements):
        total = capture_directory(source, files, total)
    if not files:
        raise ValueError("Validation incomplete: no supported input files were found")
    return files


def capture_directory(directory, files, total):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError("Validation incomplete: configured input directory is unavailable")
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
        name = path.relative_to(directory).as_posix()
        if name in files:
            raise ValueError("Configured input directories contain overlapping source paths")
        files[name] = b64encode(body).decode("ascii")
    return total


def snapshot_path(name):
    relative = PurePosixPath(name)
    if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
        raise ValueError("Source paths must be relative to the saved snapshot")
    return relative


def read_snapshot(snapshot, sources, load_inputs, load_header=None):
    if isinstance(sources, Mapping):
        for spec in sources.values():
            for key in ("path", "file"):
                if isinstance(spec, Mapping) and spec.get(key):
                    snapshot_path(str(spec[key]))
    with TemporaryDirectory(prefix="mcv-inputs-") as directory:
        root = Path(directory).resolve()
        for name, encoded in snapshot.items():
            path = root.joinpath(*snapshot_path(name).parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b64decode(encoded, validate=True))
        headers = load_header(root, sources) if load_header else []
        inputs = load_inputs(root, sources)
        if isinstance(inputs, Inputs):
            references = sorted({row.document_ref.strip() for row in inputs.evidence} & snapshot.keys())
            documents = tuple(DocumentFile(ref, sha256(root.joinpath(*snapshot_path(ref).parts).read_bytes()).hexdigest())
                              for ref in references)
            inputs = replace(inputs, documents=documents)
        return inputs, list(headers)
