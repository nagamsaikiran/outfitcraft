"""Adds clothes from photos. The queue in photo_queue.py does the slow part."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from app import brevo, push
from app.auth import CurrentUserId
from app.cutout import UnreadablePhoto, open_photo
from app.models import Batch, Item, Part, Upload
from app.photo_queue import queue
from app.photos import Photos
from app.storage import DatabaseSession

MAX_UPLOAD_BYTES = 15_000_000
MOST_PHOTOS = 100

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


class NewBatch(BaseModel):
    parts: list[Part] = Field(default=list(Part), min_length=1)
    tell_by_email: bool = False
    tell_by_phone: bool = False


class BatchCreated(BaseModel):
    id: str


class FailedPhoto(BaseModel):
    id: str
    reason: str


class Progress(BaseModel):
    """How far the photos are that were added last, or that are not done yet."""

    photos: int
    photos_read: int
    items: list[str]
    pictures: int
    pictures_made: int
    # Empty when there is nothing left to do.
    ready_at: datetime | None
    # True when it carries on tomorrow, with the next free allowance.
    is_paused: bool
    failed: list[FailedPhoto]
    can_email: bool
    push_key: str | None


def own_batch(batch_id: str, user_id: CurrentUserId, session: DatabaseSession) -> Batch:
    batch = session.get(Batch, batch_id)
    if batch is None or batch.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "These photos were not found.")
    return batch


def own_failed_upload(
    upload_id: str, user_id: CurrentUserId, session: DatabaseSession
) -> Upload:
    upload = session.get(Upload, upload_id)
    if upload is None or upload.owner_id != user_id or not upload.failure:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found.")
    return upload


OwnBatch = Annotated[Batch, Depends(own_batch)]
FailedUpload = Annotated[Upload, Depends(own_failed_upload)]


@router.get("")
def get_progress(user_id: CurrentUserId, session: DatabaseSession) -> Progress:
    newest_first = (
        select(Batch)
        .where(Batch.owner_id == user_id, Batch.photo_count > 0)
        .order_by(Batch.created_at.desc())
    )
    batches = session.scalars(newest_first.where(Batch.finished_at.is_(None))).all()
    batches = batches or session.scalars(newest_first.limit(1)).all()
    ids = [batch.id for batch in batches]

    items = session.scalars(
        select(Item).where(Item.batch_id.in_(ids)).order_by(Item.created_at.desc())
    ).all()
    uploads = session.scalars(
        select(Upload).where(Upload.owner_id == user_id).order_by(Upload.created_at)
    ).all()
    waiting = sum(not upload.failure for upload in uploads)
    is_busy = waiting > 0 or any(item.picture_due for item in items)
    photo_count = sum(batch.photo_count for batch in batches)
    return Progress(
        photos=photo_count,
        photos_read=photo_count - waiting,
        items=[item.id for item in items],
        pictures=sum(item.picture_due or item.has_redrawn for item in items),
        pictures_made=sum(item.has_redrawn and not item.picture_due for item in items),
        ready_at=queue.ready_at(session) if is_busy else None,
        is_paused=is_busy and queue.is_paused,
        failed=[
            FailedPhoto(id=upload.id, reason=upload.failure)
            for upload in uploads
            if upload.failure
        ],
        can_email=brevo.is_set_up(),
        push_key=push.public_key(),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def start_batch(
    new: NewBatch, user_id: CurrentUserId, session: DatabaseSession
) -> BatchCreated:
    batch = Batch(owner_id=user_id, **new.model_dump(mode="json"))
    session.add(batch)
    session.commit()
    return BatchCreated(id=batch.id)


@router.post("/{batch_id}/photos", status_code=status.HTTP_202_ACCEPTED)
def add_photo(
    photo: UploadFile, batch: OwnBatch, session: DatabaseSession, photos: Photos
) -> None:
    """Keep a photo for the queue, which reads it as soon as it can."""
    if batch.photo_count >= MOST_PHOTOS:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Add up to {MOST_PHOTOS} photos at once."
        )
    content = photo.file.read(MAX_UPLOAD_BYTES + 1)
    _check(content)

    upload = Upload(owner_id=batch.owner_id, batch_id=batch.id)
    session.add(upload)
    session.flush()
    photos.save(upload.id, "original", content)
    # Several photos arrive at once, so the database does the counting.
    session.execute(
        update(Batch)
        .where(Batch.id == batch.id)
        .values(photo_count=Batch.photo_count + 1)
    )
    session.commit()
    queue.wake()


def read_photo(photo: UploadFile) -> Image.Image:
    return _check(photo.file.read(MAX_UPLOAD_BYTES + 1))


def _check(content: bytes) -> Image.Image:
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "This photo is too large."
        )
    try:
        return open_photo(content)
    except UnreadablePhoto as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error


@router.post("/{batch_id}/complete", status_code=status.HTTP_204_NO_CONTENT)
def complete_batch(batch: OwnBatch, session: DatabaseSession) -> None:
    """Every photo has arrived, so a message can follow once they are done."""
    batch.is_complete = True
    session.commit()
    queue.wake()


@router.get("/{upload_id}/photo")
def get_photo(upload: FailedUpload, photos: Photos) -> Response:
    return Response(
        photos.read(upload.id, "original"),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/{upload_id}/retry", status_code=status.HTTP_204_NO_CONTENT)
def retry(upload: FailedUpload, session: DatabaseSession) -> None:
    upload.failure = ""
    upload.attempts = 0
    upload.busy_until = None
    session.commit()
    queue.wake()


@router.delete("/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upload(
    upload: FailedUpload, session: DatabaseSession, photos: Photos
) -> None:
    photos.delete([upload.id])
    session.delete(upload)
    session.commit()
