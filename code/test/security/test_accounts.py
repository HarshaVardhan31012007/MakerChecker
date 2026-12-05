"""SIMULATED demo accounts and sign-in (AGENTS 11.2, 11.3, 11.7)."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from mcv.app import accounts
from mcv.app.accounts import AccountsRefused, current_actor, hash_password, load_users, sign_in, verify_password
from mcv.app.authz import Actor, Refused

USERS_FILE = Path(__file__).resolve().parents[2] / "config" / "users.yaml"
DEMO = "demo-only-password-for-tests"

SEEDED = [
    {"username": "maker1", "staff_id": "NAC800", "role": "operator"},
    {"username": "maker2", "staff_id": "NAC801", "role": "operator"},
    {"username": "maker3", "staff_id": "NAC802", "role": "operator"},
    {"username": "maker4", "staff_id": "NAC803", "role": "operator"},
    {"username": "maker5", "staff_id": "NAC804", "role": "operator"},
    {"username": "checker1", "staff_id": "NAC905", "role": "operator"},
    {"username": "checker2", "staff_id": "NAC906", "role": "operator"},
    {"username": "requestor101", "staff_id": "NAC101", "role": "operator"},
    {"username": "approver0", "staff_id": "NAC900", "role": "operator"},
    {"username": "admin1", "staff_id": "NAC950", "role": "admin"},
    {"username": "admin2", "staff_id": "NAC951", "role": "admin"},
    {"username": "admin3", "staff_id": "NAC952", "role": "admin"},
]


def test_seeded_admins_can_publish_the_baseline():
    # The service publishes the baseline only after two admins review it, neither of them its
    # author: one admin imports, two others approve. With fewer than three distinct admin staff
    # IDs the app could never get a ruleset, so it could never validate a case.
    admins = {u["staff_id"] for u in load_users(USERS_FILE) if u["role"] == "admin"}
    assert len(admins) >= 3

GOOD = """# SIMULATED demo accounts
label: SIMULATED
users:
  - {username: maker1, staff_id: NAC800, role: operator}
  - {username: admin1, staff_id: NAC950, role: admin}
