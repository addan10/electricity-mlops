"""Simple in-memory rate limiter.

Fine for a single-worker dev/demo server. Swap for a Redis-backed limiter
in production. Per-key sliding-window counter with a configurable cap.
"""

from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Dict

from fastapi import Request

from backend.app.core.errors import AppError


class RateLimitedError(AppError):
    """429 response envelope."""
    code = "rate_limited"
    http_status = 429


class RateLimiter:
    """N hits per window_seconds, per key. Thread-safe."""

    def __init__(self, max_hits: int, window_seconds: int) -> None:
        if max_hits <= 0 or window_seconds <= 0:
            raise ValueError("max_hits and window_seconds must be positive.")
        self.max_hits = max_hits
        self.window_seconds = window_seconds
        self._hits: Dict[str, deque] = {}
        self._lock = Lock()

    def check(self, key: str) -> tuple[bool, int]:
        """Record an attempt. Returns (allowed, retry_after_seconds).

        retry_after_seconds is 0 when allowed.
        """
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self.max_hits:
                oldest = hits[0]
                retry = max(1, int(oldest + self.window_seconds - now))
                return False, retry
            hits.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all buckets. Used from tests between runs."""
        with self._lock:
            self._hits.clear()


# Module-level limiter(s).
_login_limiter = RateLimiter(max_hits=5, window_seconds=60)


def _client_key(request: Request, prefix: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{prefix}:{host}"


def login_rate_limit(request: Request) -> None:
    """Dependency: 5 login attempts per IP per minute. Raises 429 on excess."""
    allowed, retry = _login_limiter.check(_client_key(request, "login"))
    if not allowed:
        raise RateLimitedError(
            f"Too many login attempts. Try again in {retry}s.",
            details={"retry_after_seconds": retry},
        )


def _reset_all_limiters() -> None:
    """Clear limiter state. Called from tests between runs."""
    _login_limiter.reset()