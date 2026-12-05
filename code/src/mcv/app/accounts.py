"""SIMULATED demo accounts and sign-in (AGENTS 11.2, 11.3, 11.7).

Accounts come from ``code/config/users.yaml``, read only through the strict
loader and validated whole. A configured credential file selects individual
passwords for both web and CLI. DEMO_PASSWORD enables shared demo sign-in.
Passwords are checked with salted scrypt and ``hmac.compare_digest``; no
plaintext is kept after a call returns.

Sessions and cookies belong to the Features and UI lanes. ``current_actor``
only re-validates an actor they have already put on ``request.state.actor``.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import re

from mcv.app.authz import Actor, Refused
from mcv.rules.loader import load_strict

USERS_FILE = Path(__file__).resolve().parents[3] / "config" / "users.yaml"

ROLES = frozenset({"operator", "admin"})
STAFF_ID = re.compile(r"[A-Za-z0-9_-]{1,32}")
USERNAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_USER_KEYS = frozenset({"username", "staff_id", "role"})
_ROOT_KEYS = frozenset({"label", "users"})
_MAX_FILE_BYTES = 64 * 1024
_MAX_PASSWORD = 1024

SIGN_IN_FAILED = "refused: sign-in failed"
NOT_SIGNED_IN = "refused: not signed in"

# scrypt cost: n=2**14, r=8, p=1 (about 16 MiB), 16-byte salt, 32-byte hash.
_N, _R, _P, _SALT, _LEN = 2 ** 14, 8, 1, 16, 32
_DUMMY_HASH = "scrypt$16384$8$1$" + "00" * 16 + "$" + "00" * 32
_OPERATOR_DESKS = {"maker1": "maker", "maker2": "maker", "maker3": "maker", "maker4": "maker", "maker5": "maker",
                   "checker1": "checker", "checker2": "checker",
                   "requestor101": "checker", "approver0": "checker"}


def workspace_for(actor):
    if actor.role == "admin":
        return "admin"
    return _OPERATOR_DESKS.get(actor.user) if actor.role == "operator" else None


class AccountsRefused(ValueError):
    """users.yaml is missing or invalid; no account is loaded."""


def load_users(path=None) -> list[dict]:
    """Return every account as {username, staff_id, role}, or raise AccountsRefused."""
    path = Path(path) if path is not None else USERS_FILE
    try:
        with open(path, "rb") as source:
            data = source.read(_MAX_FILE_BYTES + 1)
        if len(data) > _MAX_FILE_BYTES:
            raise AccountsRefused("refused: users file is too large")
        raw = load_strict(data.decode("utf-8"), "yaml")
    except AccountsRefused:
        raise
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise AccountsRefused("refused: users file cannot be read") from error
    return _validate(raw)


def _validate(raw) -> list[dict]:
    if not isinstance(raw, dict) or set(raw) != _ROOT_KEYS:
        raise AccountsRefused("refused: users file needs exactly 'label' and 'users'")
    if raw["label"] != "SIMULATED":
        raise AccountsRefused("refused: users file must be labelled SIMULATED")
    entries = raw["users"]
    if not isinstance(entries, list) or not entries:
        raise AccountsRefused("refused: 'users' must be a non-empty list")
    users, names, staff = [], set(), set()
    for number, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict) or set(entry) != _USER_KEYS:
            raise AccountsRefused(f"refused: user {number} needs exactly username, staff_id and role")
        username, staff_id, role = entry["username"], entry["staff_id"], entry["role"]
        if not isinstance(username, str) or not USERNAME.fullmatch(username):
            raise AccountsRefused(f"refused: user {number} has an invalid username")
        if not isinstance(staff_id, str) or not STAFF_ID.fullmatch(staff_id):
            raise AccountsRefused(f"refused: user {number} has an invalid staff_id")
        if not isinstance(role, str) or role not in ROLES:
            raise AccountsRefused(f"refused: user {number} has an unknown role")
        if username.casefold() in names:
            raise AccountsRefused(f"refused: user {number} repeats a username")
        if staff_id.casefold() in staff:
            raise AccountsRefused(f"refused: user {number} repeats a staff_id")
        names.add(username.casefold())
        staff.add(staff_id.casefold())
        users.append({"username": username, "staff_id": staff_id, "role": role})
    return users


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=_LEN)


def hash_password(password: str) -> str:
    """Salted scrypt hash for storage: scrypt$n$r$p$salt_hex$hash_hex."""
    if not isinstance(password, str) or not password or len(password) > _MAX_PASSWORD:
        raise ValueError("password must be non-empty text")
    salt = os.urandom(_SALT)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password, encoded) -> bool:
    if not isinstance(password, str) or not isinstance(encoded, str) or len(password) > _MAX_PASSWORD:
        return False
    parts = encoded.split("$")
    if len(parts) != 6 or parts[:4] != ["scrypt", str(_N), str(_R), str(_P)]:
        return False
    try:
        salt, expected = bytes.fromhex(parts[4]), bytes.fromhex(parts[5])
    except ValueError:
        return False
    if len(salt) != _SALT or len(expected) != _LEN:
        return False
    return hmac.compare_digest(_scrypt(password, salt), expected)


@dataclass(frozen=True)
class AccountCredential:
    actor: Actor | None
    individual: bool
    verifier: str = field(repr=False)

    def session_key(self, secret):
        """Bind a session signature to the credential and assigned identity at sign-in."""
        context = [self.actor.user, self.actor.staff_id, self.actor.role, workspace_for(self.actor),
                   self.individual, self.verifier]
        return hmac.digest(secret, json.dumps(context, separators=(",", ":")).encode(), "sha256")


def account_credential(username, *, users_path=None):
    account = next((u for u in load_users(users_path) if u["username"] == username), None)
    actor = Actor(account["username"], account["staff_id"], account["role"]) if account else None
    path = os.environ.get("MCV_WEB_PASSWORDS_FILE")
    if path:
        try:
            with Path(path).open(encoding="utf-8") as source:
                credentials = json.load(source)
            if not isinstance(credentials, dict):
                raise ValueError
        except (OSError, ValueError) as error:
            raise Refused(SIGN_IN_FAILED) from error
        verifier = credentials.get(username) if isinstance(username, str) else None
        return AccountCredential(actor, True, verifier if isinstance(verifier, str) else "")
    return AccountCredential(actor, False, os.environ.get("DEMO_PASSWORD", ""))


def authenticate(username, password, *, users_path=None):
    account = account_credential(username, users_path=users_path)
    usable = isinstance(password, str) and 0 < len(password) <= _MAX_PASSWORD
    if account.individual:
        matched = verify_password(password, account.verifier or _DUMMY_HASH)
    elif account.verifier.strip():
        salt = os.urandom(_SALT)
        matched = hmac.compare_digest(_scrypt(account.verifier, salt), _scrypt(password if usable else "", salt))
    else:
        matched = False
    if not (matched and usable and account.actor and account.verifier):
        raise Refused(SIGN_IN_FAILED)
    return account


def sign_in(username, password, *, users_path=None) -> Actor:
    return authenticate(username, password, users_path=users_path).actor


def current_actor(request) -> Actor:
    """Return the actor a session layer stored on request.state.actor, re-validated."""
    found = getattr(getattr(request, "state", None), "actor", None)
    if isinstance(found, Actor):
        found = {"user": found.user, "staff_id": found.staff_id, "role": found.role}
    if not isinstance(found, Mapping):
        raise Refused(NOT_SIGNED_IN)
    user, staff_id, role = found.get("user"), found.get("staff_id"), found.get("role")
    if (not isinstance(user, str) or not user or not isinstance(staff_id, str)
            or not STAFF_ID.fullmatch(staff_id) or not isinstance(role, str) or role not in ROLES):
        raise Refused(NOT_SIGNED_IN)
    return Actor(user=user, staff_id=staff_id, role=role)
