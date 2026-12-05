"""mcv.core is pure: it imports only itself and the standard library, and nothing impure from that."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import mcv.core

CORE_DIR = Path(mcv.core.__file__).parent
# Standard-library modules that would let the core see the clock, network, randomness, files,
# processes or the environment.
IMPURE = {
    "time", "datetime", "calendar", "zoneinfo", "random", "secrets", "uuid", "os", "io", "pathlib",
    "shutil", "tempfile", "glob", "socket", "ssl", "http", "urllib", "ftplib", "smtplib", "subprocess",
    "multiprocessing", "threading", "asyncio", "sqlite3", "pickle", "marshal", "shelve", "importlib",
    "ctypes", "sys", "builtins", "inspect", "platform", "locale", "logging",
}
FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint"}


def _modules():
    return sorted(p for p in CORE_DIR.rglob("*.py") if "__pycache__" not in p.parts)


def _imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            yield "mcv.core" if node.level else (node.module or "")


def test_core_has_modules():
    assert len(_modules()) >= 4


def test_core_imports_only_itself_and_pure_stdlib():
    for path in _modules():
        for name in _imports(path):
            top = name.split(".")[0]
            if name.startswith("mcv"):
                assert name == "mcv.core" or name.startswith("mcv.core."), (path.name, name)
                continue
            assert top == "__future__" or top in sys.stdlib_module_names, (path.name, name)
            assert top not in IMPURE, (path.name, name)


def test_core_never_opens_files_or_evaluates_code():
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in FORBIDDEN_CALLS, (path.name, node.lineno, node.func.id)


def test_adapters_use_the_core_records():
    from mcv.adapters import models
    from mcv.core import model
    assert models.RequestRow is model.RequestRow and models.Inputs is model.Inputs
