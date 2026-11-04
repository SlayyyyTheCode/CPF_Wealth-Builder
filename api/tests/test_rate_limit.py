"""General per-IP API rate limiting (app/core/limiter.py, app/main.py) — on
top of, not instead of, the DB-backed login-attempt lockouts."""
import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.core.limiter import Limiter, RateLimitMiddleware, parse_limit


@pytest.mark.parametrize("spec,expected", [
    ("120/minute", (120, 60)), ("5/second", (5, 1)), ("10/hour", (10, 3600)),
    ("3/minutes", (3, 60)), (" 7 / day ", (7, 86400)),
])
def test_parse_limit(spec, expected):
    assert parse_limit(spec) == expected


def _app(limiter, cors=False):
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, limiter=limiter)
    if cors:  # same order as app/main.py: CORS outermost
        app.add_middleware(CORSMiddleware, allow_origins=["https://site.test"])

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return app


def test_requests_within_limit_succeed(anon_client):
    for _ in range(5):
        assert anon_client.get("/health").status_code == 200


def test_exceeding_the_limit_returns_429_with_retry_after():
    client = TestClient(_app(Limiter("3/minute")))
    statuses = [client.get("/ping").status_code for _ in range(5)]
    assert statuses == [200, 200, 200, 429, 429]
    r = client.get("/ping")
    assert r.json() == {"detail": "Rate limit exceeded"}
    assert 1 <= int(r.headers["retry-after"]) <= 61


def test_window_rolls_over():
    now = [1000.0]
    lim = Limiter("2/minute", clock=lambda: now[0])
    client = TestClient(_app(lim))
    assert [client.get("/ping").status_code for _ in range(3)] == [200, 200, 429]
    now[0] += 60
    assert client.get("/ping").status_code == 200


def test_each_client_ip_has_its_own_budget():
    lim = Limiter("1/minute")
    assert lim._hit("1.1.1.1")[0] and not lim._hit("1.1.1.1")[0]
    assert lim._hit("2.2.2.2")[0]


def test_429_still_carries_cors_headers_so_the_browser_sees_the_real_error():
    client = TestClient(_app(Limiter("1/minute"), cors=True))
    h = {"Origin": "https://site.test"}
    client.get("/ping", headers=h)
    r = client.get("/ping", headers=h)
    assert r.status_code == 429
    assert r.headers["access-control-allow-origin"] == "https://site.test"


def test_cors_preflight_is_never_rate_limited():
    client = TestClient(_app(Limiter("1/minute"), cors=True))
    for _ in range(4):
        r = client.options("/ping", headers={
            "Origin": "https://site.test", "Access-Control-Request-Method": "GET"})
        assert r.status_code == 200


def test_memory_is_bounded_under_a_many_ip_flood():
    lim = Limiter("5/minute")
    for i in range(10_500):
        lim._hit(f"ip-{i}")
    assert len(lim._hits) < 10_500