"""


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", DEMO)


def write(tmp_path, text):
    path = tmp_path / "users.yaml"
    path.write_text(text, encoding="utf-8")
    return path


# --- the committed file ---------------------------------------------------------------

def test_committed_file_holds_the_seeded_demo_accounts():
    assert load_users() == SEEDED
    assert load_users(USERS_FILE) == SEEDED


def test_committed_file_is_labelled_simulated_and_holds_no_secrets():
    text = USERS_FILE.read_text(encoding="utf-8")
    assert text.startswith("# SIMULATED demo accounts")
    assert "password:" not in text
    assert "scrypt$" not in text and "password_hash" not in text


def test_load_users_returns_copies():
    first = load_users()
    first[0]["role"] = "admin"
    assert load_users()[0]["role"] == "operator"


# --- strict validation ----------------------------------------------------------------

BAD = {
    "duplicate username": GOOD.replace("admin1", "maker1"),
    "duplicate username by case": GOOD.replace("username: admin1", "username: MAKER1"),
    "duplicate staff id": GOOD.replace("NAC950", "NAC800"),
    "duplicate staff id by case": GOOD.replace("NAC950", "nac800"),
    "staff id with space": GOOD.replace("NAC950", "'NAC 950'"),
    "staff id with zero-width": GOOD.replace("NAC950", "NAC​950"),
    "staff id too long": GOOD.replace("NAC950", "N" * 33),
    "staff id empty": GOOD.replace("NAC950", "''"),
    "staff id slash": GOOD.replace("NAC950", "NAC/950"),
    "agent role": GOOD.replace("role: admin", "role: agent"),
    "unknown role": GOOD.replace("role: admin", "role: superadmin"),
    "role wrong case": GOOD.replace("role: admin", "role: Admin"),
    "missing role": GOOD.replace(", role: admin", ""),
    "extra user key": GOOD.replace("role: admin}", "role: admin, password: hunter2}"),
    "unknown root key": GOOD + "extra: 1\n",
    "missing label": GOOD.replace("label: SIMULATED\n", ""),
    "wrong label": GOOD.replace("label: SIMULATED", "label: REAL"),
    "users not a list": "label: SIMULATED\nusers: {username: maker1}\n",
    "users empty": "label: SIMULATED\nusers: []\n",
    "user not a mapping": "label: SIMULATED\nusers:\n  - maker1\n",
    "nested value": GOOD.replace("staff_id: NAC950", "staff_id: {a: b}"),
    "duplicate yaml key": GOOD.replace("role: admin}", "role: admin, role: operator}"),
    "anchor and alias": "label: SIMULATED\nusers:\n  - &a {username: maker1, staff_id: NAC800, role: operator}\n  - *a\n",
    "explicit tag": GOOD.replace("role: admin", "role: !!str admin"),
    "empty file": "",
    "bad username": GOOD.replace("username: admin1", "username: 'admin 1'"),
}


@pytest.mark.parametrize("text", BAD.values(), ids=BAD.keys())
def test_bad_file_is_refused_whole(tmp_path, text):
    with pytest.raises(AccountsRefused):
        load_users(write(tmp_path, text))


def test_good_custom_file_loads(tmp_path):
    assert load_users(write(tmp_path, GOOD)) == [
        {"username": "maker1", "staff_id": "NAC800", "role": "operator"},
        {"username": "admin1", "staff_id": "NAC950", "role": "admin"},
    ]


def test_missing_file_is_refused(tmp_path):
    with pytest.raises(AccountsRefused):
        load_users(tmp_path / "absent.yaml")


def test_yaml_goes_through_the_strict_loader(tmp_path, monkeypatch):
    seen = []
    real = accounts.load_strict

    def spy(text, kind):
        seen.append(kind)
        return real(text, kind)

    monkeypatch.setattr(accounts, "load_strict", spy)
    load_users(write(tmp_path, GOOD))
    assert seen == ["yaml"]


def test_no_unsafe_yaml_calls_in_source():
    source = Path(accounts.__file__).read_text(encoding="utf-8")
    for banned in ("safe_load", "yaml.load", "eval(", "pickle"):
        assert banned not in source


# --- passwords ------------------------------------------------------------------------

def test_hash_is_salted_scrypt_and_holds_no_plaintext():
    first, second = hash_password(DEMO), hash_password(DEMO)
    assert first.startswith("scrypt$") and second.startswith("scrypt$")
    assert first != second
    assert DEMO not in first
    assert verify_password(DEMO, first) and verify_password(DEMO, second)
    assert not verify_password(DEMO + "x", first)


@pytest.mark.parametrize("encoded", ["", "plain", "scrypt$1$2$3", "md5$aa$bb", "scrypt$16384$8$1$zz$zz", None])
def test_malformed_hash_never_verifies(encoded):
    assert verify_password(DEMO, encoded) is False


@pytest.mark.parametrize("password", ["", None, 123])
def test_empty_or_non_text_password_cannot_be_hashed(password):
    with pytest.raises(ValueError):
        hash_password(password)


# --- sign-in --------------------------------------------------------------------------

def test_sign_in_returns_the_actor(demo):
    assert sign_in("checker1", DEMO) == Actor(user="checker1", staff_id="NAC905", role="operator")
    assert sign_in("admin2", DEMO) == Actor(user="admin2", staff_id="NAC951", role="admin")


def test_sign_in_against_a_custom_file(demo, tmp_path):
    path = write(tmp_path, GOOD)
    assert sign_in("admin1", DEMO, users_path=path).staff_id == "NAC950"


@pytest.mark.parametrize("username,password", [
    ("checker1", "wrong"),
    ("checker1", DEMO + " "),
    ("checker1", ""),
    ("nobody", DEMO),
    ("Checker1", DEMO),
    (" checker1", DEMO),
    ("", DEMO),
    (None, DEMO),
    ("checker1", None),
    ("checker1", b"bytes"),
    ("checker1", "x" * 5000),
])
def test_failed_sign_in_says_the_same_thing(demo, username, password):
    with pytest.raises(Refused) as caught:
        sign_in(username, password)
    assert caught.value.code == "refused: sign-in failed"
    assert str(caught.value) == "refused: sign-in failed"


@pytest.mark.parametrize("value", [None, "", "   "])
def test_no_demo_password_means_nobody_signs_in(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("DEMO_PASSWORD", value)
    for password in ("", "   ", "password", "demo", "admin"):
        with pytest.raises(Refused):
            sign_in("checker1", password)


def test_sign_in_keeps_no_plaintext(demo):
    sign_in("checker1", DEMO)
    for value in vars(accounts).values():
        assert value != DEMO
        if isinstance(value, (dict, list, tuple, set)):
            assert DEMO not in repr(value)


# --- current actor --------------------------------------------------------------------

def test_current_actor_reads_a_validated_session():
    actor = Actor(user="checker1", staff_id="NAC905", role="operator")
    assert current_actor(SimpleNamespace(state=SimpleNamespace(actor=actor))) == actor


def test_current_actor_accepts_a_session_dict():
    request = SimpleNamespace(state=SimpleNamespace(actor={"user": "admin1", "staff_id": "NAC950", "role": "admin"}))
    assert current_actor(request) == Actor(user="admin1", staff_id="NAC950", role="admin")


@pytest.mark.parametrize("request_", [
    None,
    SimpleNamespace(),
    SimpleNamespace(state=SimpleNamespace()),
    SimpleNamespace(state=SimpleNamespace(actor=None)),
    SimpleNamespace(state=SimpleNamespace(actor={"user": "x", "staff_id": "", "role": "operator"})),
    SimpleNamespace(state=SimpleNamespace(actor={"user": "x", "staff_id": "NAC1", "role": "root"})),
    SimpleNamespace(state=SimpleNamespace(actor={"user": "x", "staff_id": "NAC1"})),
    SimpleNamespace(state=SimpleNamespace(actor="checker1")),
])
def test_current_actor_refuses_without_a_valid_session(request_):
    with pytest.raises(Refused) as caught:
        current_actor(request_)
    assert caught.value.code == "refused: not signed in"
