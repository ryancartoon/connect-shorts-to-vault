"""Exponential backoff helpers for retryable operations.

Layer: infra  |  Exports: BackoffConfig, with_backoff.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BackoffConfig:
    max_attempts: int = 3
    base_seconds: float = 2.0
    max_seconds: float = 60.0
    jitter: bool = True


async def with_backoff[T](
    fn: Callable[[], Awaitable[T]],
    *,
    should_retry: Callable[[Exception], bool] | None = None,
    config: BackoffConfig | None = None,
) -> T:
    """Call an async function with exponential backoff retries.

    Args:
        fn: Async callable.
        should_retry: Predicate to decide if an exception is retryable.
            Defaults to retrying everything.
        config: Backoff parameters. Uses default if None.

    Returns:
        The result of fn().

    Raises:
        The last exception if all attempts are exhausted.
    """
    cfg = config or BackoffConfig()
    last_exc: Exception | None = None
    for attempt in range(1, cfg.max_attempts + 1):
        try:
            return await fn()
        except Exception as exc:
            last_exc = exc
            if should_retry is not None and not should_retry(exc):
                raise
            if attempt == cfg.max_attempts:
                break
            delay = min(cfg.base_seconds * (2 ** (attempt - 1)), cfg.max_seconds)
            if cfg.jitter:
                delay = delay * (0.5 + random.random() * 0.5)  # noqa: S311
            await asyncio.sleep(delay)
    raise last_exc
