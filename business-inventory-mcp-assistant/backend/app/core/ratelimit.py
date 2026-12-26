"""Simple in-memory sliding window, adequate for a single-process deployment."""
import time
from collections import defaultdict, deque

from app.core.exceptions import DomainError


class RateLimited(DomainError):
    code, status = "rate_limited", 429


class RateLimiter:
    def __init__(self):
        self._hits: defaultdict[str, deque] = defaultdict(deque)

    def check(self, key: str, limit: int, window: float = 60.0) -> None:
        now = time.monotonic()
        if len(self._hits) > 10_000:
            self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v and v[-1] > now - window})
        hits = self._hits[key]
        while hits and hits[0] <= now - window:
            hits.popleft()
        if len(hits) >= limit:
            raise RateLimited("Too many requests, please wait a minute")
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()
