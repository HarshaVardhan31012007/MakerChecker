"""FastAPI factory and startup health."""

from contextlib import asynccontextmanager
import asyncio
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from mcv.app import batch_replay
from mcv.app.batches import BatchReviews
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
    async def monitor(app, stop):
        recovered_batches = False
        while not stop.is_set():
            try:
                if not recovered_batches:
                    recovered_batches = await asyncio.to_thread(BatchReviews(app.state.service).compare_outstanding)
                await asyncio.to_thread(batch_replay.refresh, app.state.service)
                await asyncio.to_thread(app.state.service.refresh_sources)
                app.state.source_status = None
            except (Unavailable, IntegrityError, sqlite3.DatabaseError, ValueError, OSError):
                app.state.source_status = "Source or integrity check failed. Review the sources and retry validation."
            try:
                await asyncio.wait_for(stop.wait(), timeout=15)
            except TimeoutError:
                pass

    @asynccontextmanager
    async def lifespan(app):
        initialize(app, service_factory)
        stop = asyncio.Event()
        app.state.source_status = None
        task = asyncio.create_task(monitor(app, stop)) if app.state.service is not None else None
        try:
            yield
        finally:
            stop.set()
            if task:
                await task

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
