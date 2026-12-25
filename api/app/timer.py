"""Talks to the timer, a small Cloudflare Worker that is always awake.

This app may be asleep when a message is due or when someone opens an email. So
the timer knows when to wake it, and keeps the pictures that emails show.
"""

import hmac
import os
import secrets
from datetime import datetime

import httpx2

TIMEOUT_SECONDS = 15


class TimerUnavailable(Exception):
    pass


def is_set_up() -> bool:
    return bool(os.environ.get("TIMER_ADDRESS") and _secret())


def is_calling(authorization: str) -> bool:
    expected = f"Bearer {_secret()}".encode()
    return bool(_secret()) and hmac.compare_digest(authorization.encode(), expected)


def wake_at(moment: datetime | None) -> None:
    """Ask for a call to /api/reminder/due at this time, instead of any earlier one."""
    _put("next", moment.isoformat().encode() if moment else b"")


def keep_picture(jpeg: bytes) -> str:
    """Return an address that shows the picture for a week to anyone who has it."""
    return _put(f"pictures/{secrets.token_urlsafe(32)}", jpeg)


def _put(path: str, content: bytes) -> str:
    if not is_set_up():
        raise TimerUnavailable
    url = f"{os.environ['TIMER_ADDRESS'].rstrip('/')}/{path}"
    try:
        httpx2.put(
            url,
            content=content,
            headers={"Authorization": f"Bearer {_secret()}"},
            timeout=TIMEOUT_SECONDS,
        ).raise_for_status()
    except httpx2.HTTPError as error:
        raise TimerUnavailable from error
    return url


def _secret() -> str:
    return os.environ.get("TIMER_SECRET", "")
