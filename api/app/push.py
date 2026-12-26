"""Sends notifications to browsers and phones with Web Push.

WEB_PUSH_KEY is 32 random bytes in Base64. `uv run python -m app.push` makes one.
"""

import json
import os
from base64 import b64encode
from collections.abc import Iterable
from secrets import token_bytes
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid02, VapidException
from py_vapid.utils import b64urlencode
from pywebpush import WebPushException, webpush
from requests import RequestException
from sqlalchemy.orm import Session

from app.auth import website
from app.models import Device

TIMEOUT_SECONDS = 20
# A phone that was off gets the message for this long.
KEEP_SECONDS = 4 * 3600

# Only the push services of the big browsers, so that a made-up address cannot
# make this server call somewhere else.
PUSH_SERVICES = (
    "fcm.googleapis.com",
    "push.services.mozilla.com",
    "push.apple.com",
    "notify.windows.com",
)


class DeviceGone(Exception):
    """The person removed the app or its permission."""


class NotificationNotSent(Exception):
    pass


def public_key() -> str | None:
    """Return the key browsers need to subscribe, if notifications are set up."""
    if not _private_key():
        return None
    key = Vapid02.from_string(_private_key()).public_key
    return b64urlencode(key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))


def _private_key() -> str:
    """Return the key in the kind of Base64 that Web Push uses."""
    key = os.environ.get("WEB_PUSH_KEY", "")
    return key.translate(str.maketrans("+/", "-_")).rstrip("=")


def is_push_service(address: str) -> bool:
    parts = urlsplit(address)
    host = parts.hostname or ""
    return parts.scheme == "https" and any(
        host == service or host.endswith(f".{service}") for service in PUSH_SERVICES
    )


def notify(device: Device, contact: str, **message: str) -> None:
    if public_key() is None:
        raise NotificationNotSent
    try:
        webpush(
            {
                "endpoint": device.endpoint,
                "keys": {"p256dh": device.p256dh, "auth": device.auth},
            },
            json.dumps(message),
            vapid_private_key=_private_key(),
            vapid_claims={"sub": contact},
            ttl=KEEP_SECONDS,
            timeout=TIMEOUT_SECONDS,
        )
    except WebPushException as error:
        if error.response is not None and error.response.status_code in (404, 410):
            raise DeviceGone from error
        raise NotificationNotSent from error
    except (RequestException, VapidException, ValueError) as error:
        raise NotificationNotSent from error


def notify_all(devices: Iterable[Device], session: Session, **message: str) -> bool:
    """Notify each device, and forget the ones that are gone. True if any got it."""
    # Push services want a way to reach the sender of a notification.
    sender = os.environ.get("EMAIL_FROM")
    contact = f"mailto:{sender}" if sender else website()
    arrived = False
    for device in devices:
        try:
            notify(device, contact, **message)
            arrived = True
        except DeviceGone:
            session.delete(device)
        except NotificationNotSent:
            continue
    return arrived


if __name__ == "__main__":
    print(b64encode(token_bytes(32)).decode())
