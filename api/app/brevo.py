"""Sends email through Brevo (https://www.brevo.com)."""

import os

import httpx2

from app import APP_NAME

SEND_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT_SECONDS = 20


class EmailNotSent(Exception):
    pass


def is_set_up() -> bool:
    return bool(os.environ.get("BREVO_API_KEY") and os.environ.get("EMAIL_FROM"))


def send_email(to: str, subject: str, html: str, text: str) -> None:
    if not is_set_up():
        raise EmailNotSent
    try:
        response = httpx2.post(
            SEND_URL,
            headers={"api-key": os.environ["BREVO_API_KEY"]},
            json={
                "sender": {
                    "name": APP_NAME,
                    "email": os.environ["EMAIL_FROM"],
                },
                "to": [{"email": to}],
                "subject": subject,
                "htmlContent": html,
                "textContent": text,
            },
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx2.HTTPError as error:
        raise EmailNotSent from error
