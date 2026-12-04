import math
import time
from collections import deque

from src.config import settings


class LoginRateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window = window_seconds
        self._fails: dict[str, deque[float]] = {}

    def _prune(self, key: str, now: float) -> deque[float] | None:
        dq = self._fails.get(key)
        if dq is None:
            return None
        while dq and now - dq[0] >= self.window:
            dq.popleft()
        if not dq:
            del self._fails[key]
            return None
        return dq

    def _gc(self, now: float) -> None:
        if len(self._fails) > 10_000:
            for key in list(self._fails):
                self._prune(key, now)

    def retry_after(self, key: str) -> int:
        """0 - can try, othewise wait"""
        now = time.monotonic()
        dq = self._prune(key, now)
        if dq is not None and len(dq) >= self.max_attempts:
            return max(1, math.ceil(self.window - (now - dq[0])))
        return 0

    def register_failure(self, key: str) -> None:
        now = time.monotonic()
        self._gc(now)
        dq = self._prune(key, now)
        if dq is None:
            dq = self._fails.setdefault(key, deque())
        dq.append(now)

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)


login_limiter = LoginRateLimiter(settings.login_max_attempts, settings.login_window_seconds)
