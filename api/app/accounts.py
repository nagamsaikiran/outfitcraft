"""Signing in, invitations and passwords. Nobody can join without an invitation."""

import os
import secrets
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import APP_NAME, brevo
from app.auth import (
    COOKIE,
    CurrentMember,
    end_sign_in,
    hash_key,
    start_sign_in,
    website,
)
from app.email_layout import email_page
from app.models import (
    Base,
    BodyPhoto,
    EmailLink,
    FailedSignIn,
    Item,
    Member,
    SignIn,
    TryOn,
    Upload,
)
from app.passwords import hash_password, is_right
from app.photos import Photos, PhotoStore
from app.storage import DatabaseSession

router = APIRouter(prefix="/api/account", tags=["account"])

FAILURES_ALLOWED = 10
FAILURES_COUNT_FOR = timedelta(minutes=15)
TIME_BETWEEN_EMAILS = timedelta(minutes=2)


class Purpose(StrEnum):
    INVITATION = "invitation"
    RESET = "reset"


VALID_FOR = {
    Purpose.INVITATION: timedelta(days=7),
    Purpose.RESET: timedelta(hours=1),
}

Email = Annotated[
    str,
    Field(max_length=254, pattern=r"^\s*[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+\s*$"),
    AfterValidator(lambda email: email.strip().lower()),
]


class Credentials(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class EmailAddress(BaseModel):
    email: Email


class LinkKey(BaseModel):
    key: str = Field(max_length=200)


class NewPassword(LinkKey):
    password: str = Field(min_length=10, max_length=200)


class LinkView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    purpose: Purpose


class AccountView(BaseModel):
    email: str
    is_owner: bool


class Person(BaseModel):
    email: str
    has_joined: bool


def owner_email() -> str:
    return os.environ.get("OWNER_EMAIL", "").strip().lower()


def current_owner(member: CurrentMember) -> Member:
    if not owner_email() or member.email != owner_email():
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the owner of this app can do this."
        )
    return member


@router.get("")
def get_account(member: CurrentMember) -> AccountView:
    return AccountView(
        email=member.email,
        is_owner=bool(member.email) and member.email == owner_email(),
    )


@router.post("/sign-in", status_code=status.HTTP_204_NO_CONTENT)
def sign_in(
    credentials: Credentials, response: Response, session: DatabaseSession
) -> None:
    email = credentials.email
    since = datetime.now(UTC) - FAILURES_COUNT_FOR
    session.execute(delete(FailedSignIn).where(FailedSignIn.at < since))
    failures = session.scalar(select(func.count()).where(FailedSignIn.email == email))
    if failures >= FAILURES_ALLOWED:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many tries. Wait 15 minutes, or reset your password.",
        )
    member = _find_member(email, session)
    if not is_right(credentials.password, member.password_hash if member else None):
        session.add(FailedSignIn(email=email))
        session.commit()
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "The email or password is not right."
        )
    _forget_failures(email, session)
    start_sign_in(member, response, session)


@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(
    response: Response,
    session: DatabaseSession,
    key: Annotated[str, Cookie(alias=COOKIE)] = "",
) -> None:
    end_sign_in(key, response, session)


@router.post("/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
def forgot_password(address: EmailAddress, session: DatabaseSession) -> None:
    """Email a link. The answer never tells whether the account exists."""
    email = address.email
    if _find_member(email, session):
        purpose = Purpose.RESET
    elif email == owner_email():
        # This is how the owner joins, as nobody is there yet to invite them.
        purpose = Purpose.INVITATION
    else:
        return
    if not _was_just_sent(email, purpose, session):
        _send_link(email, purpose, session)


@router.post("/link")
def read_link(link: LinkKey, session: DatabaseSession) -> LinkView:
    return LinkView.model_validate(_open_link(link.key, session))


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def choose_password(
    choice: NewPassword, response: Response, session: DatabaseSession
) -> None:
    """Use a link from an email to join, or to replace a forgotten password."""
    link = _open_link(choice.key, session)
    member = _find_member(link.email, session) or Member(email=link.email)
    member.password_hash = hash_password(choice.password)
    session.add(member)
    session.flush()

    # A new password signs out every other device.
    session.execute(delete(SignIn).where(SignIn.user_id == member.user_id))
    session.execute(delete(EmailLink).where(EmailLink.email == link.email))
    _forget_failures(member.email, session)
    start_sign_in(member, response, session)


@router.get("/people", dependencies=[Depends(current_owner)])
def list_people(session: DatabaseSession) -> list[Person]:
    members = session.scalars(select(Member.email).order_by(Member.joined_at))
    invited = session.scalars(
        select(EmailLink.email)
        .where(
            EmailLink.purpose == Purpose.INVITATION,
            EmailLink.expires_at > datetime.now(UTC),
        )
        .order_by(EmailLink.expires_at)
    )
    return [
        *(Person(email=email, has_joined=True) for email in members),
        *(Person(email=email, has_joined=False) for email in invited),
    ]


@router.post("/people", status_code=status.HTTP_204_NO_CONTENT)
def invite(
    address: EmailAddress,
    owner: Annotated[Member, Depends(current_owner)],
    session: DatabaseSession,
) -> None:
    if _find_member(address.email, session):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This person already has an account."
        )
    _send_link(address.email, Purpose.INVITATION, session, owner.email)


