"""One permission check, deny by default (AGENTS 0.7, 5.3, 11.1, I10)."""

import itertools
import re
from pathlib import Path

import pytest

from mcv.app.authz import ACTIONS, ROLES, Actor, Refused, authorize

OPERATOR = Actor(user="checker1", staff_id="NAC905", role="operator")
ADMIN = Actor(user="admin1", staff_id="NAC950", role="admin")
AGENT = Actor(user="agent1", staff_id="NAC960", role="agent")
BY_ROLE = {"operator": OPERATOR, "admin": ADMIN, "agent": AGENT}

# The full action x role matrix, written out by hand from AGENTS 11.1. The implementation's
# table must equal this exactly; anything outside it is refused.
EXPECTED = {
    #                      operator admin  agent
    "list_cases":          (True,   True,  True),
    "get_case":            (True,   True,  False),
    "run_all":             (True,   True,  True),
    "submit":              (True,   False, False),
    "decide":              (True,   False, False),
    "approve":             (True,   False, False),
    "investigate":         (True,   False, False),
    "propose":             (True,   True,  True),
    "replay_proposal":     (True,   True,  False),
    "list_proposals":      (True,   True,  False),
    "baseline_import":     (False,  True,  False),
    "approve_proposal":    (False,  True,  False),
    "reject_proposal":     (False,  True,  False),
    "revert":              (False,  True,  False),
    "verify":              (True,   True,  True),
    "replay":              (True,   True,  False),
    "export_csv":          (True,   True,  False),
    "issue_agent_token":   (False,  True,  False),
    "revoke_agent_token":  (False,  True,  False),
    "read_own_audit_log":  (True,   True,  False),
    "read_audit_log":      (False,  True,  False),
    "manage_users":        (False,  False, False),
}
DECIDING = {"decide", "approve", "investigate"}
RULE_APPROVAL = {"approve_proposal", "reject_proposal", "baseline_import"}


def test_table_matches_the_spec_exactly():
    assert ROLES == ("operator", "admin", "agent")
    assert {action: tuple(ACTIONS[action][role] for role in ROLES) for action in ACTIONS} == EXPECTED


@pytest.mark.parametrize("action,role", list(itertools.product(sorted(EXPECTED), ROLES)))
def test_matrix(action, role):
    allowed = EXPECTED[action][ROLES.index(role)]
    if allowed:
        assert authorize(BY_ROLE[role], action, "REQ-1001") is True
    else:
        with pytest.raises(Refused) as caught:
            authorize(BY_ROLE[role], action, "REQ-1001")
        assert caught.value.code == "refused: not permitted"


def test_every_service_action_is_in_the_table():
    service = Path(__file__).resolve().parents[2] / "src" / "mcv" / "app" / "service.py"
    used = set(re.findall(r'_actor\(ledger, actor, "([a-z_]+)"', service.read_text(encoding="utf-8")))
    used |= {"baseline_import"}  # passed through a conditional expression
    assert used, "service actions were not found"
    assert used <= set(ACTIONS)


@pytest.mark.parametrize("action", sorted(DECIDING))
def test_admin_never_decides(action):
    with pytest.raises(Refused):
        authorize(ADMIN, action, "REQ-1001")


@pytest.mark.parametrize("action", sorted(DECIDING | RULE_APPROVAL | {"revert", "manage_users"}))
def test_agent_never_decides_approves_reverts_or_manages_users(action):
    with pytest.raises(Refused):
        authorize(AGENT, action, "REQ-1001")


@pytest.mark.parametrize("role", ROLES)
def test_nobody_manages_users_in_the_app(role):
    with pytest.raises(Refused):
        authorize(BY_ROLE[role], "manage_users")


@pytest.mark.parametrize("action", ["", "DECIDE", "decide ", "delete_case", "approve_all", None, 3, "__class__"])
def test_unknown_action_is_refused(action):
    with pytest.raises(Refused) as caught:
        authorize(OPERATOR, action)
    assert caught.value.code == "refused: unknown action"


@pytest.mark.parametrize("role", ["", "superadmin", "root", "checker", "maker", None, 1, "admin​"])
def test_unknown_role_is_refused(role):
    with pytest.raises(Refused) as caught:
        authorize({"user": "x", "staff_id": "NAC1", "role": role}, "list_cases")
    assert caught.value.code == "refused: unknown role"


def test_role_case_and_surrounding_space_are_tolerated():
    assert authorize({"user": "a", "staff_id": "NAC950", "role": " ADMIN "}, "revert") is True


@pytest.mark.parametrize("staff", [None, "", "   ", "​", " ", 905])
def test_missing_or_blank_staff_id_is_refused(staff):
    with pytest.raises(Refused) as caught:
        authorize({"user": "checker1", "staff_id": staff, "role": "operator"}, "list_cases")
    assert caught.value.code == "refused: missing staff id"


def test_missing_actor_is_refused():
    with pytest.raises(Refused):
        authorize(None, "list_cases")


def test_dict_actor_is_accepted():
    assert authorize({"user": "checker1", "staff_id": "NAC905", "role": "operator"}, "decide", "REQ-1002") is True


def test_object_with_attributes_is_accepted():
    class Person:
        user, staff_id, role = "checker1", "NAC905", "operator"

    assert authorize(Person(), "decide") is True


def test_agent_actor_type_overrides_a_person_role():
    # An account flagged as an agent is an agent, whatever role string it carries (I10).
    actor = {"user": "agent1", "staff_id": "NAC960", "role": "operator", "actor_type": "agent"}
    with pytest.raises(Refused):
        authorize(actor, "decide", "REQ-1001")
    assert authorize(actor, "list_cases") is True


def test_unknown_actor_type_is_refused():
    actor = {"user": "x", "staff_id": "NAC905", "role": "operator", "actor_type": "robot"}
    with pytest.raises(Refused) as caught:
        authorize(actor, "list_cases")
    assert caught.value.code == "refused: unknown role"


def test_admin_cannot_approve_their_own_proposal_when_author_is_known():
    proposal = {"proposal_id": "p-1", "author": "nac950"}
    with pytest.raises(Refused) as caught:
        authorize(ADMIN, "approve_proposal", proposal)
    assert caught.value.code == "refused: separation of duty"
    assert authorize(Actor("admin2", "NAC951", "admin"), "approve_proposal", proposal) is True


def test_table_cannot_be_changed_at_runtime():
    with pytest.raises(TypeError):
        ACTIONS["manage_users"] = {"operator": True, "admin": True, "agent": True}
    with pytest.raises(TypeError):
        ACTIONS["decide"]["admin"] = True


def test_refused_is_a_permission_error_with_a_stable_code():
    error = Refused("refused: not permitted")
    assert isinstance(error, PermissionError)
    assert error.code == "refused: not permitted"
    assert str(error) == "refused: not permitted"
