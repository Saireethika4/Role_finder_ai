"""
Simple token-bucket rate limiter and retry-with-backoff helper.
"""
from __future__ import annotations

import time
import logging
from functools import wraps
from typing import Callable, TypeVar, Any

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 2.0,
    exceptions: tuple = (Exception,),
) -> Callable[[F], F]:
    """
    Decorator: retry a function up to *max_retries* times with exponential backoff.
    Re-raises the last exception if all retries fail.
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt < max_retries:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "Attempt %d/%d failed (%s). Retrying in %.1fs…",
                            attempt + 1, max_retries + 1, exc, delay,
                        )
                        time.sleep(delay)
                    else:
                        logger.error("All %d retries exhausted: %s", max_retries + 1, exc)
            raise last_exc  # type: ignore[misc]
        return wrapper  # type: ignore[return-value]
    return decorator


class RateLimiter:
    """Thread-unsafe token-bucket for a single provider (sufficient for a single-threaded agent)."""

    def __init__(self, calls_per_minute: int = 20) -> None:
        self.calls_per_minute = calls_per_minute
        self._interval = 60.0 / calls_per_minute
        self._last_call: float = 0.0

    def wait(self) -> None:
        elapsed = time.time() - self._last_call
        to_wait = self._interval - elapsed
        if to_wait > 0:
            time.sleep(to_wait)
        self._last_call = time.time()
