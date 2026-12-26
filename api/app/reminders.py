"""Sends each person their outfit of the day at the time they chose."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app import brevo, push, timer
from app.auth import CurrentUserId
from app.board import draw_board
from app.day_plans import OutfitView, Week
from app.models import Device, Reminder
from app.morning_message import write_message
from app.photos import Photos, PhotoStore, PhotosUnavailable
from app.storage import DatabaseSession

# A reminder that could not be sent is tried again for this long.
SEND_WITHIN = timedelta(hours=1)

router = APIRouter(prefix="/api/reminder", tags=["reminder"])


class ReminderSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    send_at: time
    timezone: str
    fahrenheit: bool
    # Left empty when no email is wanted.
    email: str = Field(max_length=254, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, name: str) -> str:
        if name not in available_timezones():
            raise ValueError("Unknown time zone.")
        return name


class ReminderView(ReminderSettings):
    can_email: bool
    push_key: str | None


class DeviceKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class NewDevice(BaseModel):
    endpoint: str = Field(max_length=1000)
    keys: DeviceKeys
    gets_outfits: bool = True


def _load_reminder(user_id: str, session: Session) -> Reminder:
    reminder = session.get(Reminder, user_id)
    if reminder is None:
        reminder = Reminder(owner_id=user_id)
        session.add(reminder)
        session.flush()
    return reminder


def _view(reminder: Reminder) -> ReminderView:
    settings = ReminderSettings.model_validate(reminder)
    return ReminderView(
        **settings.model_dump(),
        can_email=brevo.is_set_up(),
        push_key=push.public_key(),
    )


@router.get("")
def get_reminder(user_id: CurrentUserId, session: DatabaseSession) -> ReminderView:
    return _view(_load_reminder(user_id, session))


@router.put("")
def update_reminder(
    settings: ReminderSettings, user_id: CurrentUserId, session: DatabaseSession
) -> ReminderView:
    reminder = _load_reminder(user_id, session)
    for field, value in settings.model_dump().items():
        setattr(reminder, field, value)
    _schedule_or_refuse(session)
    session.commit()
    return _view(reminder)


@router.put("/devices", status_code=status.HTTP_204_NO_CONTENT)
def add_device(
    device: NewDevice, user_id: CurrentUserId, session: DatabaseSession
) -> None:
    if not push.is_push_service(device.endpoint):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "This browser is not supported."
        )
    known = session.get(Device, device.endpoint)
    is_already_on = known and known.owner_id == user_id and known.gets_outfits
    # A shared browser belongs to whoever turned notifications on last.
    session.merge(
        Device(
            endpoint=device.endpoint,
            owner_id=user_id,
            gets_outfits=device.gets_outfits or bool(is_already_on),
            **device.keys.model_dump(),
        )
    )
    _load_reminder(user_id, session)
    _schedule_or_refuse(session)
    session.commit()


@router.get("/devices")
def gets_outfits(
    endpoint: str, user_id: CurrentUserId, session: DatabaseSession
) -> bool:
    """Say whether this browser shows the morning message."""
    device = session.get(Device, endpoint)
    return device is not None and device.owner_id == user_id and device.gets_outfits


@router.delete("/devices", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(
    endpoint: str, user_id: CurrentUserId, session: DatabaseSession
) -> None:
    device = session.get(Device, endpoint)
    if device and device.owner_id == user_id:
        session.delete(device)
        session.commit()


@router.post("/test", status_code=status.HTTP_204_NO_CONTENT)
def send_now(user_id: CurrentUserId, session: DatabaseSession, photos: Photos) -> None:
    """Send today's outfit right away, to try the settings out."""
    if not _send(_load_reminder(user_id, session), datetime.now(UTC), session, photos):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Nothing was sent. Turn on a notification or email first.",
        )


