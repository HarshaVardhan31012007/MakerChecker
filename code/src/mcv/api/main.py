"""FastAPI factory and startup health."""

from contextlib import asynccontextmanager
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from mcv.app.service import Unavailable, from_checkout, optional_module, preview_results
from mcv.store import IntegrityError


def readiness(service):
    status = service.startup()
    return {"status": "ok" if status["active_ruleset"] else "baseline_pending",
            "ready": bool(status["active_ruleset"])}


def initialize(app, service_factory):
    app.state.service = None
    try:
        service = service_factory()
        app.state.health = readiness(service)
        app.state.service = service
    except Unavailable as error:
        app.state.health = {"status": "pending", "ready": False, "reason": str(error)}
    except (IntegrityError, sqlite3.DatabaseError, ValueError, OSError):
        logging.getLogger(__name__).exception("Application startup checks failed")
        app.state.health = {"status": "failed", "ready": False}


def create_app(service_factory=from_checkout, page_router=None):
    @asynccontextmanager
    async def lifespan(app):
        initialize(app, service_factory)
        yield

    app = FastAPI(title="Maker–Checker Validation", lifespan=lifespan)
    app.state.preview_results = preview_results

    @app.get("/health")
    def health(request: Request):
        result = request.app.state.health
        service = request.app.state.service
        if service is not None:
            try:
                result = readiness(service)
            except (Unavailable, IntegrityError, sqlite3.DatabaseError, ValueError, OSError):
                result = {"status": "failed", "ready": False}
        return JSONResponse(result, status_code=503 if result["status"] == "failed" else 200)

    if page_router is None:
        pages = optional_module("mcv.api.pages")
        page_router = getattr(pages, "router", None)
    if page_router is not None:
        app.include_router(page_router)

    @app.get("/", include_in_schema=False)
    def index(request: Request):
        return {"application": "Maker–Checker Validation", "mode": request.app.state.health["status"],
                "health": "/health"}

    return app


app = create_app()
