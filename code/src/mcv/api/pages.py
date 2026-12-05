"""Web UI and JSON API router mounted by mcv.api.main."""

import base64
import json
import logging
import hashlib
import re
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from starlette.concurrency import run_in_threadpool
import sqlite3

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from mcv.app.accounts import authenticate, workspace_for
from mcv.app.audit_alerts import recent_failures, report_failure
from mcv.app.authz import Actor, Refused as AuthzRefused
from mcv.app.masking import mask
from mcv.app.views import masked_case
from mcv.app.service import CONFIG, Refused, Unavailable, ValidationIncomplete, optional_module, preview_alias
from mcv.store import IntegrityError
from mcv.api import ui
from mcv.app.address import AddressReviews
from mcv.app import batch_replay
from mcv.app.batches import BatchReviews
from mcv.api.access import TTL as SESSION_TTL_SECONDS, end_session, session_actor, start_session
from mcv.api.access import workspace_data_directory
from mcv.api.uploads import read_documents


SESSION_COOKIE = "mcv_session"


def resolve_actor(request: Request) -> Actor | None:
    if not hasattr(request.state, "authenticated_actor"):
        request.state.authenticated_actor = session_actor(request, request.cookies.get(SESSION_COOKIE))
    return request.state.authenticated_actor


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
    workspace: Literal['maker', 'checker', 'admin'] | None = None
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
    base_hash: str | None = None
    text: str = Field(default="", max_length=1024 * 1024)
    kind: str = Field(default="yaml")
    use_inbox: bool = Field(default=False)


class RejectBody(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)


class SuggestAliasBody(BaseModel):
    comparison: str | None = Field(default=None, min_length=1, max_length=128)
    label: str = Field(..., min_length=1, max_length=128)
    source: str | None = Field(default=None)


class ProposeAliasBody(BaseModel):
    comparison: str | None = Field(default=None, min_length=1, max_length=128)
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


def _audit_checker_request(request, actor, operation, status):
    # Route names come from the application. Never store URLs, headers, bodies or query strings.
    resource = {}
    for name, value in request.path_params.items():
        text = str(value)
        if re.fullmatch(r"REQ-[0-9]{1,16}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|expected|actual|proof|[0-9]{1,6}", text):
            resource[name] = text
        else:
            resource[name] = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
    try:
        service = require_service(request)
        with service.store.transaction(write=True) as ledger:
            ledger.append("checker_access", actor.staff_id, {
                "operation": operation, "resource": resource, "status": status})
    except (HTTPException, IntegrityError, sqlite3.DatabaseError, OSError):
        report_failure(workspace_data_directory(request), actor.staff_id,
                       f"Checker audit write failed for {operation} (HTTP {status})")
        if status < 400:
            raise HTTPException(503, "Checker audit unavailable. Check the recorded state before retrying.")


class _SecurityHeadersRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def secured(request: Request) -> Response:
            # Session events already have dedicated records. Exclude background status polling.
            track = self.path.startswith("/api/") and not self.path.startswith("/api/auth/") and self.path not in {
                "/api/state", "/api/updates", "/api/preview"}
            actor = await run_in_threadpool(resolve_actor, request) if track else None
            status = 500
            try:
                response = await original(request)
                status = response.status_code
            except HTTPException as error:
                status = error.status_code
                raise
            except RequestValidationError:
                status = 422
                raise
            finally:
                if actor and workspace_for(actor) == "checker":
                    await run_in_threadpool(_audit_checker_request, request, actor, self.name, status)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "no-referrer")
            response.headers.setdefault("Cache-Control", "no-store")
            return response

        return secured


router = APIRouter(route_class=_SecurityHeadersRoute)


def require_workspace(request, *allowed):
    actor = require_actor(request)
    if workspace_for(actor) not in allowed:
        raise HTTPException(403, "This account cannot access this workspace")
    return actor


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def workbench_page(request: Request):
    actor = resolve_actor(request)
    role = workspace_for(actor) if actor else None
    return RedirectResponse(ui.home(role), 303) if role else ui.landing()


@router.get("/signin/{role}", response_class=HTMLResponse, include_in_schema=False)
def sign_in_page(role: str):
    if role not in ui.PAGES:
        raise HTTPException(404)
    return ui.landing(role)


