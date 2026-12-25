import io
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, computed_field
from sqlalchemy import select

from app import cloudflare
from app.auth import CurrentUserId
from app.colors import PALETTE, main_color
from app.cutout import (
    UnreadablePhoto,
    clothing_box,
    crop_around,
    cut_out,
    find_clothing,
    open_photo,
    to_webp,
)
from app.models import Category, Fit, Item, Occasion, Pattern, Warmth
from app.photo_reader import read_details
from app.photos import PhotoKind, Photos
from app.storage import DatabaseSession
from app.studio import match_color, redraw

MAX_UPLOAD_BYTES = 15_000_000

Color = Literal[tuple(PALETTE)]

router = APIRouter(prefix="/api/items", tags=["items"])


class ItemDetails(BaseModel):
    """The parts of an item its owner can change."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(max_length=80)
    category: Category | None
    color: Color
    pattern: Pattern = Pattern.PLAIN
    occasions: list[Occasion]
    warmth: Warmth
    fit: Fit
    photo: PhotoKind
    price: float | None = Field(default=None, ge=0, le=1_000_000)


class ItemView(ItemDetails):
    id: str
    in_laundry: bool
    has_redrawn: bool
    photo_version: int = Field(exclude=True)

    @computed_field
    @property
    def photo_url(self) -> str:
        return f"/api/items/{self.id}/photos/{self.photo}?v={self.photo_version}"


def clothing_finder() -> Callable[[Image.Image], Image.Image]:
    return find_clothing


ClothingFinder = Annotated[
    Callable[[Image.Image], Image.Image], Depends(clothing_finder)
]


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


@router.post("", status_code=status.HTTP_201_CREATED)
def add_item(
    photo: UploadFile,
    user_id: CurrentUserId,
    session: DatabaseSession,
    photos: Photos,
    find: ClothingFinder,
) -> ItemView:
    content = photo.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "This photo is too large."
        )
    try:
        original = open_photo(content)
    except UnreadablePhoto as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error

    mask = find(original)
    cutout = cut_out(original, mask)
    box = clothing_box(mask)
    item = Item(owner_id=user_id, color=main_color(cutout), clothing_box=box)
    _fill_in(item, crop_around(box, original))
    session.add(item)
    session.flush()
    photos.save(item.id, "original", to_webp(original))
    photos.save(item.id, "cutout", to_webp(cutout))
    session.commit()
    return ItemView.model_validate(item)


def _fill_in(item: Item, photo: Image.Image) -> None:
    """Describe the item from its photo. Its owner can do it if this fails."""
    if not cloudflare.is_set_up():
        return
    try:
        details = read_details(photo)
    except cloudflare.ModelUnavailable:
        return
    item.category = details.category
    item.occasions = details.occasions
    item.warmth = details.warmth
    item.pattern = details.pattern
    item.color = details.color or item.color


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
    for field, value in details.model_dump(mode="json").items():
        setattr(item, field, value)
    session.commit()
    return ItemView.model_validate(item)


@router.post("/{item_id}/redraw")
def redraw_item(
    item: OwnItem, session: DatabaseSession, photos: Photos, find: ClothingFinder
) -> ItemView:
    """Make a new shop-style picture from the original photo."""
    if not cloudflare.is_set_up():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Shop-style pictures are not set up yet. The README explains how.",
        )
    if item.category is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a type for this item first."
        )

    original = Image.open(io.BytesIO(photos.read(item.id, "original"))).convert("RGB")
    try:
        picture = redraw(crop_around(item.clothing_box, original), item.category)
    except cloudflare.ModelUnavailable as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The picture could not be made. Today's free pictures may be used up.",
        ) from error
    redrawn = match_color(
        cut_out(picture, find(picture)),
        Image.open(io.BytesIO(photos.read(item.id, "cutout"))).convert("RGBA"),
        item.color,
    )
    photos.save(item.id, "redrawn", to_webp(redrawn))
    item.photo = "redrawn"
    item.has_redrawn = True
    item.photo_version += 1
    session.commit()
    return ItemView.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item: OwnItem, session: DatabaseSession, photos: Photos) -> None:
    photos.delete([item.id])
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
