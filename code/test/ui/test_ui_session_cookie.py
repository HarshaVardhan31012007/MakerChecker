"""AGENTS.md 12.2: session cookies are HttpOnly and SameSite=Strict (no cross-site sends)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from mcv.api.pages import SESSION_COOKIE, router


def test_session_cookie_is_httponly_and_samesite_strict(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    monkeypatch.setenv("SESSION_SECRET", "test-https-session-key-material-12345")
    app = FastAPI()
    app.include_router(router)
    app.state.service = None
    with TestClient(app, base_url="https://testserver") as client:
        response = client.post("/api/auth/login", json={"username": "checker1", "password": "demo-secret-123"})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in cookie.lower()
    assert "samesite=strict" in cookie.lower()
    assert "secure" in cookie.lower()
