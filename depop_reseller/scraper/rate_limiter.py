"""Token bucket + randomized delay between actions."""

from __future__ import annotations

import asyncio
import random
import time


class AsyncRateLimiter:
    def __init__(
        self,
        capacity: float,
        refill_per_sec: float,
        min_delay_sec: float,
        max_delay_sec: float,
    ) -> None:
        self.capacity = capacity
        self.refill_per_sec = refill_per_sec
        self.min_delay = min_delay_sec
        self.max_delay = max_delay_sec
        self._tokens = capacity
        self._last = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last
        self._last = now
        self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_per_sec)

    async def acquire(self, cost: float = 1.0) -> None:
        async with self._lock:
            while True:
                self._refill()
                if self._tokens >= cost:
                    self._tokens -= cost
                    break
                need = cost - self._tokens
                wait = need / self.refill_per_sec if self.refill_per_sec > 0 else 0.1
                await asyncio.sleep(min(2.0, wait))
        jitter = random.uniform(self.min_delay, self.max_delay)
        await asyncio.sleep(jitter)
