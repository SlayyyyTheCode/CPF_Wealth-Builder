"""General per-IP API rate limiting (beyond the DB-backed login lockouts in
routers/auth.py and routers/member.py, which are the real brute-force defence).

Dependency-free pure-ASGI fixed-window limiter. It replaced slowapi, whose
import alone added ~185ms to every serverless cold start, and whose
BaseHTTPMiddleware wrapper cost more per request than this does.

Counters live in process memory: exact on a single long-lived server, only a
per-container soft cap on Vercel serverless (each container counts alone).
Swap `_hit` for a shared store if a hard cross-instance limit is ever needed.
"""
import json
import time

from app.core.config import settings

_UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}


def parse_limit(spec: str) -> tuple[int, int]:
    """'120/minute' -> (120, 60)."""
    count, _, unit = spec.strip().partition("/")
    return int(count), _UNITS[unit.strip().rstrip("s") or "minute"]


class Limiter:
    def __init__(self, spec: str, clock=time.monotonic):
        self.limit, self.window = parse_limit(spec)
        self._clock = clock
        self._hits: dict[str, tuple[int, int]] = {}  # key -> (window_index, count)

    def reset(self) -> None:
        self._hits.clear()

    def _hit(self, key: str) -> tuple[bool, int]:
        """Count one request. Returns (allowed, seconds until the window resets)."""
        now = self._clock()
        idx = int(now // self.window)
        if len(self._hits) > 10_000:  # bound memory under a many-IP flood
            self._hits = {k: v for k, v in self._hits.items() if v[0] == idx}
            if len(self._hits) > 10_000:  # all current-window: a botnet, drop the table
                self._hits.clear()
        prev_idx, count = self._hits.get(key, (idx, 0))
        count = count + 1 if prev_idx == idx else 1
        self._hits[key] = (idx, count)
        return count <= self.limit, int((idx + 1) * self.window - now) + 1


class RateLimitMiddleware:
    def __init__(self, app, limiter: "Limiter"):
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") == "OPTIONS":  # CORS preflight is free
            return await self.app(scope, receive, send)
        client = scope.get("client")
        allowed, retry_after = self.limiter._hit(client[0] if client else "unknown")
        if allowed:
            return await self.app(scope, receive, send)
        body = json.dumps({"detail": "Rate limit exceeded"}).encode()
        await send({"type": "http.response.start", "status": 429, "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
            (b"retry-after", str(retry_after).encode()),
        ]})
        await send({"type": "http.response.body", "body": body})


limiter = Limiter(settings.RATE_LIMIT_DEFAULT)
