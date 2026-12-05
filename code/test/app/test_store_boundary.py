"""mcv.store stays behind its boundary: no other lanes, no clock, no network, no string-built SQL values."""

from __future__ import annotations

import ast
from pathlib import Path

import mcv.store

STORE_DIR = Path(mcv.store.__file__).parent
# The spec store's modules. ledger.py is the app service's current ledger, moved here unchanged; it
# reads the clock and makes uuids itself, and leaves when the service moves to mcv.store.store.Store.
SPEC_FILES = ("__init__.py", "db.py", "audit.py", "store.py")
FORBIDDEN_PREFIXES = ("mcv.app", "mcv.api", "mcv.web", "mcv.cli")
FORBIDDEN_MODULES = {
    "time", "datetime", "calendar", "zoneinfo",           # clock: callers pass `at`
    "socket", "ssl", "http", "urllib", "requests", "httpx", "ftplib", "smtplib",  # network
    "random", "secrets", "uuid",                          # nothing random inside the store
    "pickle", "marshal", "shelve", "subprocess",
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:  # relative import: inside mcv.store
                base = "mcv.store" + ("." + base if base else "")
            names.add(base)
    return names


def test_store_has_the_prompt_files():
    for name in ("__init__.py", "schema.sql", "db.py", "audit.py", "store.py"):
        assert (STORE_DIR / name).is_file(), name


def test_no_imports_from_other_layers_clock_or_network():
    for py in (STORE_DIR / name for name in SPEC_FILES):
        for name in _imports(py):
            assert not name.startswith(FORBIDDEN_PREFIXES), (py.name, name)
            assert name.split(".")[0] not in FORBIDDEN_MODULES, (py.name, name)
            if name.startswith("mcv"):
                assert name.startswith("mcv.store"), (py.name, name)


def test_only_stdlib_imports():
    import sys
    for py in (STORE_DIR / name for name in SPEC_FILES):
        for name in _imports(py):
            top = name.split(".")[0]
            assert top in sys.stdlib_module_names or top in ("mcv", "__future__"), (py.name, name)


def test_no_values_formatted_into_sql():
    """execute() calls take a literal or a module constant, never an f-string or % / .format() result."""
    for py in (STORE_DIR / name for name in SPEC_FILES):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in ("execute", "executemany", "executescript") and node.args:
                sql = node.args[0]
                assert not isinstance(sql, ast.JoinedStr), (py.name, node.lineno)
                assert not (isinstance(sql, ast.BinOp) and isinstance(sql.op, ast.Mod)), (py.name, node.lineno)
                assert not (isinstance(sql, ast.Call) and isinstance(sql.func, ast.Attribute)
                            and sql.func.attr == "format"), (py.name, node.lineno)
