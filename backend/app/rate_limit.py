"""A simple in-memory, per-IP sliding-window rate limiter.

On serverless hosting each warm instance keeps its own counters, so this is
best-effort abuse protection. The real cost cap is the Anthropic workspace
spend limit.
"""

import math
import time
from collections import deque
from threading import Lock

from fastapi import Request

from . import errors
from .config import get_settings

MINUTE = 60
DAY = 24 * 60 * 60


class RateLimiter:
    def __init__(self, per_minute: int, per_day: int, clock=time.monotonic) -> None:
        self.windows = ((MINUTE, per_minute), (DAY, per_day))
        self.clock = clock
        self.hits: dict[str, deque[float]] = {}
        self.lock = Lock()

    def check(self, key: str) -> None:
        """Record a request for `key`, or raise RATE_LIMITED if over a limit."""
        now = self.clock()
        with self.lock:
            hits = self.hits.setdefault(key, deque())
            while hits and hits[0] <= now - DAY:
                hits.popleft()

            for window, limit in self.windows:
                in_window = [t for t in hits if t > now - window]
                if len(in_window) >= limit:
                    # Free again once the oldest request in the window expires.
                    retry_after = in_window[0] + window - now
                    raise errors.rate_limited(max(1, math.ceil(retry_after)))

            hits.append(now)
            self._prune(now)

    def _prune(self, now: float) -> None:
        if len(self.hits) < 10_000:
            return
        for key in [k for k, v in self.hits.items() if not v or v[-1] <= now - DAY]:
            del self.hits[key]


_limiter: RateLimiter | None = None


def get_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        settings = get_settings()
        _limiter = RateLimiter(settings.rate_limit_per_minute, settings.rate_limit_per_day)
    return _limiter


def client_ip(request: Request) -> str:
    # Vercel sets X-Forwarded-For to the real client IP (first entry).
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "unknown"
