"""Web UI and JSON API router mounted by mcv.api.main."""

import base64
import hashlib
import hmac
import json
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import time

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from mcv.app.accounts import ROLES, current_actor, load_users, sign_in
from mcv.app.authz import Actor, Refused as AuthzRefused
from mcv.app.keys import KeyRefused, get_key
from mcv.app.masking import mask
from mcv.app.views import masked_case
from mcv.app.service import CONFIG, Refused, Unavailable, ValidationIncomplete, optional_module, preview_alias
from mcv.store import IntegrityError


SESSION_COOKIE = "mcv_session"
SESSION_TTL_SECONDS = 8 * 3600


def _session_key() -> bytes:
    try:
        return get_key("session")
    except (KeyRefused, OSError, AttributeError) as error:
        raise HTTPException(503, "Session key unavailable. Check SESSION_SECRET or the key directory.") from error


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_session_token(actor: Actor, *, ttl: int = SESSION_TTL_SECONDS) -> str:
    payload = json.dumps(
        {
            "user": actor.user,
            "staff_id": actor.staff_id,
            "role": actor.role,
            "exp": int(time.time()) + ttl,
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    body = _b64_encode(payload)
    sig = hmac.new(_session_key(), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64_encode(sig)}"


def parse_session_token(token: str) -> dict | None:
    if not isinstance(token, str) or "." not in token:
        return None
    body, sig = token.split(".", 1)
    expected = _b64_encode(hmac.new(_session_key(), body.encode("ascii"), hashlib.sha256).digest())
    if not sig.isascii() or not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_b64_decode(body).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or data.get("exp", 0) <= int(time.time()):
        return None
    if data.get("role") not in ROLES:
        return None
    return {"user": data.get("user"), "staff_id": data.get("staff_id"), "role": data.get("role")}


def resolve_actor(request: Request) -> Actor | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    parsed = parse_session_token(token)
    if parsed is None:
        return None
    request.state.actor = parsed
    try:
        return current_actor(request)
    except AuthzRefused:
        return None


def require_actor(request: Request) -> Actor:
    actor = resolve_actor(request)
    if actor is None:
        raise HTTPException(status_code=401, detail="Sign-in required")
    return actor


def require_service(request: Request):
    service = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Live validation service is unavailable (running in preview mode)")
    return service


def _raise_mapped(error: Exception):
    if isinstance(error, (Refused, AuthzRefused, PermissionError)):
        raise HTTPException(status_code=403, detail=str(error)) from error
    if isinstance(error, Unavailable):
        raise HTTPException(status_code=503, detail=str(error)) from error
    if isinstance(error, KeyError):
        raise HTTPException(status_code=404, detail=f"Not found: {error.args[0] if error.args else 'resource'}") from error
    if isinstance(error, (IntegrityError, sqlite3.DatabaseError, OSError)):
        raise HTTPException(status_code=500, detail="Application storage or integrity check failed") from error
    if isinstance(error, ValidationIncomplete):
        raise HTTPException(status_code=422, detail=str(error)) from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    raise error


def _decorate_case(case: dict) -> dict:
    result = case.get("result", {})
    return {
        **case,
        "customer_id_masked": result.get("customer_id_masked") or mask(result.get("customer_id")),
    }


def _decorate_preview_result(result: dict) -> dict:
    return {
        **result,
        "customer_id_masked": mask(result.get("customer_id")),
    }


class LoginBody(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=1024)


class SubmitBody(BaseModel):
    submission_id: str = Field(..., min_length=1, max_length=128)


class DecideBody(BaseModel):
    run_id: str = Field(..., min_length=1)
    result_hash: str = Field(..., min_length=1)
    choice: str = Field(..., min_length=1)
    note: str = Field(default="", max_length=2000)


class ProposeBody(BaseModel):
    text: str = Field(default="", max_length=1024 * 1024)
    kind: str = Field(default="yaml")
    use_inbox: bool = Field(default=False)


class RejectBody(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)


class SuggestAliasBody(BaseModel):
    label: str = Field(..., min_length=1, max_length=128)
    source: str | None = Field(default=None)


class ProposeAliasBody(BaseModel):
    label: str = Field(..., min_length=1, max_length=128)
    field: str = Field(..., min_length=1, max_length=128)
    base_hash: str = Field(..., min_length=1)
    source: str | None = Field(default=None)


class ProposeCaseAliasBody(BaseModel):
    label: str = Field(..., min_length=1, max_length=128)
    field: str = Field(..., min_length=1, max_length=128)
    run_id: str = Field(..., min_length=1, max_length=128)
    result_hash: str = Field(..., min_length=1, max_length=128)


class TokenBody(BaseModel):
    minutes: int = Field(default=60, ge=1, le=1440)


class _SecurityHeadersRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def secured(request: Request) -> Response:
            response = await original(request)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "no-referrer")
            response.headers.setdefault("Cache-Control", "no-store")
            return response

        return secured


router = APIRouter(route_class=_SecurityHeadersRoute)


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def workbench_page():
    from mcv.api.ui import render_workbench_html

    return HTMLResponse(render_workbench_html())


@router.get("/api/state")
def get_state(request: Request):
    actor = resolve_actor(request)
    service = getattr(request.app.state, "service", None)
    health = getattr(request.app.state, "health", {"status": "pending", "ready": False})
    startup_info = None
    if service is not None:
        try:
            startup_info = service.startup()
            ready = bool(startup_info["active_ruleset"])
            health = {"status": "ok" if ready else "baseline_pending", "ready": ready}
        except (Unavailable, IntegrityError, sqlite3.DatabaseError, ValueError, OSError):
            health = {"status": "failed", "ready": False}
    demo_configured = bool(os.environ.get("DEMO_PASSWORD", "").strip())
    demo_users = []
    try:
        demo_users = [{"username": u["username"], "role": u["role"]} for u in load_users()]
    except Exception:
        demo_users = []
    return {
        "health": health,
        "source_status": getattr(request.app.state, "source_status", None),
        "service_available": service is not None and health["status"] != "failed",
        "startup": startup_info,
        "actor": {"user": actor.user, "staff_id": actor.staff_id, "role": actor.role} if actor else None,
        "demo_password_configured": demo_configured,
        "demo_users": demo_users,
    }


@router.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response):
    service = request.app.state.service
    try:
        actor = sign_in(body.username.strip(), body.password)
    except AuthzRefused as error:
        if service:
            service.session_event("sign_in_failed")
        raise HTTPException(status_code=401, detail="Sign-in failed. Check username, password, and DEMO_PASSWORD.") from error
    except Exception as error:
        _raise_mapped(error)
    token = create_session_token(actor)
    if service:
        service.session_event("sign_in", actor)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/",
        max_age=SESSION_TTL_SECONDS,
    )
    return {"actor": {"user": actor.user, "staff_id": actor.staff_id, "role": actor.role}}


