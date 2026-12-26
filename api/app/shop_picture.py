"""Makes the shop-style picture of an item, from its photo to its final colors."""

import io
from datetime import UTC, datetime

from PIL import Image

from app.cutout import cut_out, to_webp
from app.models import Item, Part
from app.photo_reader import TYPES_OF_PART
from app.photos import PhotoStore
from app.pieces import Finder, find_pieces, picture_of
from app.studio import Look, match_color, redraw


def make_shop_picture(item: Item, photos: PhotoStore, find: Finder) -> None:
    original = Image.open(io.BytesIO(photos.read(item.id, "original"))).convert("RGB")
    if item.is_worn is None:
        _read_again(item, original, photos, find)
    cutout = Image.open(io.BytesIO(photos.read(item.id, "cutout"))).convert("RGBA")
    look = Look(
        category=item.category,
        color=item.color,
        pattern=item.pattern,
        details=item.details or (),
        is_worn=item.is_worn,
    )
    picture = redraw(picture_of(item, original, cutout), look)
    redrawn = match_color(cut_out(picture, find.subject(picture)), cutout, look)
    photos.save(item.id, "redrawn", to_webp(redrawn))
    item.photo = "redrawn"
    item.has_redrawn = True
    item.photo_version += 1
    item.redrawn_at = datetime.now(UTC)


def _read_again(
    item: Item, original: Image.Image, photos: PhotoStore, find: Finder
) -> None:
    """Find the item in a photo that was not read when it was added."""
    part = next(
        (part for part, types in TYPES_OF_PART.items() if item.category in types), None
    )
    pieces = find_pieces(original, find, [part] if part else list(Part))
    if not pieces:
        item.is_worn = False
        return
    found = pieces[0].item
    item.is_worn = found.is_worn
    item.clothing_box = found.clothing_box
    item.photo_problem = found.photo_problem
    if item.details is None:
        # The owner has not corrected these.
        item.details = found.details
        item.color = found.color
        item.pattern = found.pattern
    photos.save(item.id, "cutout", to_webp(pieces[0].cutout))
