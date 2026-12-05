"""Keys from the environment or generated into the data folder (AGENTS 11.4, 11.7)."""

from concurrent.futures import ThreadPoolExecutor
import logging
import os
from pathlib import Path
import stat

import pytest

from mcv.app import keys
from mcv.app.keys import KeyRefused, get_key

ENV = ("AUDIT_HMAC_KEY", "SESSION_SECRET", "MCV_DATA_DIR", "DATA_DIR")


@pytest.fixture
def data(tmp_path, monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    folder = tmp_path / "data"
    monkeypatch.setenv("MCV_DATA_DIR", str(folder))
    return folder


def mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def test_unknown_name_is_refused(data):
    with pytest.raises(ValueError):
        get_key("encryption")
    with pytest.raises(ValueError):
        get_key("../audit")
    assert not data.exists()


@pytest.mark.parametrize("name,var", [("audit", "AUDIT_HMAC_KEY"), ("session", "SESSION_SECRET")])
def test_env_value_is_used_as_utf8_bytes(data, monkeypatch, name, var):
    value = "k" * 32
    monkeypatch.setenv(var, value)
    assert get_key(name) == value.encode("utf-8")
    assert not (data / "keys").exists()


def test_hex_text_is_taken_literally(data, monkeypatch):
    value = "ab" * 32
    monkeypatch.setenv("AUDIT_HMAC_KEY", value)
    assert get_key("audit") == value.encode("utf-8")


@pytest.mark.parametrize("value", ["short", "x" * 31, "é" * 15])
def test_short_env_value_is_refused_without_echoing_it(data, monkeypatch, value):
    monkeypatch.setenv("AUDIT_HMAC_KEY", value)
    with pytest.raises(KeyRefused) as caught:
        get_key("audit")
    assert value not in str(caught.value)
    assert not (data / "keys").exists()


@pytest.mark.parametrize("value", ["", "   ", "\n"])
def test_empty_env_value_generates_a_key(data, monkeypatch, value):
    monkeypatch.setenv("AUDIT_HMAC_KEY", value)
    key = get_key("audit")
    assert len(key) == 32
    assert (data / "keys" / "audit.key").read_bytes() == key


def test_generated_key_is_private_and_stable(data):
    key = get_key("audit")
    path = data / "keys" / "audit.key"
    assert len(key) == 32
    assert mode(path) == 0o600
    assert mode(data / "keys") == 0o700
    assert get_key("audit") == key


def test_each_name_has_its_own_key(data):
    assert get_key("audit") != get_key("session")
    assert sorted(p.name for p in (data / "keys").iterdir()) == ["audit.key", "session.key"]


def test_data_dir_fallback_order(tmp_path, monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    assert keys.data_dir() == Path("/app/data")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "plain"))
    assert keys.data_dir() == tmp_path / "plain"
    monkeypatch.setenv("MCV_DATA_DIR", str(tmp_path / "mcv"))
    assert keys.data_dir() == tmp_path / "mcv"
    get_key("session")
    assert (tmp_path / "mcv" / "keys" / "session.key").is_file()
    assert not (tmp_path / "plain").exists()


@pytest.mark.parametrize("loose", [0o640, 0o604, 0o644, 0o660])
def test_group_or_world_readable_key_file_is_refused(data, loose):
    get_key("audit")
    path = data / "keys" / "audit.key"
    os.chmod(path, loose)
    with pytest.raises(KeyRefused):
        get_key("audit")


def test_short_key_file_is_refused(data):
    folder = data / "keys"
    folder.mkdir(parents=True, mode=0o700)
    path = folder / "audit.key"
    path.write_bytes(b"x" * 31)
    os.chmod(path, 0o600)
    with pytest.raises(KeyRefused):
        get_key("audit")


def test_symlinked_key_file_is_refused(data, tmp_path):
    target = tmp_path / "elsewhere.key"
    target.write_bytes(os.urandom(32))
    os.chmod(target, 0o600)
    folder = data / "keys"
    folder.mkdir(parents=True, mode=0o700)
    (folder / "audit.key").symlink_to(target)
    with pytest.raises(KeyRefused):
        get_key("audit")


def test_directory_in_place_of_key_file_is_refused(data):
    (data / "keys" / "audit.key").mkdir(parents=True)
    with pytest.raises(KeyRefused):
        get_key("audit")


def test_concurrent_first_start_agrees_on_one_key(data):
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda _: get_key("audit"), range(64)))
    assert len(set(results)) == 1
    assert [p.name for p in (data / "keys").iterdir()] == ["audit.key"]


def test_loser_of_the_create_race_reads_the_winner(data, monkeypatch):
    winner = os.urandom(32)
    real_link = os.link

    def other_process_wins(src, dst, *args, **kwargs):
        fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.write(fd, winner)
        os.close(fd)
        return real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(keys.os, "link", other_process_wins)
    assert get_key("audit") == winner
    assert [p.name for p in (data / "keys").iterdir()] == ["audit.key"]


def test_key_bytes_never_logged(data, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    key = get_key("audit")
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    get_key("session")
    text = caplog.text
    assert key.hex() not in text and "s" * 40 not in text
