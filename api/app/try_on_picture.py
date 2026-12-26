"""Makes the picture of someone in an outfit, from their photo and the clothes."""

import io
from datetime import UTC, datetime

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import fitting_room, outfits
from app.cutout import clothing_box, to_webp
from app.models import BodyPhoto, Item, Pattern, TryOn
from app.photos import PhotoKind, PhotoStore
from app.pieces import Finder
from app.studio import DETAIL_WORDS


def make_try_on(
    look: TryOn, session: Session, photos: PhotoStore, find: Finder
) -> None:
    person = session.get_one(BodyPhoto, look.owner_id)
    items = session.scalars(
        select(Item).where(Item.owner_id == look.owner_id, Item.id.in_(look.item_ids))
    )
    picture = fitting_room.dress(
        _open(person.id, "original", photos),
        {
            slot: (
                _name(item),
                _open(item.id, "redrawn" if item.has_redrawn else "cutout", photos),
            )
            for slot, item in outfits.by_slot(items).items()
        },
    )
    photos.save(look.id, "redrawn", to_webp(picture))
    photos.save(look.id, "cutout", to_webp(_alone(picture, find)))
    look.picture_version += 1
    look.failure = ""
    look.made_at = datetime.now(UTC)


def _alone(picture: Image.Image, find: Finder) -> Image.Image:
    """Cut the person out of the room, to stand beside their clothes."""
    mask = find.subject(picture)
    person = picture.convert("RGBA")
    person.putalpha(mask)
    return person.crop(clothing_box(mask))


def _name(item: Item) -> str:
    pattern = "" if item.pattern == Pattern.PLAIN else f"{item.pattern} "
    parts = [
        words
        for detail, words in DETAIL_WORDS.items()
        if detail in (item.details or ())
    ]
    details = f" with {' and '.join(parts)}" if parts else ""
    return f"{item.color} {pattern}{item.category}{details}"


def _open(id: str, kind: PhotoKind, photos: PhotoStore) -> Image.Image:
    return Image.open(io.BytesIO(photos.read(id, kind)))
