"""Shows people their outfits on a photo of themselves."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import cloudflare, outfits
from app.auth import CurrentUserId
from app.cutout import to_webp
from app.models import BodyPhoto, Item, TryOn
from app.outfits import Slot
from app.photo_queue import queue
from app.photos import Photos, PhotoStore
from app.storage import DatabaseSession
from app.uploads import read_photo

router = APIRouter(prefix="/api/try-on", tags=["outfits"])


class NewTryOn(BaseModel):
    item_ids: list[str] = Field(max_length=len(Slot))


class TryOnView(BaseModel):
    id: str
    item_ids: list[str]
    # Empty until the first picture is made.
    picture_url: str | None
    # The same picture, without the room around the person.
    cutout_url: str | None
    # Set while a picture is on its way.
    ready_at: datetime | None
    failure: str


class FittingRoom(BaseModel):
    # Empty until there is a photo to try clothes on with.
    photo_url: str | None
    # True when it carries on tomorrow, with the next free allowance.
    is_paused: bool
    looks: list[TryOnView]


def own_look(look_id: str, user_id: CurrentUserId, session: DatabaseSession) -> TryOn:
    look = session.get(TryOn, look_id)
    if look is None or look.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Picture not found.")
    return look


OwnLook = Annotated[TryOn, Depends(own_look)]


@router.get("")
def get_fitting_room(user_id: CurrentUserId, session: DatabaseSession) -> FittingRoom:
    photo = session.get(BodyPhoto, user_id)
    looks = session.scalars(select(TryOn).where(TryOn.owner_id == user_id)).all()
    return FittingRoom(
        photo_url=f"/api/try-on/photo?v={photo.id}" if photo else None,
        is_paused=queue.is_paused,
        looks=[_view(look, session) for look in looks],
    )


@router.put("/photo", status_code=status.HTTP_204_NO_CONTENT)
def set_photo(
    photo: UploadFile, user_id: CurrentUserId, session: DatabaseSession, photos: Photos
) -> None:
    """Use a new photo. Pictures made with the one before are deleted."""
    original = read_photo(photo)
    _delete_all(user_id, session, photos)
    body_photo = BodyPhoto(owner_id=user_id)
    session.add(body_photo)
    session.flush()
    photos.save(body_photo.id, "original", to_webp(original))
    session.commit()


@router.delete("/photo", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(
    user_id: CurrentUserId, session: DatabaseSession, photos: Photos
) -> None:
    _delete_all(user_id, session, photos)
    session.commit()


@router.get("/photo")
def get_photo(
    user_id: CurrentUserId, session: DatabaseSession, photos: Photos
) -> Response:
    photo = session.get(BodyPhoto, user_id)
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found.")
    return _picture(photos.read(photo.id, "original"))


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def try_on(
    new: NewTryOn, user_id: CurrentUserId, session: DatabaseSession
) -> TryOnView:
    """Return the picture of this outfit, and make it only if there is none."""
    if session.get(BodyPhoto, user_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Add a photo of yourself first."
        )
    items = session.scalars(
        select(Item).where(Item.owner_id == user_id, Item.id.in_(new.item_ids))
    )
    outfit = outfits.by_slot(items)
    if len(outfit) != len(new.item_ids) or not outfits.look_of(outfit):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "This is not a complete outfit."
        )
    item_ids = sorted(item.id for item in outfit.values())
    saved = session.scalars(select(TryOn).where(TryOn.owner_id == user_id))
    look = next((look for look in saved if look.item_ids == item_ids), None)
    if look is None:
        _refuse_without_model()
        look = TryOn(owner_id=user_id, item_ids=item_ids)
        session.add(look)
        session.commit()
        queue.wake()
    return _view(look, session)


@router.post("/{look_id}/redo", status_code=status.HTTP_202_ACCEPTED)
def redo(look: OwnLook, session: DatabaseSession) -> TryOnView:
    _refuse_without_model()
    look.is_due = True
    look.attempts = 0
    look.failure = ""
    session.commit()
    queue.wake()
    return _view(look, session)


@router.get("/{look_id}/{kind}")
def get_picture(
    kind: Literal["picture", "cutout"], look: OwnLook, photos: Photos
) -> Response:
    if not look.picture_version:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Picture not found.")
    return _picture(photos.read(look.id, "cutout" if kind == "cutout" else "redrawn"))


def _refuse_without_model() -> None:
    if not cloudflare.is_set_up():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Trying on is not set up yet. The README explains how.",
        )


def _delete_all(user_id: str, session: Session, photos: PhotoStore) -> None:
    kept = [
        *session.scalars(select(BodyPhoto).where(BodyPhoto.owner_id == user_id)),
        *session.scalars(select(TryOn).where(TryOn.owner_id == user_id)),
    ]
    photos.delete([record.id for record in kept])
    for record in kept:
        session.delete(record)
    session.flush()


def _view(look: TryOn, session: Session) -> TryOnView:
    url, version = f"/api/try-on/{look.id}", f"?v={look.picture_version}"
    return TryOnView(
        id=look.id,
        item_ids=look.item_ids,
        picture_url=f"{url}/picture{version}" if look.picture_version else None,
        cutout_url=f"{url}/cutout{version}" if look.picture_version else None,
        ready_at=queue.ready_at(session) if look.is_due else None,
        failure=look.failure,
    )


def _picture(content: bytes) -> Response:
    return Response(
        content,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=86400"},
    )