@router.post("/api/auth/logout")
def logout(request: Request, response: Response):
    actor = resolve_actor(request)
    if actor and request.app.state.service:
        request.app.state.service.session_event("sign_out", actor)
    response.delete_cookie(key=SESSION_COOKIE, path="/", httponly=True, secure=request.url.scheme == "https", samesite="strict")
    return {"ok": True}


@router.get("/api/preview")
def get_preview(request: Request):
    data = request.app.state.preview_results()
    return {
        **data,
        "results": [_decorate_preview_result(r) for r in data.get("results", [])],
    }


@router.get("/api/cases")
def list_cases(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        rows = service.list_cases(actor)
        return {"cases": [_decorate_case(row) for row in rows]}
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/analytics/maker")
def maker_analytics(request: Request):
    actor = require_actor(request)
    try:
        return require_service(request).maker_analytics(actor)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/analytics/checker")
def checker_analytics(request: Request):
    actor = require_actor(request)
    try:
        return require_service(request).checker_analytics(actor)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/run-all")
def run_all_cases(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.run_all(actor)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/cases/{request_id}")
def get_case(request_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return _decorate_case(service.get_case(actor, request_id))
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/submit")
def submit_case(request_id: str, body: SubmitBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return _decorate_case(service.submit(actor, request_id, body.submission_id.strip()))
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/decide")
def decide_case(request_id: str, body: DecideBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return _decorate_case(
            service.decide(actor, request_id, body.run_id, body.result_hash, body.choice, body.note)
        )
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/cases/{request_id}/packet")
def export_case_packet(request_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        case = service.get_case(actor, request_id)
        if case.get("can_inspect_values"):
            case = masked_case(case)
        raw_result = dict(case.get("result") or {})
        masked_customer = raw_result.get("customer_id_masked") or mask(raw_result.pop("customer_id", None))
        return {
            "packet_version": 1,
            "label": "SIMULATED",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generated_by": {"user": actor.user, "staff_id": actor.staff_id, "role": actor.role},
            "request_id": case["request_id"],
            "customer_id_masked": masked_customer,
            "status": case["status"],
            "approvals": case["approvals"],
            "required_checkers": case["required_checkers"],
            "seals": {
                "run_id": case["run_id"],
                "result_hash": case["result_hash"],
                "ruleset_hash": case["ruleset_hash"],
                "engine_hash": case["engine_hash"],
                "input_hash": case["input_hash"],
            },
            "result": raw_result,
            "decisions": case.get("decisions", []),
        }
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/cases/{request_id}/aliases")
def get_case_aliases(request_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    suggest_fn = getattr(service, "suggest_case_aliases", None)
    if not callable(suggest_fn):
        return {"request_id": request_id, "suggestions": [], "supported": False}
    try:
        return {"supported": True, **suggest_fn(actor, request_id)}
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/aliases")
@router.post("/api/cases/{request_id}/aliases/propose")
def propose_case_alias_route(request_id: str, body: ProposeCaseAliasBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    propose_fn = getattr(service, "propose_case_alias", None)
    if not callable(propose_fn):
        raise HTTPException(status_code=501, detail="Case-scoped alias proposals are unavailable")
    try:
        return propose_fn(actor, request_id, body.label.strip(), body.field.strip(), body.run_id, body.result_hash)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/runs/{run_id}/replay")
def replay_run(run_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.replay(actor, run_id)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/export.csv")
def export_csv(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        content = service.export_csv(actor)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="mcv-cases.csv"'},
        )
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/results.json")
def export_results(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        cases = service.list_cases(actor)
        return JSONResponse({"cases": cases}, headers={
            "Content-Disposition": 'attachment; filename="validation-results.json"',
            "Cache-Control": "no-store",
        })
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/verify")
def verify_ledger(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.verify(actor)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/rules/inbox")
def get_inbox_ruleset(request: Request):
    require_actor(request)
    try:
        path = CONFIG / "ruleset.yaml"
        text = path.read_bytes()[: 1024 * 1024 + 1].decode("utf-8-sig")
        return {"text": text, "kind": "yaml", "source": "code/config/ruleset.yaml"}
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/audit")
def audit_activity(request: Request):
    actor = require_actor(request)
    try:
        return {"events": require_service(request).audit_activity(actor)}
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/rules/drafts")
def get_rule_drafts(request: Request):
    actor = resolve_actor(request)
    service = getattr(request.app.state, "service", None)
    proposals_mod = optional_module("mcv.suggest.proposals")
    draft_fn = getattr(proposals_mod, "draft_proposals_from_results", None)
    if not callable(draft_fn):
        return {"supported": False, "drafts": [], "evidence_missing_excluded": True}
    try:
        if service is not None and actor is not None and service.startup().get("active_ruleset"):
            drafts = service.rule_drafts(actor)
            mode = "live"
        else:
            results = request.app.state.preview_results().get("results", [])
            drafts = [asdict(item) if is_dataclass(item) else dict(item) for item in draft_fn(results)]
            mode = "preview"
        return {
            "supported": True,
            "mode": mode,
            "evidence_missing_excluded": True,
            "drafts": drafts,
        }
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/analytics")
def get_role_analytics(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    result = {"maker": None, "checker": None}
    maker_fn = getattr(service, "maker_analytics", None)
    checker_fn = getattr(service, "checker_analytics", None)
    if callable(maker_fn):
        try:
            result["maker"] = maker_fn(actor)
        except (Refused, AuthzRefused, PermissionError):
            result["maker"] = None
        except Exception as error:
            _raise_mapped(error)
    if callable(checker_fn):
        try:
            result["checker"] = checker_fn(actor)
        except (Refused, AuthzRefused, PermissionError):
            result["checker"] = None
        except Exception as error:
            _raise_mapped(error)
    return result


@router.get("/api/proposals")
def list_proposals(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return {"proposals": service.list_proposals(actor)}
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/proposals/baseline")
def import_baseline(body: ProposeBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        if body.use_inbox:
            text = (CONFIG / "ruleset.yaml").read_bytes()[: 1024 * 1024 + 1].decode("utf-8-sig")
            kind = "yaml"
        else:
            text, kind = body.text, body.kind
        proposal_id = service.import_baseline(actor, text, kind)
        return {"proposal_id": proposal_id, "status": "UNAPPROVED RULESET"}
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/proposals")
def propose_ruleset(body: ProposeBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        if body.use_inbox:
            return service.propose_inbox(actor)
        return service.propose(actor, body.text, body.kind)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/proposals/{proposal_id}")
def replay_proposal(proposal_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.replay_proposal(actor, proposal_id)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.approve_proposal(actor, proposal_id)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/proposals/{proposal_id}/reject")
def reject_proposal(proposal_id: str, body: RejectBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.reject_proposal(actor, proposal_id, body.reason)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/rules/revert")
def revert_ruleset(request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.revert(actor)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/aliases/suggest")
def suggest_alias(body: SuggestAliasBody, request: Request):
    actor = resolve_actor(request)
    service = getattr(request.app.state, "service", None)
    source = body.source.strip() if isinstance(body.source, str) and body.source.strip() else None
    if service is not None and actor is not None:
        try:
            startup = service.startup()
            if startup.get("active_ruleset"):
                return {"mode": "live", "can_propose": True, **service.suggest_alias(actor, body.label, source)}
        except Exception as error:
            _raise_mapped(error)
    try:
        return preview_alias(body.label, source)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/aliases/propose")
def propose_alias(body: ProposeAliasBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    source = body.source.strip() if isinstance(body.source, str) and body.source.strip() else None
    try:
        return service.propose_alias(actor, body.label, body.field, body.base_hash, source)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/tokens")
def issue_token(body: TokenBody, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        return service.issue_agent_token(actor, body.minutes)
    except Exception as error:
        _raise_mapped(error)


@router.delete("/api/tokens/{token_id}")
def revoke_token(token_id: str, request: Request):
    actor = require_actor(request)
    service = require_service(request)
    try:
        service.revoke_agent_token(actor, token_id)
        return {"status": "revoked", "token_id": token_id}
    except Exception as error:
        _raise_mapped(error)
