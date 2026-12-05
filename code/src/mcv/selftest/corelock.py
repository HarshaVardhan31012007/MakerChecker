"""`code/core.lock`: fingerprints of the frozen roots (AGENTS.md 6.1, I12).

Each line is `<relative path> sha256:<hex>`. A root's hash is SHA-256 over, for every file under it
(excluding `__pycache__`, `*.pyc` and hidden files), sorted by POSIX path relative to the repo root:
`relpath + "\\0" + sha256(file_bytes).hexdigest() + "\\n"`. Git text checkouts use LF fingerprints
even on Windows; other bytes are hashed unchanged. A root may also be a single file.
`engine_hash` is SHA-256 over the lock lines in order, written `sha256:<hex>`.

    python -m mcv.selftest.corelock            # check; exit 1 when the lock differs
    python -m mcv.selftest.corelock --write    # ONLY inside the core-change procedure (AGENTS.md 6.2)
"""

from __future__ import annotations

import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LOCK = REPO / "code" / "core.lock"
_GIT_TEXT = {".py", ".json", ".md", ".yaml", ".yml"}


@dataclass(frozen=True)
class LockReport:
    ok: bool
    problems: tuple[str, ...] = field(default_factory=tuple)
    engine_hash: str = ""


def root_hash(root: str, repo: Path = REPO) -> str:
    base = repo / root
    if base.is_file():
        files = [base]
    elif base.is_dir():
        files = [p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                 and p.suffix != ".pyc" and not any(part.startswith(".") for part in p.relative_to(base).parts)]
    else:
        raise FileNotFoundError(root)
    digest = hashlib.sha256()
    for rel, path in sorted((p.relative_to(repo).as_posix(), p) for p in files):
        data = path.read_bytes()
        if path.suffix in _GIT_TEXT:
            data = data.replace(b"\r\n", b"\n")
        digest.update(f"{rel}\0{hashlib.sha256(data).hexdigest()}\n".encode("utf-8"))
    return "sha256:" + digest.hexdigest()


def read_lock(lock: Path = LOCK) -> list[tuple[str, str]]:
    entries = []
    for number, line in enumerate(lock.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split(" ")
        if len(parts) != 2 or not parts[1].startswith("sha256:") or len(parts[1]) != 71:
            raise ValueError(f"core.lock line {number} is malformed")
        entries.append((parts[0], parts[1]))
    if not entries:
        raise ValueError("core.lock lists no roots")
    return entries


def engine_hash(lock: Path = LOCK) -> str:
    lines = "".join(f"{root} {digest}\n" for root, digest in read_lock(lock))
    return "sha256:" + hashlib.sha256(lines.encode("utf-8")).hexdigest()


def check(lock: Path = LOCK, repo: Path = REPO) -> LockReport:
    try:
        entries = read_lock(lock)
    except (OSError, ValueError) as error:
        return LockReport(False, (f"core.lock unreadable: {error}",))
    problems = []
    for root, recorded in entries:
        try:
            actual = root_hash(root, repo)
        except (OSError, FileNotFoundError):
            problems.append(f"{root}: missing")
            continue
        if actual != recorded:
            problems.append(f"{root}: changed since core.lock was written")
    return LockReport(not problems, tuple(problems), engine_hash(lock) if not problems else "")


def write(roots: list[str], lock: Path = LOCK, repo: Path = REPO) -> None:
    header = ("# Frozen roots and their fingerprints (AGENTS.md 6.1). Update ONLY with the core-change\n"
              "# procedure: python -m mcv.selftest.corelock --write, reviewed by a second person.\n")
    body = "".join(f"{root} {root_hash(root, repo)}\n" for root in roots)
    lock.write_text(header + body, encoding="utf-8")


def main(argv: list[str]) -> int:
    if argv == ["--write"]:
        write([root for root, _ in read_lock()] if LOCK.exists() else list(DEFAULT_ROOTS))
        print(engine_hash())
        return 0
    if argv:
        print("usage: python -m mcv.selftest.corelock [--write]", file=sys.stderr)
        return 2
    report = check()
    print(report.engine_hash if report.ok else "\n".join(report.problems))
    return 0 if report.ok else 1


DEFAULT_ROOTS = (
    "code/src/mcv/core",
    "code/src/mcv/rules/schema.py",
    "code/src/mcv/rules/fingerprint.py",
    "code/src/mcv/rules/direction.py",
    "code/src/mcv/selftest",
    "code/contracts",
    "code/src/mcv/app/authz.py",
    "code/src/mcv/app/accounts.py",
    "code/src/mcv/app/keys.py",
    "code/src/mcv/app/masking.py",
)

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
