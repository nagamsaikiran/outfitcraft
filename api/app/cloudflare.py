"""Calls AI models on Cloudflare Workers AI.

The free plan stops with an error, rather than a bill, once the daily allowance
is used up.
"""

import os
from typing import Any

import httpx2

TIMEOUT_SECONDS = 60


class ModelUnavailable(Exception):
    pass


def is_set_up() -> bool:
    return bool(_account() and _token())


def run(model: str, timeout: float = TIMEOUT_SECONDS, **request: Any) -> dict:
    """Send a request to a model and return its result."""
    try:
        response = httpx2.post(
            f"https://api.cloudflare.com/client/v4/accounts/{_account()}/ai/run/{model}",
            headers={"Authorization": f"Bearer {_token()}"},
            timeout=timeout,
            **request,
        )
        response.raise_for_status()
        return response.json()["result"]
    except (httpx2.HTTPError, KeyError, TypeError, ValueError) as error:
        raise ModelUnavailable from error


def _account() -> str | None:
    return os.environ.get("CLOUDFLARE_ACCOUNT_ID")


def _token() -> str | None:
    return os.environ.get("CLOUDFLARE_API_TOKEN")
