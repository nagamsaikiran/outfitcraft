"""Draws a whole outfit as one picture, for emails and notifications."""

import io

from PIL import Image, ImageFilter

from app.folding import fold
from app.items import ItemView
from app.outfits import Slot
from app.photos import PhotoStore

SIZE = 900
BACKDROP = "#ececeb"
SHADOW = "#282218"
SHADOW_STRENGTH = 0.3

# The space for each piece: left, top, width and height in percent, drawn in this
# order. The website lays its outfits out in the same way, in
# web/src/components/outfit-board.tsx.
Space = tuple[int, int, int, int]
SEPARATES: dict[Slot, Space] = {
    Slot.TOP: (4, 8, 47, 83),
    Slot.BOTTOM: (57, 12, 38, 58),
    Slot.ACCESSORY: (79, 13, 17, 17),
    Slot.SHOES: (57, 60, 35, 31),
}
WITH_LAYERS: dict[Slot, Space] = {
    Slot.JACKET: (-3, 6, 41, 74),
    Slot.SWEATER: (6, 11, 41, 72),
    Slot.TOP: (17, 17, 41, 74),
    Slot.BOTTOM: (62, 12, 36, 58),
    Slot.ACCESSORY: (81, 13, 16, 16),
    Slot.SHOES: (62, 61, 34, 30),
}
WITH_DRESS: dict[Slot, Space] = {
    Slot.JACKET: (50, 7, 45, 70),
    Slot.SWEATER: (44, 12, 42, 64),
    Slot.DRESS: (3, 7, 52, 85),
    Slot.ACCESSORY: (60, 38, 17, 17),
    Slot.SHOES: (59, 60, 35, 31),
}
# Where a piece lies in its space if it is smaller, from 0 (left or top) to 1.
LYING = {
    Slot.JACKET: (1, 0),
    Slot.SWEATER: (1, 0),
    Slot.TOP: (1, 0),
    Slot.DRESS: (0.5, 0),
    Slot.BOTTOM: (0, 0),
    Slot.ACCESSORY: (0.5, 0.5),
    Slot.SHOES: (0, 1),
}


def draw_board(outfit: dict[Slot, ItemView], photos: PhotoStore) -> bytes:
    """Return the outfit as a JPEG."""
    board = Image.new("RGB", (SIZE, SIZE), BACKDROP)
    for slot, space in _spaces(outfit).items():
        if slot not in outfit:
            continue
        item = outfit[slot]
        photo = Image.open(io.BytesIO(photos.read(item.id, item.photo)))
        _lay(board, fold(photo, item.category), space, LYING[slot])
    content = io.BytesIO()
    board.save(content, "JPEG", quality=85)
    return content.getvalue()


def _spaces(outfit: dict[Slot, ItemView]) -> dict[Slot, Space]:
    if Slot.DRESS in outfit:
        return WITH_DRESS
    has_layers = Slot.JACKET in outfit or Slot.SWEATER in outfit
    return WITH_LAYERS if has_layers else SEPARATES


def _lay(
    board: Image.Image, piece: Image.Image, space: Space, lying: tuple[float, float]
) -> None:
    left, top, width, height = (SIZE * part // 100 for part in space)
    scale = min(width / piece.width, height / piece.height)
    piece = piece.resize((round(piece.width * scale), round(piece.height * scale)))
    place = (
        left + round((width - piece.width) * lying[0]),
        top + round((height - piece.height) * lying[1]),
    )
    shadow = Image.new("L", board.size)
    lower = (place[0], place[1] + SIZE // 100)
    shadow.paste(piece.getchannel("A").point(lambda a: a * SHADOW_STRENGTH), lower)
    shadow = shadow.filter(ImageFilter.GaussianBlur(SIZE / 90))
    board.paste(SHADOW, mask=shadow)
    board.paste(piece, place, piece)
