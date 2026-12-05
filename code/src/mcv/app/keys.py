"""Secret keys for the audit chain and sessions (AGENTS 11.4, 11.7).

    get_key("audit")    AUDIT_HMAC_KEY
    get_key("session")  SESSION_SECRET

Rule for an environment value: if the variable is set and not blank, its
UTF-8 bytes (surrounding whitespace removed) are the key, taken literally,
and must be at least 32 bytes. No hex or base64 decoding is attempted, so one
string always means one key.

If the variable is unset or blank, the key is a file in the data folder
(``MCV_DATA_DIR``, else ``DATA_DIR``, else ``/app/data``) at
``keys/<name>.key``. On first use 32 bytes from ``secrets.token_bytes`` are
written to a private temporary file (O_CREAT|O_EXCL, mode 0600) and
hard-linked into place, so the key file appears complete or not at all. If
two processes start at once, the loser's link fails and it reads the
winner's key. A key file that is a symlink, not a regular file, readable or
writable by group or others, or shorter than 32 bytes is refused.

Key bytes are never logged or put into error messages.
"""

import os
from pathlib import Path
import secrets
import stat

MIN_BYTES = 32
_SOURCES = {"audit": "AUDIT_HMAC_KEY", "session": "SESSION_SECRET"}
_MAX_FILE_BYTES = 4096


class KeyRefused(ValueError):
    """A configured or stored key cannot be used."""


def data_dir() -> Path:
    for var in ("MCV_DATA_DIR", "DATA_DIR"):
        value = os.environ.get(var, "").strip()
        if value:
            return Path(value)
    return Path("/app/data")


def get_key(name: str) -> bytes:
    if not isinstance(name, str) or name not in _SOURCES:
        raise ValueError("unknown key name")
    var = _SOURCES[name]
    configured = os.environ.get(var, "").strip()
    if configured:
        key = configured.encode("utf-8")
        if len(key) < MIN_BYTES:
            raise KeyRefused(f"refused: {var} must be at least {MIN_BYTES} bytes")
        return key
    return _from_file(name)


def _keys_dir() -> Path:
    folder = data_dir() / "keys"
    os.makedirs(folder, mode=0o700, exist_ok=True)
    info = os.lstat(folder)
    if not stat.S_ISDIR(info.st_mode):
        raise KeyRefused("refused: key folder is not a directory")
    if stat.S_IMODE(info.st_mode) != 0o700:
        os.chmod(folder, 0o700)
    return folder


def _from_file(name: str) -> bytes:
    folder = _keys_dir()
    path = folder / f"{name}.key"
    try:
        return _read(path)
    except FileNotFoundError:
        pass
    _create(folder, path)
    return _read(path)


def _create(folder: Path, path: Path) -> None:
    temp = folder / f".{path.name}.{secrets.token_hex(8)}.tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        try:
            os.write(fd, secrets.token_bytes(MIN_BYTES))
            os.fsync(fd)
        finally:
            os.close(fd)
        try:
            os.link(temp, path)
        except FileExistsError:
            pass  # another process created it first; read theirs
    finally:
        os.unlink(temp)


def _read(path: Path) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        raise
    except OSError as error:
        raise KeyRefused(f"refused: key file {path.name} cannot be opened safely") from error
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise KeyRefused(f"refused: key file {path.name} is not a regular file")
        if info.st_mode & 0o077:
            raise KeyRefused(f"refused: key file {path.name} is readable or writable by others")
        data = os.read(fd, _MAX_FILE_BYTES + 1)
    finally:
        os.close(fd)
    if not MIN_BYTES <= len(data) <= _MAX_FILE_BYTES:
        raise KeyRefused(f"refused: key file {path.name} has the wrong length")
    return data