@router.get("/workspace/{role}/{page}", response_class=HTMLResponse, include_in_schema=False)
def workspace_page(request: Request, role: str, page: str):
    old_case_review = role == "checker" and page == "source-review"
    if not old_case_review and (role not in ui.PAGES or page not in ui.PAGES[role]):
        raise HTTPException(404)
    if not resolve_actor(request):
        return RedirectResponse("/signin/" + role, 303)
    actor = require_workspace(request, role)
    if old_case_review or (role == "checker" and page == "review" and "case" in request.query_params):
        batch = request.query_params.get("batch")
        return RedirectResponse(ui.home("checker") + ("?batch=" + quote(batch, safe="") if batch else ""), 303)
    return ui.workspace(actor, role, page)


FONTS = ("newsreader.woff2", "newsreader-italic.woff2", "plex-sans.woff2", "plex-mono-400.woff2", "plex-mono-500.woff2")


@router.get("/assets/{name}", include_in_schema=False)
def workspace_asset(name: str):
    types = {"workspace.css": "text/css", "workspace.js": "text/javascript", "batch.js": "text/javascript",
             "checker-analytics.js": "text/javascript",
             "source_request.csv": "text/csv", "actual_results.csv": "text/csv",
             "rules-set-1.json": "application/json", "rules-set-2.yaml": "application/yaml",
             **{font: "font/woff2" for font in FONTS}}
    if name not in types:
        raise HTTPException(404)
    headers = {"Cache-Control": "public, max-age=604800, immutable"} if name in FONTS else None
    return Response((Path(__file__).parent / "assets" / name).read_bytes(), media_type=types[name], headers=headers)


class ReviewDecision(BaseModel):
    status: Literal["Approved", "Needs correction"]
    note: str = Field(default="", max_length=600)


class BatchCaseDecision(BaseModel):
    request_id: str
    customer_id: str
    comparison_id: str
    choice: Literal["Approve", "Investigate"]
    note: str = Field(default="", max_length=600)


@router.post("/api/batches")
async def submit_batch(request: Request):
    actor = require_workspace(request, "maker")
    reviews = BatchReviews(require_service(request))
    submission_id, files = await read_documents(request, batch=True)
    try:
        return await run_in_threadpool(reviews.submit, actor.staff_id, submission_id, files)
    except Exception as error:
        _raise_mapped(error)


MAKER_REQUESTS = Path(__file__).with_name("maker_requests.json")