@router.delete("/people/{email}", status_code=status.HTTP_204_NO_CONTENT)
def remove_person(
    email: str,
    owner: Annotated[Member, Depends(current_owner)],
    session: DatabaseSession,
    photos: Photos,
) -> None:
    """Cancel an invitation, or delete an account with everything in it."""
    if email == owner.email:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot remove your own account."
        )
    session.execute(delete(EmailLink).where(EmailLink.email == email))
    if member := _find_member(email, session):
        _delete_everything(member, session, photos)
    session.commit()


def _delete_everything(member: Member, session: Session, photos: PhotoStore) -> None:
    user_id = member.user_id
    for kind in (Item, Upload, TryOn, BodyPhoto):
        ids = session.scalars(select(kind.id).where(kind.owner_id == user_id))
        photos.delete(list(ids))
    for mapper in Base.registry.mappers:
        if hasattr(mapper.class_, "owner_id"):
            session.execute(
                delete(mapper.class_).where(mapper.class_.owner_id == user_id)
            )
    session.execute(delete(SignIn).where(SignIn.user_id == user_id))
    session.delete(member)


def _find_member(email: str, session: Session) -> Member | None:
    return session.scalar(select(Member).where(Member.email == email))


def _forget_failures(email: str, session: Session) -> None:
    session.execute(delete(FailedSignIn).where(FailedSignIn.email == email))


def _open_link(key: str, session: Session) -> EmailLink:
    link = session.get(EmailLink, hash_key(key))
    if link is None or link.expires_at < datetime.now(UTC):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "This link has expired or was already used."
        )
    return link


def _was_just_sent(email: str, purpose: Purpose, session: Session) -> bool:
    sent_after = datetime.now(UTC) - TIME_BETWEEN_EMAILS
    return (
        session.scalar(
            select(EmailLink).where(
                EmailLink.email == email,
                EmailLink.purpose == purpose,
                EmailLink.expires_at > sent_after + VALID_FOR[purpose],
            )
        )
        is not None
    )


def _send_link(
    email: str, purpose: Purpose, session: Session, invited_by: str = ""
) -> None:
    """Email a new link. Older ones for the same purpose stop working."""
    key = secrets.token_urlsafe(32)
    session.execute(
        delete(EmailLink).where(EmailLink.email == email, EmailLink.purpose == purpose)
    )
    session.add(
        EmailLink(
            key_hash=hash_key(key),
            email=email,
            purpose=purpose,
            expires_at=datetime.now(UTC) + VALID_FOR[purpose],
        )
    )
    # Browsers do not send the part after "#", so the key stays out of logs.
    url = f"{website()}/choose-password#{key}"
    try:
        _email_link(email, purpose, url, invited_by)
    except brevo.EmailNotSent as error:
        session.rollback()
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The email could not be sent. Please try again later.",
        ) from error
    session.commit()


def _email_link(email: str, purpose: Purpose, url: str, invited_by: str) -> None:
    picture = None
    if purpose == Purpose.INVITATION:
        title = f"You are invited to {APP_NAME}"
        inviter = f"{invited_by} invited you to join. " if invited_by else ""
        text = (
            f"{inviter}{APP_NAME} plans what to wear from your own clothes, matched "
            "to the weather and your day."
        )
        button = "Accept the invitation"
        note = "The link works once, for the next 7 days."
        picture = ("An outfit laid out", f"{website()}/invitation.jpg")
    else:
        title = "Choose a new password"
        text = f"We got a request to reset the password of your {APP_NAME} account."
        button = "Choose a new password"
        note = (
            "The link works once, for the next hour. If you did not ask for it, "
            "ignore this email. Your password stays the same."
        )
    html = email_page(
        title,
        text,
        (button, url),
        picture=picture,
        note=note,
        shows_address=True,
        footer=f"Sent to {email} by",
        footer_link=(APP_NAME, website()),
    )
    plain = f"{title}\n\n{text}\n\n{button}: {url}\n\n{note}"
    brevo.send_email(email, title, html, plain)
