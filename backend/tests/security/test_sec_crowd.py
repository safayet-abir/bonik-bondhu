"""SUG-86: many people at once, often behind one Wi-Fi address, on a small host."""
from __future__ import annotations

import asyncio
import time

import httpx
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from starlette.requests import Request

from app.ai import provider
from app.config import get_settings
from app.core.audit import client_ip
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import needs_rehash
from app.main import create_app
from tests.helpers import PASSWORD, owner

PHONE = "01712340001"


def _login(client, password: str = PASSWORD) -> int:
    return client.post("/api/v1/auth/login", json={"phone": PHONE, "password": password}).status_code


def _sql(url: str, q: str, **kw):
    with create_engine(url, isolation_level="AUTOCOMMIT").connect() as c:
        r = c.execute(text(q), kw)
        return r.scalar() if r.returns_rows else None


def test_forty_people_sign_in_from_one_address(client) -> None:
    owner(client)
    assert {_login(client) for _ in range(40)} == {200}


def test_demo_account_is_not_locked_for_the_others(client, clean_db: str) -> None:
    owner(client)
    _sql(clean_db, "UPDATE users SET is_demo = true")
    assert {_login(client, "wrong-pass-1") for _ in range(6)} == {401}
    assert _login(client) == 200


def test_old_password_hash_is_renewed_at_login(client, clean_db: str) -> None:
    owner(client)
    _sql(clean_db, "UPDATE users SET password_hash = :h", h=PasswordHasher().hash(PASSWORD))  # 64 MiB, as before
    assert _login(client) == 200
    assert not needs_rehash(_sql(clean_db, "SELECT password_hash FROM users"))
    assert _login(client) == 200 and _login(client, "wrong-pass-1") == 401


def test_visitor_address_cannot_be_made_up(monkeypatch) -> None:
    req = Request({"type": "http", "client": ("1.1.1.1", 1), "headers": [(b"cf-connecting-ip", b"9.9.9.9")]})
    assert client_ip(req) == "1.1.1.1"  # not behind Cloudflare: the header means nothing
    monkeypatch.setattr(get_settings(), "APP_ENV", "production")
    assert client_ip(req) == "9.9.9.9"


def test_limiter_forgets_old_visitors() -> None:
    lim = SlidingWindowLimiter(limit=1, window_seconds=0)
    for i in range(10_005):
        lim.hit(str(i))
    assert len(lim._hits) < 10


def test_seventh_ai_call_gets_the_non_ai_path(monkeypatch) -> None:
    class Full:
        def acquire(self, timeout): return False
    monkeypatch.setattr(provider, "_slots", Full())
    with pytest.raises(provider.AIUnavailable, match="busy"):
        provider.Provider("x", "http://127.0.0.1:1", "k").chat([])


def test_files_are_kept_by_the_browser_and_a_missing_one_is_404(tmp_path, monkeypatch) -> None:
    for f in ("index.html", "assets/a-1.js", "howto/sale.mp4"):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        (tmp_path / f).write_text("<div id=root>")
    monkeypatch.setattr(get_settings(), "FRONTEND_DIST", str(tmp_path))
    c = TestClient(create_app())
    js = c.get("/assets/a-1.js")
    assert "immutable" in js.headers["cache-control"] and js.headers["content-encoding"] == "gzip"
    assert js.text == "<div id=root>" and js.headers["content-type"].startswith("text/javascript")
    plain = c.get("/assets/a-1.js", headers={"Accept-Encoding": "identity"})
    assert plain.text == "<div id=root>" and "content-encoding" not in plain.headers
    assert "max-age=3600" in c.get("/howto/sale.mp4").headers["cache-control"]
    for page in ("/", "/p/some-id/home"):
        r = c.get(page)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    assert c.get("/assets/gone-2.js").status_code == 404


def test_flood_from_one_address_is_stopped(client, monkeypatch) -> None:
    from app.services import auth_service
    monkeypatch.setattr(auth_service, "auth_flood_limiter", SlidingWindowLimiter(limit=2, window_seconds=600))
    owner(client)  # register + login
    assert _login(client) == 429


def test_hundred_requests_at_once_all_get_an_answer(client) -> None:
    """Without the gate in core/middleware.py they took every connection and every thread, and timed out after 30 s."""
    owner(client)
    cookies = dict(client.cookies)

    async def crowd() -> list[int]:
        transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://t", cookies=cookies, timeout=60) as c:
            return [r.status_code for r in await asyncio.gather(*(c.get("/api/v1/auth/me") for _ in range(100)))]

    start = time.monotonic()
    assert set(asyncio.run(crowd())) == {200}
    assert time.monotonic() - start < 20


def test_health_answers_fast_when_the_database_is_slow(client, monkeypatch) -> None:
    """The host restarts the app after 5 s without an answer (it did, 14 Dec 2026)."""
    from app.api import health
    assert client.get("/api/v1/health").json()["db"] == "ok"
    monkeypatch.setattr(health, "_check", lambda: time.sleep(4))
    start = time.monotonic()
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and time.monotonic() - start < 3