def _unique_keys(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key in maker_requests.json")
    return dict(pairs)


@router.get("/api/maker/request")
def maker_request(request: Request):
    """The SIMULATED customer request assigned to the signed-in Maker, for the details form."""
    actor = require_workspace(request, "maker")
    data = json.loads(MAKER_REQUESTS.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    assigned = data["makers"].get(actor.user)
    if assigned is None:
        raise HTTPException(404, "No customer request is assigned to this Maker")
    return {"label": data["label"], **assigned}


@router.get("/api/batches")
def batch_queue(request: Request):
    actor = require_workspace(request, "maker", "checker")
    try:
        return BatchReviews(require_service(request)).queue(actor.staff_id, workspace_for(actor))
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/batch-replay")
def batch_replay_report(request: Request):
    require_workspace(request, "checker", "admin")
    try:
        return batch_replay.latest(require_service(request))
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/batches/preview")
async def preview_batch(request: Request):
    require_workspace(request, "maker")
    _, files = await read_documents(request, batch=True)
    try:
        return await run_in_threadpool(BatchReviews.inspect_files, files)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/batches/{key}/open")
def open_checker_batch(key: str, request: Request):
    actor = require_workspace(request, "checker")
    try:
        return BatchReviews(require_service(request)).review(actor.staff_id, "checker", key)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/batches/{key}/compare")
def compare_batch(key: str, request: Request):
    actor = require_workspace(request, "checker")
    try:
        return BatchReviews(require_service(request)).compare(actor.staff_id, key)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/batches/{key}")
def batch_review(key: str, request: Request):
    actor = require_workspace(request, "maker", "checker")
    try:
        return BatchReviews(require_service(request)).review(actor.staff_id, workspace_for(actor), key)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/batches/{key}/decision")
def batch_decision(key: str, body: ReviewDecision, request: Request):
    require_workspace(request, "checker")
    raise HTTPException(409, "PASS cases are approved automatically. Open Review a batch to decide each exception.")


@router.post("/api/batches/{key}/case-decisions")
def batch_case_decision(key: str, body: BatchCaseDecision, request: Request):
    actor = require_workspace(request, "checker")
    try:
        return BatchReviews(require_service(request)).decide_case(actor.staff_id, key, **body.model_dump())
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/address-updates")
def address_queue(request: Request):
    actor = require_workspace(request, "maker", "checker")
    try:
        return AddressReviews(require_service(request).store).queue(actor.staff_id, workspace_for(actor))
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/address-updates/{key}")
def address_review(key: str, request: Request):
    actor = require_workspace(request, "checker")
    try:
        return AddressReviews(require_service(request).store).review(actor.staff_id, key)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/address-updates/{key}/files/{purpose}")
def address_file(key: str, purpose: Literal["expected", "actual", "proof"], request: Request):
    actor = require_workspace(request, "checker")
    try:
        file, mime = AddressReviews(require_service(request).store).file(actor.staff_id, key, purpose)
        disposition = "inline" if purpose == "proof" else "attachment"
        return Response(base64.b64decode(file["content"]), media_type=mime, headers={
            "Content-Disposition": disposition + "; filename*=UTF-8''" + quote(file["name"], safe=""),
            "Content-Security-Policy": "sandbox; default-src 'none'; frame-ancestors 'self'",
            "X-Frame-Options": "SAMEORIGIN",
        })
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/address-updates/{key}/decision")
def address_decision(key: str, body: ReviewDecision, request: Request):
    actor = require_workspace(request, "checker")
    try:
        return AddressReviews(require_service(request).store).decide(actor.staff_id, key, body.status, body.note)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/rules/active")
def published_rules(request: Request):
    actor = require_actor(request)
    try:
        return require_service(request).published_rules(actor)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/updates")
def updates(request: Request):
    actor = require_workspace(request, "maker", "checker", "admin")
    try:
        return {"updates": require_service(request).updates(actor, workspace_for(actor))}
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/upload")
async def upload_submission(request: Request, request_id: str):
    actor = require_workspace(request, "maker")
    service = require_service(request)
    submission_id, documents = await read_documents(request)
    try:
        case = await run_in_threadpool(service.submit, actor, request_id, submission_id, documents=documents)
        return _decorate_case(case)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/cases/{request_id}/runs/{run_id}/documents")
def documents(request: Request, request_id: str, run_id: str):
    actor = require_workspace(request, "checker")
    try:
        return require_service(request).submission_documents(actor, request_id, run_id)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/cases/{request_id}/runs/{run_id}/documents/{index}")
def download_document(request: Request, request_id: str, run_id: str, index: int):
    actor = require_workspace(request, "checker")
    try:
        doc = require_service(request).submission_documents(actor, request_id, run_id, index)
        return Response(base64.b64decode(doc["content"]), media_type="application/octet-stream",
                        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(doc["name"], safe="")})
    except Exception as error:
        _raise_mapped(error)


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
    return {
        "health": health,
        "source_status": getattr(request.app.state, "source_status", None),
        "workspace": workspace_for(actor) if actor else None,
        "service_available": service is not None and health["status"] != "failed",
        "startup": startup_info if actor else None,
        "actor": {"user": actor.user, "staff_id": actor.staff_id, "role": actor.role} if actor else None,
    }


@router.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response):
    service = request.app.state.service
    try:
        account = authenticate(body.username.strip(), body.password)
        actor = account.actor
        workspace = workspace_for(actor)
        if workspace is None or (body.workspace and body.workspace != workspace):
            raise AuthzRefused("Workspace mismatch")
    except AuthzRefused as error:
        if service:
            service.session_event("sign_in_failed")
        raise HTTPException(status_code=401, detail="Sign-in failed. Check your workspace and credentials.") from error
    except Exception as error:
        _raise_mapped(error)
    token = start_session(request, account, request.cookies.get(SESSION_COOKIE))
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
    end_session(request, request.cookies.get(SESSION_COOKIE))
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
    actor = require_workspace(request, "maker")
    try:
        return require_service(request).maker_analytics(actor)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/analytics/checker")
