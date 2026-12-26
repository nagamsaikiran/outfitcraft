import io
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, computed_field
from sqlalchemy import select

from app import cloudflare
from app.auth import CurrentUserId
from app.colors import PALETTE
from app.cutout import to_webp
from app.folding import fold
from app.models import (
    Category,
    Detail,
    Fit,
    Item,
    Occasion,
    Pattern,
    PhotoProblem,
    TryOn,
    Warmth,
)
from app.photo_queue import queue
from app.photos import PhotoKind, Photos
from app.storage import DatabaseSession

Color = Literal[tuple(PALETTE)]

router = APIRouter(prefix="/api/items", tags=["items"])


class ItemDetails(BaseModel):
    """The parts of an item its owner can change."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(max_length=80)
    category: Category | None
    color: Color
    pattern: Pattern = Pattern.PLAIN
    # Empty when nobody has looked for them yet.
    details: list[Detail] | None = None
    occasions: list[Occasion]
    warmth: Warmth
    fit: Fit
    photo: PhotoKind
    price: float | None = Field(default=None, ge=0, le=1_000_000)


class ItemView(ItemDetails):
    id: str
    in_laundry: bool
    has_redrawn: bool
    picture_due: bool
    needs_check: bool
    photo_problem: PhotoProblem | None
    photo_version: int = Field(exclude=True)

    @computed_field
    @property
    def photo_url(self) -> str:
        return f"/api/items/{self.id}/photos/{self.photo}?v={self.photo_version}"

    @computed_field
    @property
    def folded_url(self) -> str:
        """The picture for an outfit, with a new address whenever it changes."""
        version = f"{self.photo}-{self.category}-{self.photo_version}"
        return f"/api/items/{self.id}/folded?v={version}"


def own_item(item_id: str, user_id: CurrentUserId, session: DatabaseSession) -> Item:
    item = session.get(Item, item_id)
    if item is None or item.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found.")
    return item


OwnItem = Annotated[Item, Depends(own_item)]


@router.get("")
def list_items(user_id: CurrentUserId, session: DatabaseSession) -> list[ItemView]:
    items = session.scalars(
        select(Item).where(Item.owner_id == user_id).order_by(Item.created_at.desc())
    )
    return [ItemView.model_validate(item) for item in items]


@router.get("/{item_id}")
def get_item(item: OwnItem) -> ItemView:
    return ItemView.model_validate(item)


@router.put("/{item_id}")
def update_item(
    details: ItemDetails, item: OwnItem, session: DatabaseSession
) -> ItemView:
    if details.photo == "redrawn" and not item.has_redrawn:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "This item has no shop-style picture yet.",
        )
    changes = {
        field: value
        for field, value in details.model_dump(mode="json").items()
        if value != getattr(item, field)
    }
    if item.details is None and changes.keys() & {"category", "color", "pattern"}:
        # From now on, these come from the owner and not from the photo.
        changes.setdefault("details", [])
    is_new = item.category is None and details.category is not None
    for field, value in changes.items():
        setattr(item, field, value)
    item.needs_check = False
    if is_new and cloudflare.is_set_up():
        _ask_for_picture(item)
    session.commit()
    queue.wake()
    return ItemView.model_validate(item)


@router.post("/{item_id}/redraw", status_code=status.HTTP_202_ACCEPTED)
def redraw_item(item: OwnItem, session: DatabaseSession) -> ItemView:
    """Ask for a new shop-style picture, made from the original photo."""
    if not cloudflare.is_set_up():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Shop-style pictures are not set up yet. The README explains how.",
        )
    if item.category is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a type for this item first."
        )
    _ask_for_picture(item)
    session.commit()
    queue.wake()
    return ItemView.model_validate(item)


def _ask_for_picture(item: Item) -> None:
    item.picture_due = True
    item.picture_attempts = 0


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item: OwnItem, session: DatabaseSession, photos: Photos) -> None:
    looks = session.scalars(select(TryOn).where(TryOn.owner_id == item.owner_id))
    unused = [look for look in looks if item.id in look.item_ids]
    photos.delete([item.id, *(look.id for look in unused)])
    for look in unused:
        session.delete(look)
    session.delete(item)
    session.commit()


@router.get("/{item_id}/photos/{kind}")
def get_photo(kind: PhotoKind, item: OwnItem, photos: Photos) -> Response:
    if kind == "redrawn" and not item.has_redrawn:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found.")
    return Response(
        photos.read(item.id, kind),
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.get("/{item_id}/folded")
def get_folded(item: OwnItem, photos: Photos) -> Response:
    """Return the picture of an item as it lies in an outfit."""
    photo = Image.open(io.BytesIO(photos.read(item.id, item.photo)))
    return Response(
        to_webp(fold(photo, item.category)),
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )
