"""In-process sliding-window rate limiter (SUG-05). Single instance only —
a documented limitation of the MVP deployment (TRD §8 item 5)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from .errors import AppError


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        """Record one attempt; raise 429 RATE_LIMITED when over the limit."""
        self._use(key, record=True)

    def check(self, key: str) -> None:
        """Raise 429 when over the limit, without recording an attempt."""
        self._use(key, record=False)

    def _use(self, key: str, record: bool) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:  # forget visitors whose window is over, so memory cannot grow for ever
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
                    del self._hits[k]
            q = self._hits[key]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                retry = int(self.window - (now - q[0])) + 1
                raise AppError("RATE_LIMITED", 429, "err.rate_limited",
                               extra={"retry_after_seconds": retry})
            if record:
                q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# 30 FAILED logins / 10 min / IP (SUG-05, SUG-86): a hall full of people behind one Wi-Fi address signs in freely
auth_ip_limiter = SlidingWindowLimiter(limit=30, window_seconds=600)
# any login or registration, right or wrong: stops a flood from one address
auth_flood_limiter = SlidingWindowLimiter(limit=600, window_seconds=600)