def checker_analytics(request: Request, scope: Literal["source", "batches"] = "source"):
    actor = require_workspace(request, "checker")
    try:
        return require_service(request).checker_analytics(actor, batches_only=scope == "batches")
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
        return _decorate_case(service.get_case(actor, request_id, inspect=workspace_for(actor) == 'checker'))
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/submit")
def submit_case(request_id: str, body: SubmitBody, request: Request):
    actor = require_workspace(request, "maker")
    service = require_service(request)
    try:
        return _decorate_case(service.submit(actor, request_id, body.submission_id.strip()))
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/cases/{request_id}/decide")
def decide_case(request_id: str, body: DecideBody, request: Request):
    actor = require_workspace(request, "checker")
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
        case = service.get_case(actor, request_id, inspect=workspace_for(actor) == 'checker')
        if case.get("can_inspect_values"):
            case = masked_case(case)
        raw_result = dict(case.get("result") or {})
        customer_id = raw_result.pop("customer_id", None)
        masked_customer = raw_result.get("customer_id_masked") or mask(customer_id)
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
    actor = require_workspace(request, "checker")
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
    actor = require_workspace(request, "checker")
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
    actor = require_workspace(request, "checker", "admin")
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
    try:
        service = getattr(request.app.state, "service", None)
        if service is None:
            raise Unavailable("Audit verification service unavailable")
        return service.verify(actor)
    except (Refused, AuthzRefused, PermissionError) as error:
        _raise_mapped(error)
    except Exception as error:
        if isinstance(error, IntegrityError):
            reason = str(error)
        elif isinstance(error, Unavailable):
            reason = "Audit verification service unavailable"
        elif isinstance(error, (sqlite3.DatabaseError, OSError)):
            reason = "Audit storage could not be read"
        else:
            reason = "Unexpected error during audit verification"
            logging.getLogger(__name__).exception(reason)
        try:
            report_failure(workspace_data_directory(request), actor.staff_id, reason)
        except (OSError, sqlite3.Error):
            logging.getLogger(__name__).exception("Could not save the Admin audit alert for %s", actor.staff_id)
            message = "The Admin alert could not be saved. Contact your Admin."
        else:
            message = "The failure was reported to Admin."
        raise HTTPException(503 if isinstance(error, Unavailable) else 500, detail=message) from error


@router.get("/api/audit/alerts")
def audit_alerts(request: Request):
    require_workspace(request, "admin")
    try:
        return {"alerts": recent_failures(workspace_data_directory(request))}
    except (sqlite3.Error, OSError) as error:
        raise HTTPException(503, "Audit alerts could not be loaded.") from error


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
def audit_activity(request: Request, before: int | None = None):
    actor = require_actor(request)
    try:
        return {"events": require_service(request).audit_activity(actor, before)}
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
            require_workspace(request, "checker", "admin")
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
    if workspace_for(actor) == "maker" and callable(maker_fn):
        try:
            result["maker"] = maker_fn(actor)
        except (Refused, AuthzRefused, PermissionError):
            result["maker"] = None
        except Exception as error:
            _raise_mapped(error)
    if workspace_for(actor) == "checker" and callable(checker_fn):
        try:
            result["checker"] = checker_fn(actor)
        except (Refused, AuthzRefused, PermissionError):
            result["checker"] = None
        except Exception as error:
            _raise_mapped(error)
    return result


@router.get("/api/proposals")
def list_proposals(request: Request):
    actor = require_workspace(request, "checker", "admin")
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
    # Only the rules Admin edits rules; a second, independent Admin still signs looser changes (I6).
    actor = require_workspace(request, "admin")
    service = require_service(request)
    try:
        if body.base_hash is not None:
            return service.propose_for_review(actor, body.text, body.kind, body.base_hash)
        if body.use_inbox:
            return service.propose_inbox(actor)
        return service.propose(actor, body.text, body.kind)
    except Exception as error:
        _raise_mapped(error)


class RulesetPreviewBody(BaseModel):
    text: str = Field(..., min_length=1, max_length=1024 * 1024)
    kind: Literal["json", "yaml", "yml"] = "yaml"


@router.post("/api/rules/preview")
def preview_ruleset(body: RulesetPreviewBody, request: Request):
    actor = require_workspace(request, "admin")
    try:
        return require_service(request).preview_ruleset(actor, body.text, body.kind)
    except Exception as error:
        _raise_mapped(error)


@router.get("/api/proposals/{proposal_id}")
def replay_proposal(proposal_id: str, request: Request):
    actor = require_workspace(request, "checker", "admin")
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
            require_workspace(request, "checker")
            startup = service.startup()
            if startup.get("active_ruleset"):
                return {"mode": "live", "can_propose": True, **service.suggest_alias(actor, body.label, source, body.comparison)}
        except Exception as error:
            _raise_mapped(error)
    try:
        return preview_alias(body.label, source)
    except Exception as error:
        _raise_mapped(error)


@router.post("/api/aliases/propose")
def propose_alias(body: ProposeAliasBody, request: Request):
    actor = require_workspace(request, "checker")
    service = require_service(request)
    source = body.source.strip() if isinstance(body.source, str) and body.source.strip() else None
    try:
        return service.propose_alias(actor, body.label, body.field, body.base_hash, source, body.comparison)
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
