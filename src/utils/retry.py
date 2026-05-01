"""Retry decorators using tenacity."""

from __future__ import annotations

import functools
from typing import Callable

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
from anthropic import (
    RateLimitError,
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
)


async_retry_on_rate_limit = retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=60),
    retry=retry_if_exception_type(RateLimitError),
    reraise=True,
)


async_retry_on_transient = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(
        (APIConnectionError, APITimeoutError, InternalServerError)
    ),
    reraise=True,
)


def async_retry_all(func: Callable) -> Callable:
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        decorated = async_retry_on_transient(async_retry_on_rate_limit(func))
        return await decorated(*args, **kwargs)

    return wrapper
