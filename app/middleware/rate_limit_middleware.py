from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import time
from typing import Dict
from app.core.config import settings

# Simple in-memory token bucket per IP. This is per-process and not distributed.
_buckets: Dict[str, Dict[str, float]] = {}


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.rate_per_minute = float(settings.RATE_LIMIT_REQUESTS_PER_MINUTE)
        self.capacity = float(max(1, settings.RATE_LIMIT_REQUESTS_PER_MINUTE))
        self.refill_per_second = self.rate_per_minute / 60.0

    async def dispatch(self, request: Request, call_next):
        client = request.client
        ip = client.host if client else "unknown"
        now = time.time()

        bucket = _buckets.get(ip)
        if bucket is None:
            bucket = {"tokens": self.capacity, "last": now}
            _buckets[ip] = bucket

        # refill
        elapsed = now - bucket["last"]
        bucket["last"] = now
        bucket["tokens"] = min(self.capacity, bucket["tokens"] + elapsed * self.refill_per_second)

        if bucket["tokens"] < 1.0:
            # calculate retry-after seconds
            retry_after = max(1, int((1.0 - bucket["tokens"]) / self.refill_per_second))
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "rate_limited", "message": "Too many requests", "retry_after": retry_after}},
                headers={"Retry-After": str(retry_after), "X-RateLimit-Limit": str(int(self.rate_per_minute)), "X-RateLimit-Remaining": "0"},
            )

        bucket["tokens"] -= 1.0
        # set rate limit headers on successful pass-through
        remaining = max(0, int(bucket["tokens"]))
        resp = await call_next(request)
        resp.headers["X-RateLimit-Limit"] = str(int(self.rate_per_minute))
        resp.headers["X-RateLimit-Remaining"] = str(remaining)
        # compute a naive reset seconds
        reset_seconds = int( max(1, (1.0 - bucket["tokens"]) / self.refill_per_second) )
        resp.headers["X-RateLimit-Reset"] = str(reset_seconds)
        return resp
