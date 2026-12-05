"""Server-side sessions for the Maker, Checker and Admin workspaces."""

from contextlib import closing, contextmanager
import hashlib
import hmac
import secrets
import sqlite3
import time

from fastapi import HTTPException

from mcv.app.accounts import AccountsRefused, account_credential
from mcv.app.authz import Refused
from mcv.app.keys import KeyRefused, data_dir, get_key


TTL = 8 * 3600


def workspace_data_directory(request):
    service = getattr(request.app.state, "service", None)
    return service.store.path.parent if service is not None else data_dir()


@contextmanager
def _sessions(request):
    directory = workspace_data_directory(request)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(directory / "web-sessions.sqlite3", timeout=10)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS sessions
                          (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires INTEGER NOT NULL)""")
            yield db
    except (OSError, sqlite3.Error, KeyRefused) as error:
        raise HTTPException(503, "Session storage or signing key unavailable") from error


def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _signature(account, nonce, expires):
    return hmac.new(account.session_key(get_key("session")), f"{nonce}.{expires}".encode(), hashlib.sha256).hexdigest()


def start_session(request, account, previous):
    now = int(time.time())
    expires = now + TTL
    nonce = secrets.token_urlsafe(32)
    with _sessions(request) as db:
        token = f"{nonce}.{_signature(account, nonce, expires)}"
        db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
        if previous:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(previous),))
        db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_digest(token), account.actor.user, expires))
    return token


def session_actor(request, token):
    if not token or len(token) > 128 or not token.isascii():
        return None
    nonce, _, signature = token.partition(".")
    if len(nonce) != 43 or len(signature) != 64:
        return None
    with _sessions(request) as db:
        record = db.execute("SELECT username, expires FROM sessions WHERE token_hash = ? AND expires > ?",
                            (_digest(token), int(time.time()))).fetchone()
        if record is None:
            return None
        try:
            account = account_credential(record[0])
        except (AccountsRefused, Refused):
            return None
        if account.actor and account.verifier and hmac.compare_digest(
                _signature(account, nonce, record[1]), signature):
            return account.actor
    return None


def end_session(request, token):
    if token:
        with _sessions(request) as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))

