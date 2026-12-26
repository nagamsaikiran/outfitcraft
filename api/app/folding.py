"""Folds the picture of an item, the way clothes shops lay out an outfit.

Tops are folded in half lengthwise. Trousers are too, and then their legs go up
behind them. Only the picture is changed, so this costs no AI and no waiting.
"""

import numpy as np
from PIL import Image, ImageFilter

from app.models import Category

TOPS = {
    Category.SHIRT,
    Category.T_SHIRT,
    Category.SWEATER,
    Category.JACKET,
    Category.TRADITIONAL,
}
TROUSERS = {Category.TROUSERS, Category.JEANS}

# A little more than half stays, so that the buttons do too.
PAST_MIDDLE = 0.02
# Where the legs of trousers are folded, from the waist down.
KNEE = 0.6
# How far each leg sticks out behind, and how much it is turned.
LEGS = ((0.42, -7, 0.8), (0.2, -4, 0.88))


def fold(picture: Image.Image, category: Category | None) -> Image.Image:
    """Return the item as it lies in an outfit, without any space around it."""
    picture = picture.convert("RGBA")
    if picture.getchannel("A").getextrema()[0] == 255:
        # A photo that still has its background is no garment to fold.
        return picture
    item = _trim(picture)
    if category in TOPS:
        return _in_half(item)
    if category in TROUSERS:
        return _legs_up(_in_half(item))
    return item


def _in_half(item: Image.Image) -> Image.Image:
    # The sleeves can lie differently, so the middle is that of the cloth.
    cloth = np.asarray(item.getchannel("A"), dtype=float).sum(axis=0)
    middle = (cloth * np.arange(item.width)).sum() / cloth.sum()
    half = item.crop((0, 0, round(middle + item.width * PAST_MIDDLE), item.height))
    return _trim(_round_off(half))


def _legs_up(leg: Image.Image) -> Image.Image:
    knee = round(leg.height * KNEE)
    front = leg.crop((0, 0, leg.width, knee))
    behind = leg.crop((0, knee, leg.width, leg.height))
    behind = behind.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

    room = leg.width
    folded = Image.new("RGBA", (leg.width + 2 * room, knee + room))
    for share, turn, light in LEGS:
        lower = Image.new("RGBA", folded.size)
        left = room + round(leg.width * share)
        lower.paste(behind, (left, room + knee - behind.height))
        lower = lower.rotate(
            turn,
            Image.Resampling.BICUBIC,
            center=(room + leg.width / 2, room + knee),
        )
        folded.alpha_composite(_darken(lower, light))
    folded = _shade_under(folded, front, (room, room))
    folded.alpha_composite(_round_off(front), (room, room))
    return _trim(folded.crop((0, 0, folded.width, room + knee)))


def _shade_under(
    below: Image.Image, above: Image.Image, place: tuple[int, int]
) -> Image.Image:
    """Let the upper layer throw a soft shadow, but only on the cloth below."""
    shadow = Image.new("L", below.size)
    shadow.paste(above.getchannel("A").point(lambda a: a * 2 // 5), place)
    shadow = shadow.filter(ImageFilter.GaussianBlur(below.width / 60))
    dark = Image.composite(Image.new("RGB", below.size), below.convert("RGB"), shadow)
    dark.putalpha(below.getchannel("A"))
    return dark


def _round_off(cloth: Image.Image) -> Image.Image:
    """Darken the fold at the right a little, because cloth bends away there."""
    bend = max(2, cloth.width // 14)
    light = np.ones(cloth.width)
    light[-bend:] = 1 - 0.22 * np.linspace(0, 1, bend) ** 2
    pixels = np.asarray(cloth).astype(float)
    pixels[..., :3] *= light[None, :, None]
    return Image.fromarray(pixels.astype(np.uint8))


def _darken(cloth: Image.Image, light: float) -> Image.Image:
    red, green, blue, alpha = cloth.split()
    parts = [
        part.point(lambda level: round(level * light)) for part in (red, green, blue)
    ]
    return Image.merge("RGBA", (*parts, alpha))


def _trim(picture: Image.Image) -> Image.Image:
    box = picture.getchannel("A").point(lambda level: 255 * (level > 25)).getbbox()
    return picture.crop(box) if box else picture
