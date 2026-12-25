"""Knows who is signed in.

Signing in stores a random key in a cookie that scripts cannot read. The
database only holds a hash of it, so a leaked database opens no account.
"""

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Member, SignIn
from app.storage import DatabaseSession

COOKIE = "session"
SIGNED_IN_FOR = timedelta(days=60)


def hash_key(key: str) -> str:
    # The keys are long and random, so they need no slow password hash.
    return hashlib.sha256(key.encode()).hexdigest()


def website() -> str:
    return os.environ.get("WEB_ADDRESS", "http://localhost:3000").rstrip("/")


def start_sign_in(member: Member, response: Response, session: Session) -> None:
    now = datetime.now(UTC)
    session.execute(delete(SignIn).where(SignIn.expires_at < now))
    key = secrets.token_urlsafe(32)
    session.add(
        SignIn(
            key_hash=hash_key(key),
            user_id=member.user_id,
            expires_at=now + SIGNED_IN_FOR,
        )
    )
    session.commit()
    response.set_cookie(
        COOKIE,
        key,
        max_age=int(SIGNED_IN_FOR.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=website().startswith("https://"),
    )


def end_sign_in(key: str, response: Response, session: Session) -> None:
    session.execute(delete(SignIn).where(SignIn.key_hash == hash_key(key)))
    session.commit()
    response.delete_cookie(COOKIE)
    # Photos stay in the browser for a day otherwise.
    response.headers["Clear-Site-Data"] = '"cache"'


def current_member(
    session: DatabaseSession, key: Annotated[str, Cookie(alias=COOKIE)] = ""
) -> Member:
    member = session.scalar(
        select(Member)
        .join(SignIn, SignIn.user_id == Member.user_id)
        .where(SignIn.key_hash == hash_key(key), SignIn.expires_at > datetime.now(UTC))
    )
    if member is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    return member


CurrentMember = Annotated[Member, Depends(current_member)]


def current_user_id(member: CurrentMember) -> str:
    return member.user_id


CurrentUserId = Annotated[str, Depends(current_user_id)]


def refuse_other_websites(request: Request) -> None:
    """Stop other websites from making changes with a visitor's cookie."""
    sender = request.headers.get("Sec-Fetch-Site", "none")
    if request.method not in ("GET", "HEAD") and sender not in ("same-origin", "none"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This request came from another website."
        )