@router.post("/due")
def send_due_reminders(
    session: DatabaseSession,
    photos: Photos,
    authorization: Annotated[str, Header()] = "",
) -> dict[str, int]:
    """Send what is due, and tell the timer when to call again."""
    if not timer.is_calling(authorization):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong key.")
    sent = send_due(datetime.now(UTC), session, photos)
    _schedule_or_refuse(session)
    return {"sent": sent}


def _schedule_or_refuse(session: Session) -> None:
    """Tell the timer when the next message is due, if there is a timer."""
    if not timer.is_set_up():
        return
    session.flush()
    try:
        timer.wake_at(next_due(datetime.now(UTC), session))
    except timer.TimerUnavailable as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The morning message could not be scheduled. Please try again.",
        ) from error


def next_due(now: datetime, session: Session) -> datetime | None:
    """Return when the next message is due. It is in the past after a failure."""
    wanted = select(Reminder).where(
        or_(
            Reminder.email != "",
            Reminder.owner_id.in_(select(Device.owner_id).where(Device.gets_outfits)),
        )
    )
    return min(
        (_next_time(reminder, now) for reminder in session.scalars(wanted)),
        default=None,
    )


def _next_time(reminder: Reminder, now: datetime) -> datetime:
    zone = ZoneInfo(reminder.timezone)
    today = now.astimezone(zone).date()
    due = datetime.combine(today, reminder.send_at, zone)
    if reminder.last_sent == today or now >= due + SEND_WITHIN:
        due = datetime.combine(today + timedelta(days=1), reminder.send_at, zone)
    return due.astimezone(UTC)


def send_due(now: datetime, session: Session, photos: PhotoStore) -> int:
    sent = 0
    for reminder in session.scalars(select(Reminder)).all():
        today = _due_day(reminder, now)
        if today is None or not _claim(reminder, today, session):
            continue
        if _send(reminder, now, session, photos):
            sent += 1
        else:
            reminder.last_sent = None
            session.commit()
    return sent


def _due_day(reminder: Reminder, now: datetime) -> date | None:
    """Return the person's date if their time has just passed."""
    local = now.astimezone(ZoneInfo(reminder.timezone))
    due = datetime.combine(local.date(), reminder.send_at, local.tzinfo)
    return local.date() if due <= local < due + SEND_WITHIN else None


def _claim(reminder: Reminder, today: date, session: Session) -> bool:
    """Mark the day as sent, unless another call was faster."""
    claimed = session.execute(
        update(Reminder)
        .where(
            Reminder.owner_id == reminder.owner_id,
            or_(Reminder.last_sent.is_(None), Reminder.last_sent != today),
        )
        .values(last_sent=today)
    )
    session.commit()
    return claimed.rowcount == 1


def _send(
    reminder: Reminder, now: datetime, session: Session, photos: PhotoStore
) -> bool:
    """Send today's outfit everywhere it is wanted. True if anything arrived."""
    devices = session.scalars(
        select(Device).where(Device.owner_id == reminder.owner_id, Device.gets_outfits)
    ).all()
    if not devices and not reminder.email:
        return False

    today = now.astimezone(ZoneInfo(reminder.timezone)).date()
    outfit = Week(reminder.owner_id, today, session).save()[0]
    picture_url = _picture_url(outfit, photos)
    message = write_message(outfit, picture_url, reminder)

    arrived = push.notify_all(
        devices,
        session,
        title=message.title,
        body=message.summary,
        image=picture_url,
        address="/outfits",
        tag="outfit-of-the-day",
    )
    session.commit()

    if reminder.email:
        try:
            brevo.send_email(reminder.email, message.title, message.html, message.text)
            arrived = True
        except brevo.EmailNotSent:
            pass
    return arrived


def _picture_url(outfit: OutfitView, photos: PhotoStore) -> str:
    """Return an address for the outfit's picture, or nothing if there is none."""
    if not outfit.pieces or not timer.is_set_up():
        return ""
    look = {p.slot: p.item for p in outfit.pieces if not p.outside}
    try:
        return timer.keep_picture(draw_board(look, photos))
    except (PhotosUnavailable, timer.TimerUnavailable):
        return ""
