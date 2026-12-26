from datetime import UTC, date, datetime, time
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import JSON, DateTime, Dialect, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Category(StrEnum):
    SHIRT = "shirt"
    T_SHIRT = "t-shirt"
    SWEATER = "sweater"
    JACKET = "jacket"
    TRADITIONAL = "traditional"
    DRESS = "dress"
    SAREE = "saree"
    TROUSERS = "trousers"
    JEANS = "jeans"
    SHORTS = "shorts"
    SKIRT = "skirt"
    SHOES = "shoes"
    BOOTS = "boots"
    ACCESSORY = "accessory"


class Pattern(StrEnum):
    PLAIN = "plain"
    STRIPED = "striped"
    CHECKED = "checked"
    FLORAL = "floral"
    PRINTED = "printed"


class Occasion(StrEnum):
    CASUAL = "casual"
    OFFICE = "office"
    FESTIVE = "festive"


class Warmth(StrEnum):
    LIGHT = "light"
    MEDIUM = "medium"
    WARM = "warm"


class Fit(StrEnum):
    GOOD = "good"
    TIGHT = "tight"
    LOOSE = "loose"


class UtcDateTime(TypeDecorator):
    """A moment in UTC. SQLite forgets the time zone, so it is put back."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UtcDateTime}


class Detail(StrEnum):
    """A part of a piece of clothing that its shop-style picture has to keep."""

    HOOD = "hood"
    COLLAR = "collar"
    BUTTONS = "buttons"
    ZIP = "zip"
    CHEST_POCKET = "chest pocket"
    FRONT_POCKETS = "front pockets"
    DRAWSTRINGS = "drawstrings"
    LOGO = "logo or print"
    LONG_SLEEVES = "long sleeves"
    SHORT_SLEEVES = "short sleeves"


class Part(StrEnum):
    """The clothes in one photo, from top to bottom."""

    TOP = "top"
    ONE_PIECE = "one piece"
    BOTTOM = "bottom"
    SHOES = "shoes"


class PhotoProblem(StrEnum):
    SCREENSHOT = "screenshot"
    SMALL = "small"


class Item(Base):
    """One piece of clothing. Category stays empty until its owner sets it."""

    __tablename__ = "items"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(default="")
    category: Mapped[str | None]
    color: Mapped[str]
    pattern: Mapped[str] = mapped_column(default=Pattern.PLAIN)
    occasions: Mapped[list[str]] = mapped_column(JSON, default=list)
    warmth: Mapped[str] = mapped_column(default=Warmth.LIGHT)
    # Clothes that do not fit are kept, but never suggested.
    fit: Mapped[str] = mapped_column(default=Fit.GOOD)
    price: Mapped[float | None]
    # Which picture is shown, and a count that changes with every new picture.
    photo: Mapped[str] = mapped_column(default="cutout")
    photo_version: Mapped[int] = mapped_column(default=1)
    has_redrawn: Mapped[bool] = mapped_column(default=False)
    # Where the clothing is in the original photo: left, top, right and bottom.
    clothing_box: Mapped[list[int]] = mapped_column(JSON, default=list)
    # Whether someone wears it in the photo. Then only its cutout is used, because
    # the photo shows more. Empty when the photo has not been read.
    is_worn: Mapped[bool | None]
    # Empty until the photo has been read or the owner has filled them in.
    details: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True))
    photo_problem: Mapped[str | None]
    # True until the owner has looked at details that may be wrong.
    needs_check: Mapped[bool] = mapped_column(default=False)
    batch_id: Mapped[str | None] = mapped_column(index=True)
    # Shop-style pictures are made one by one, whenever there is time.
    picture_due: Mapped[bool] = mapped_column(default=False)
    picture_attempts: Mapped[int] = mapped_column(default=0)
    redrawn_at: Mapped[datetime | None]
    busy_until: Mapped[datetime | None]
    wears_since_wash: Mapped[int] = mapped_column(default=0)
    in_laundry: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class Batch(Base):
    """Photos that were added together."""

    __tablename__ = "batches"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    # The clothes to add from each photo.
    parts: Mapped[list[str]] = mapped_column(JSON)
    tell_by_email: Mapped[bool] = mapped_column(default=False)
    tell_by_phone: Mapped[bool] = mapped_column(default=False)
    photo_count: Mapped[int] = mapped_column(default=0)
    # True once the browser has sent every photo.
    is_complete: Mapped[bool] = mapped_column(default=False)
    finished_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class Upload(Base):
    """A photo that still has to be turned into clothes."""

    __tablename__ = "uploads"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    batch_id: Mapped[str] = mapped_column(index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    # Set while the photo is being read, or until it is tried again.
    busy_until: Mapped[datetime | None]
    failure: Mapped[str] = mapped_column(default="")
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class BodyPhoto(Base):
    """The photo of themselves that someone tries clothes on with."""

    __tablename__ = "body_photos"

    owner_id: Mapped[str] = mapped_column(primary_key=True)
    # Changes with every new photo.
    id: Mapped[str] = mapped_column(default=lambda: str(uuid4()))


class TryOn(Base):
    """A picture of someone in an outfit. It is kept, so it is only made once."""

    __tablename__ = "try_ons"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    # Sorted, so that the same outfit is not made twice.
    item_ids: Mapped[list[str]] = mapped_column(JSON)
    is_due: Mapped[bool] = mapped_column(default=True)
    attempts: Mapped[int] = mapped_column(default=0)
    busy_until: Mapped[datetime | None]
    failure: Mapped[str] = mapped_column(default="")
    # A count that changes with every new picture. Zero means there is none yet.
    picture_version: Mapped[int] = mapped_column(default=0)
    made_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class DayPlan(Base):
    """What one person wears, or is about to wear, on one day."""

    __tablename__ = "day_plans"

    owner_id: Mapped[str] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    occasion: Mapped[str | None]
    item_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    # True once the owner has swapped a piece, so the outfit is left alone.
    chosen: Mapped[bool] = mapped_column(default=False)
    # Empty when the day follows the owner's preference.
    for_weather: Mapped[bool | None]
    # True when the owner added the jacket to the look. A jacket for the weather
    # comes off inside, so pictures show it beside the outfit.
    jacket_in_look: Mapped[bool] = mapped_column(default=False)
    rejected: Mapped[list[list[str]]] = mapped_column(JSON, default=list)
    worn: Mapped[bool] = mapped_column(default=False)


class Favorite(Base):
    """An outfit someone wants to keep."""

    __tablename__ = "favorites"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    # Sorted, so that the same outfit is not kept twice.
    item_ids: Mapped[list[str]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class Activity(StrEnum):
    SIGHTSEEING = "sightseeing"
    WORK = "work"
    BEACH = "beach"
    HIKING = "hiking"
    CELEBRATION = "celebration"


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(index=True)
    # Places in the order of the trip, each with the day of arrival.
    stops: Mapped[list[dict]] = mapped_column(JSON)
    first_day: Mapped[date]
    last_day: Mapped[date]
    activities: Mapped[list[str]] = mapped_column(JSON, default=list)
    has_laundry: Mapped[bool] = mapped_column(default=False)
    for_weather: Mapped[bool] = mapped_column(default=True)
    # Days the owner has set an occasion for, by date.
    occasions: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    packed: Mapped[list[str]] = mapped_column(JSON, default=list)


class Preferences(Base):
    __tablename__ = "preferences"

    owner_id: Mapped[str] = mapped_column(primary_key=True)
    place: Mapped[str | None]
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    # Monday is 0, as in date.weekday().
    office_days: Mapped[list[int]] = mapped_column(JSON, default=lambda: [1, 2, 3])
    repeat_after_days: Mapped[int] = mapped_column(default=14)
    folds_sleeves: Mapped[bool] = mapped_column(default=True)
    # False when outfits are chosen for their looks, whatever the weather.
    for_weather: Mapped[bool] = mapped_column(default=True)


class Reminder(Base):
    """When and where one person gets the outfit of the day."""

    __tablename__ = "reminders"

    owner_id: Mapped[str] = mapped_column(primary_key=True)
    send_at: Mapped[time] = mapped_column(default=time(6, 30))
    timezone: Mapped[str] = mapped_column(default="UTC")
    fahrenheit: Mapped[bool] = mapped_column(default=False)
    # Left empty when no email is wanted.
    email: Mapped[str] = mapped_column(default="")
    last_sent: Mapped[date | None]


class Device(Base):
    """A browser that agreed to show notifications."""

    __tablename__ = "devices"

    endpoint: Mapped[str] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(index=True)
    p256dh: Mapped[str]
    auth: Mapped[str]
    # False if it was only added to hear when photos are ready.
    gets_outfits: Mapped[bool] = mapped_column(default=True)


class Member(Base):
    """Someone with an account."""

    __tablename__ = "members"

    user_id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    joined_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class SignIn(Base):
    """One browser that is signed in."""

    __tablename__ = "sign_ins"

    key_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    expires_at: Mapped[datetime]


class FailedSignIn(Base):
    __tablename__ = "failed_sign_ins"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(index=True)
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class EmailLink(Base):
    """A link that was emailed to join, or to replace a password."""

    __tablename__ = "email_links"

    key_hash: Mapped[str] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(index=True)
    purpose: Mapped[str]
    expires_at: Mapped[datetime]
