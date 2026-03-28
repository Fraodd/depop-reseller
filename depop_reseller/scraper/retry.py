"""Retry with exponential backoff for transient failures."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


class NonRetryableError(Exception):
    """Selector or logic errors that should not be retried."""


async def async_retry(
    fn: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    base_delay_sec: float = 1.5,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
) -> T:
    last: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await fn()
        except NonRetryableError:
            raise
        except retry_on as e:
            last = e
            if attempt >= max_attempts:
                break
            delay = base_delay_sec * (2 ** (attempt - 1))
            delay *= 0.8 + 0.4 * random.random()
            logger.warning("Attempt %s failed: %s; retry in %.2fs", attempt, e, delay)
            await asyncio.sleep(delay)
    assert last is not None
    raise last
