"""AGENTS.md 12.2: session cookies are HttpOnly and SameSite=Strict (no cross-site sends)."""

from __future__ import annotations

from fastapi import Response

from mcv.api.pages import SESSION_COOKIE, LoginBody, login


def test_session_cookie_is_httponly_and_samesite_strict(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "demo-secret-123")
    response = Response()
    login(LoginBody(username="checker1", password="demo-secret-123"), response)
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in cookie.lower()
    assert "samesite=strict" in cookie.lower()
