from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings

WINDOWS = {
    "/api/generate/ai": (20, 600),
    "/api/generate/from-clip": (20, 600),
    "/api/search/clips": (30, 300),
    "/api/plan": (40, 300),
}


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.last_gc = time.time()

    async def dispatch(self, request: Request, call_next):
        limit = WINDOWS.get(request.url.path.rstrip("/") or "/")
        if request.method == "POST" and limit:
            ip = request.client.host if request.client else "unknown"
            if settings.trust_proxy:
                forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                if forwarded:
                    ip = forwarded
            bucket = self.hits[f"{ip}:{request.url.path}"]
            now = time.monotonic()
            count, window = limit
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= count:
                retry = max(1, int(window - (now - bucket[0])))
                return JSONResponse(
                    status_code=429,
                    content={"detail": f"請求太頻繁，請 {retry} 秒後再試。 Too many requests; retry in {retry}s."},
                    headers={"Retry-After": str(retry)},
                )
            bucket.append(now)
            if now - self.last_gc > 600:
                self._gc(now)
        return await call_next(request)

    def _gc(self, now: float) -> None:
        for key in list(self.hits):
            bucket = self.hits[key]
            if not bucket or now - bucket[-1] > 900:
                self.hits.pop(key, None)
        self.last_gc = now
