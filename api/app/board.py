"""Draws a whole outfit as one picture, for emails and notifications."""

import io

from PIL import Image

from app.items import ItemView
from app.outfits import Slot
from app.photos import PhotoStore

SIZE = (800, 1000)
BACKDROP = "#ebe8e2"

# Left, top and width in percent, drawn in this order. The website lays its
# outfits out in the same way, in web/src/components/outfit-board.tsx.
WITH_LAYERS = {
    Slot.BOTTOM: (-2, 38, 72),
    Slot.TOP: (1, 2, 58),
    Slot.DRESS: (-14, 8, 84),
    Slot.JACKET: (47, 1, 54),
    Slot.SWEATER: (54, 39, 44),
    Slot.SHOES: (60, 71, 36),
    Slot.ACCESSORY: (48, 76, 18),
}
WITHOUT_LAYERS = WITH_LAYERS | {
    Slot.BOTTOM: (1, 38, 74),
    Slot.TOP: (4, 1, 68),
    Slot.DRESS: (-8, 6, 92),
    Slot.SHOES: (58, 68, 38),
    Slot.ACCESSORY: (70, 40, 24),
}


def draw_board(outfit: dict[Slot, ItemView], photos: PhotoStore) -> bytes:
    """Return the outfit as a JPEG."""
    has_layers = Slot.JACKET in outfit or Slot.SWEATER in outfit
    board = Image.new("RGBA", SIZE, BACKDROP)
    for slot, place in (WITH_LAYERS if has_layers else WITHOUT_LAYERS).items():
        if slot not in outfit:
            continue
        item = outfit[slot]
        left, top, width = place
        size = SIZE[0] * width // 100
        photo = Image.open(io.BytesIO(photos.read(item.id, item.photo))).convert("RGBA")
        photo.thumbnail((size, size))
        layer = Image.new("RGBA", SIZE)
        layer.paste(
            photo,
            (
                SIZE[0] * left // 100 + (size - photo.width) // 2,
                SIZE[1] * top // 100 + (size - photo.height) // 2,
            ),
        )
        board.alpha_composite(layer)
    content = io.BytesIO()
    board.convert("RGB").save(content, "JPEG", quality=85)
    return content.getvalue()
