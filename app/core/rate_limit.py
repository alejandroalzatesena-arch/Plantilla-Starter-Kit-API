import asyncio
import math
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

_WINDOW_SECONDS = {
    "second": 1,
    "seconds": 1,
    "sec": 1,
    "s": 1,
    "minute": 60,
    "minutes": 60,
    "min": 60,
    "m": 60,
    "hour": 3600,
    "hours": 3600,
    "h": 3600,
    "day": 86400,
    "days": 86400,
    "d": 86400,
}

_RATE_RE = re.compile(r"^\s*(\d+)\s*/\s*([a-zA-Z]+)\s*$")


@dataclass(frozen=True)
class RateLimitRule:
    limit: int
    window_seconds: int

    @classmethod
    def parse(cls, value: str) -> "RateLimitRule":
        match = _RATE_RE.match(value or "")
        if not match:
            raise ValueError(
                f"Formato de rate limit inválido: '{value}'. Usa por ejemplo '100/minute'."
            )
        limit = int(match.group(1))
        unit = match.group(2).lower()
        window = _WINDOW_SECONDS.get(unit)
        if not window or limit < 1:
            raise ValueError(f"Rate limit inválido: '{value}'.")
        return cls(limit=limit, window_seconds=window)


class InMemoryRateLimiter:
    """Rate limiter simple en memoria (fixed/sliding window por timestamps).

    Adecuado para un starter kit / single-instance. Para producción multi-instancia
    se recomienda backend compartido (Redis).
    """

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def hit(self, key: str, rule: RateLimitRule) -> tuple[bool, int]:
        now = time.monotonic()
        window_start = now - rule.window_seconds
        async with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= window_start:
                bucket.popleft()
            if len(bucket) >= rule.limit:
                retry_after = max(1, math.ceil(bucket[0] + rule.window_seconds - now))
                return False, retry_after
            bucket.append(now)
            # Limpieza oportunista para evitar crecimiento infinito de llaves viejas.
            if not bucket:
                self._hits.pop(key, None)
            return True, 0


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # Tomamos el primer IP de la cadena.
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(  # type: ignore[no-untyped-def]
        self,
        app,
        limiter: InMemoryRateLimiter,
        default_rule: RateLimitRule,
        auth_rule: RateLimitRule,
    ) -> None:
        super().__init__(app)
        self.limiter = limiter
        self.default_rule = default_rule
        self.auth_rule = auth_rule

    def _rule_for_path(self, path: str) -> RateLimitRule:
        auth_prefixes = (
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/password-reset",
            "/api/v1/auth/refresh",
        )
        if path.startswith(auth_prefixes):
            return self.auth_rule
        return self.default_rule

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        # No limitamos preflight ni docs estáticas.
        if request.method == "OPTIONS" or request.url.path in {"/docs", "/redoc", "/openapi.json"}:
            return await call_next(request)

        rule = self._rule_for_path(request.url.path)
        client_ip = get_client_ip(request)
        key = f"{client_ip}:{request.url.path}:{rule.limit}/{rule.window_seconds}"
        allowed, retry_after = await self.limiter.hit(key, rule)
        if not allowed:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": {
                        "code": "TOO_MANY_REQUESTS",
                        "message": "Demasiadas solicitudes. Intenta nuevamente más tarde.",
                        "details": {"retry_after_seconds": retry_after},
                    }
                },
            )

        response = await call_next(request)
        return response
