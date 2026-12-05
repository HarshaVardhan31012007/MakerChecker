"""The one permission check and separation of duty (AGENTS 0.7, 5.3, 11.1, 11.2, I2, I10).

Every action from the web, the CLI or an agent goes through ``authorize`` first.
It denies by default: an action, role or actor type that is not in the table
below is refused, and so is an actor without a staff ID.

``check_duty`` runs before a decision is saved. It refuses a Checker whose
staff ID equals the request's requestor, approver, executor (when a source maps
one) or the case's submitter. Staff IDs are compared after removing every
disguise we know of: case, surrounding or inner whitespace, non-breaking
spaces, zero-width and other invisible format characters, and full-width
look-alikes (Unicode NFKC). Folding only ever makes more IDs equal, so it can
only add refusals, never remove one.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
import unicodedata

ROLES = ("operator", "admin", "agent")

REFUSED_ACTION = "refused: unknown action"
REFUSED_ROLE = "refused: unknown role"
REFUSED_STAFF = "refused: missing staff id"
REFUSED_PERMISSION = "refused: not permitted"
REFUSED_DUTY = "refused: separation of duty"
REFUSED_DUTY_DATA = "refused: duty data missing"


class Refused(PermissionError):
    """A refusal with a stable, machine-readable ``code``."""

    def __init__(self, code: str = REFUSED_PERMISSION):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Actor:
    user: str
    staff_id: str
    role: str  # "operator" | "admin" | "agent"


def _row(operator: bool, admin: bool, agent: bool):
    return MappingProxyType({"operator": operator, "admin": admin, "agent": agent})


# Action -> role -> allowed. Names are the ones mcv.app.service passes to _actor,
# plus the AGENTS 11.1 actions it does not use yet. Anything missing is refused.
ACTIONS = MappingProxyType({
    # View cases and results (agents: verdict-only list, never the full case)
    "list_cases":          _row(True,  True,  True),
    "get_case":            _row(True,  True,  False),
    # Run validation
    "run_all":             _row(True,  True,  True),
    # Submit a case (as Maker)
    "submit":              _row(True,  False, False),
    # Approve or Investigate (as Checker); Admin never, agents never (I10)
    "decide":              _row(True,  False, False),
    "approve":             _row(True,  False, False),
    "investigate":         _row(True,  False, False),
    # Rule lifecycle: anyone may propose; only Admins approve, reject, revert
    "propose":             _row(True,  True,  True),
    "replay_proposal":     _row(True,  True,  False),
    "list_proposals":      _row(True,  True,  False),
    "baseline_import":     _row(False, True,  False),
    "approve_proposal":    _row(False, True,  False),
    "reject_proposal":     _row(False, True,  False),
    "revert":              _row(False, True,  False),
    # Integrity and reading
    "verify":              _row(True,  True,  True),
    "replay":              _row(True,  True,  False),
    "export_csv":          _row(True,  True,  False),
    "read_own_audit_log":  _row(True,  True,  False),
    "read_audit_log":      _row(False, True,  False),
    # Agent tokens are issued by a person with the Admin role
    "issue_agent_token":   _row(False, True,  False),
    "revoke_agent_token":  _row(False, True,  False),
    # Users are seeded from users.yaml; nobody manages them in the app tonight
    "manage_users":        _row(False, False, False),
})

_SELF_APPROVAL_GUARDED = frozenset({"approve_proposal"})


def _get(value, name, default=None):
    if isinstance(value, Mapping):
        return value.get(name, default)
    return getattr(value, name, default)


def normalize_staff_id(value) -> str:
    """Fold a staff ID for comparison; returns "" when nothing real is left."""
    if not isinstance(value, str):
        return ""
    folded = unicodedata.normalize("NFKC", value)
    kept = "".join(ch for ch in folded
                   if not ch.isspace() and unicodedata.category(ch) not in {"Cf", "Zs", "Zl", "Zp", "Cc"})
    return kept.casefold()


def _staff_of(actor) -> str:
    staff = normalize_staff_id(_get(actor, "staff_id"))
    if not staff:
        raise Refused(REFUSED_STAFF)
    return staff


def _role_of(actor) -> str:
    actor_type = _get(actor, "actor_type")
    if actor_type is not None:
        if not isinstance(actor_type, str) or actor_type.strip().lower() not in {"person", "agent"}:
            raise Refused(REFUSED_ROLE)
        if actor_type.strip().lower() == "agent":
            return "agent"
    role = _get(actor, "role")
    if not isinstance(role, str) or role.strip().lower() not in ROLES:
        raise Refused(REFUSED_ROLE)
    return role.strip().lower()


def _author_of(obj) -> str:
    if obj is None or isinstance(obj, str):
        return ""
    for key in ("author_staff_id", "author"):
        value = _get(obj, key)
        if value is not None:
            nested = _get(value, "staff_id") if not isinstance(value, str) else value
            return normalize_staff_id(nested)
    return ""


def authorize(actor, action, obj=None) -> bool:
    """Return True if ``actor`` may perform ``action``; otherwise raise Refused."""
    if not isinstance(action, str) or action not in ACTIONS:
        raise Refused(REFUSED_ACTION)
    if actor is None:
        raise Refused(REFUSED_STAFF)
    staff = _staff_of(actor)
    role = _role_of(actor)
    if ACTIONS[action][role] is not True:
        raise Refused(REFUSED_PERMISSION)
    if action in _SELF_APPROVAL_GUARDED and _author_of(obj) == staff:
        raise Refused(REFUSED_DUTY)
    return True


def _people(header, *names):
    return [_get(header, name) for name in names if _get(header, name) is not None]


def check_duty(actor, header, submitter) -> bool:
    """Return True if ``actor`` may check this case; otherwise raise Refused.

    ``header`` is a HeaderRow-like object or dict (``requestor``/``approver``,
    or the raw ``requestor_id``/``approver_id``). ``submitter`` is the
    submitter's staff ID. A non-empty ``executor`` is checked too.
    """
    if actor is None:
        raise Refused(REFUSED_STAFF)
    staff = _staff_of(actor)
    if header is None:
        raise Refused(REFUSED_DUTY_DATA)
    requestors = [normalize_staff_id(v) for v in _people(header, "requestor", "requestor_id")]
    approvers = [normalize_staff_id(v) for v in _people(header, "approver", "approver_id")]
    submitter_id = normalize_staff_id(submitter)
    if not any(requestors) or not any(approvers) or not submitter_id:
        raise Refused(REFUSED_DUTY_DATA)
    executors = [normalize_staff_id(v) for v in _people(header, "executor", "executor_id")]
    people = {person for person in (*requestors, *approvers, *executors, submitter_id) if person}
    if staff in people:
        raise Refused(REFUSED_DUTY)
    return True
