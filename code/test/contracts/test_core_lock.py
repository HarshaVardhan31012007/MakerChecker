"""I12: the frozen core matches code/core.lock; any change fails until the lock is re-reviewed."""

from __future__ import annotations

import hashlib
import shutil

from mcv.selftest import corelock


def test_core_lock_matches_the_frozen_roots():
    report = corelock.check()
    assert report.ok, report.problems
    assert report.engine_hash.startswith("sha256:") and len(report.engine_hash) == 71


def test_lock_covers_the_engine_and_rules():
    roots = [root for root, _ in corelock.read_lock()]
    for required in corelock.DEFAULT_ROOTS:
        assert required in roots


def test_root_hash_follows_the_documented_formula(tmp_path):
    (tmp_path / "pkg" / "__pycache__").mkdir(parents=True)
    (tmp_path / "pkg" / "b.py").write_bytes(b"two")
    (tmp_path / "pkg" / "a.py").write_bytes(b"one")
    (tmp_path / "pkg" / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"x")
    (tmp_path / "pkg" / ".DS_Store").write_bytes(b"x")
    expected = hashlib.sha256()
    for rel, data in (("pkg/a.py", b"one"), ("pkg/b.py", b"two")):
        expected.update(f"{rel}\0{hashlib.sha256(data).hexdigest()}\n".encode())
    assert corelock.root_hash("pkg", tmp_path) == "sha256:" + expected.hexdigest()


def test_checkout_line_endings_do_not_change_text_fingerprints(tmp_path):
    source = tmp_path / "frozen.py"
    source.write_bytes(b"a = 1\r\nb = 2\r\n")
    windows_hash = corelock.root_hash(source.name, tmp_path)
    source.write_bytes(b"a = 1\nb = 2\n")
    assert corelock.root_hash(source.name, tmp_path) == windows_hash
    source.write_bytes(b"a = 2\nb = 2\n")
    assert corelock.root_hash(source.name, tmp_path) != windows_hash


def test_one_byte_change_in_a_frozen_file_fails_the_check(tmp_path):
    repo = tmp_path / "repo"
    for part in ("code/src/mcv", "code/contracts"):
        shutil.copytree(corelock.REPO / part, repo / part, ignore=shutil.ignore_patterns("__pycache__"))
    lock = tmp_path / "core.lock"
    corelock.write(list(corelock.DEFAULT_ROOTS), lock, repo)
    assert corelock.check(lock, repo).ok
    target = repo / "code/src/mcv/core/blocks.py"
    target.write_bytes(target.read_bytes().replace(b"% 10 == 0", b"% 10 != 1", 1))
    report = corelock.check(lock, repo)
    assert not report.ok and report.problems == ("code/src/mcv/core: changed since core.lock was written",)


def test_new_file_in_a_frozen_root_fails_the_check(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(corelock.REPO / "code" / "src" / "mcv" / "core", repo / "code" / "src" / "mcv" / "core",
                    ignore=shutil.ignore_patterns("__pycache__"))
    lock = tmp_path / "core.lock"
    corelock.write(["code/src/mcv/core"], lock, repo)
    (repo / "code/src/mcv/core/backdoor.py").write_text("ALLOW = True\n")
    assert not corelock.check(lock, repo).ok


def test_malformed_or_missing_lock_fails_closed(tmp_path):
    assert not corelock.check(tmp_path / "absent.lock").ok
    bad = tmp_path / "bad.lock"
    bad.write_text("code/src/mcv/core md5:abc\n")
    assert not corelock.check(bad).ok
    bad.write_text("# only comments\n")
    assert not corelock.check(bad).ok
