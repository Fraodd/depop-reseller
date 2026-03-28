"""In-session deduplication for listing fetches and alert debouncing."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Hashable


class SessionSeenCache:
    """LRU-style set of keys seen this session (e.g. listing_id)."""

    def __init__(self, max_size: int = 50_000) -> None:
        self._max = max_size
        self._order: OrderedDict[Hashable, None] = OrderedDict()

    def add(self, key: Hashable) -> bool:
        """Return True if key was new, False if already seen."""
        if key in self._order:
            self._order.move_to_end(key)
            return False
        self._order[key] = None
        if len(self._order) > self._max:
            self._order.popitem(last=False)
        return True

    def clear(self) -> None:
        self._order.clear()


class DebounceCache:
    """Time-based debounce: same key not allowed until ttl_sec elapsed."""

    def __init__(self, ttl_sec: float = 21600.0) -> None:
        self.ttl_sec = ttl_sec
        self._last: dict[str, float] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        prev = self._last.get(key)
        if prev is not None and (now - prev) < self.ttl_sec:
            return False
        self._last[key] = now
        return True
