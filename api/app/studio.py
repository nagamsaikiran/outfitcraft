"""Redraws a photo of clothing the way a shop would show it.

Uses FLUX.2 [klein] 4B, an open model under the Apache 2.0 license.
"""

import base64
import io
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from PIL import Image

from app import cloudflare
from app.cutout import UnreadablePhoto, open_photo
from app.models import Category, Detail, Pattern
from app.photo_reader import describe

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
# The service takes photos smaller than 512 x 512.
INPUT_SIZE = 496
OUTPUT_SIZE = 1024
MOST_ATTEMPTS = 2
GAMMA = 2.2

# The model has to be told what it is looking at, or it may draw something else.
SUBJECTS = {
    Category.SHIRT: "shirt, laid flat with the sleeves at its sides",
    Category.T_SHIRT: "T-shirt, laid flat",
    Category.SWEATER: "sweater, laid flat with the sleeves at its sides",
    Category.JACKET: "jacket, laid flat with the sleeves at its sides",
    Category.TRADITIONAL: "traditional Indian garment, laid flat",
    Category.DRESS: "dress, laid flat",
    Category.SAREE: "saree, neatly folded",
    Category.TROUSERS: "pair of trousers, laid flat",
    Category.JEANS: "pair of jeans, laid flat",
    Category.SHORTS: "pair of shorts, laid flat",
    Category.SKIRT: "skirt, laid flat",
    Category.SHOES: "pair of shoes, standing side by side",
    Category.BOOTS: "pair of boots, standing side by side",
    Category.ACCESSORY: "accessory",
}


# How each detail is described. Buttons come first, as they set the kind of shirt.
DETAIL_WORDS = {
    Detail.BUTTONS: "buttons down the front",
    Detail.ZIP: "a zip down the front",
    Detail.HOOD: "a hood at the neck",
    Detail.DRAWSTRINGS: "drawstrings hanging from the neck",
    Detail.COLLAR: "a folded collar",
    Detail.CHEST_POCKET: "the same chest pockets",
    Detail.FRONT_POCKETS: "the same front pockets",
    Detail.LOGO: "the same print",
    Detail.LONG_SLEEVES: "long sleeves",
    Detail.SHORT_SLEEVES: "short sleeves",
}


@dataclass(frozen=True)
class Look:
    """What the clothing looks like, as far as it is known."""

    category: Category
    color: str
    pattern: Pattern
    details: Sequence[Detail] = ()
    # An arm or hair may cover a part of clothes that someone is wearing.
    is_worn: bool = False


def prompt_for(look: Look) -> str:
    # The model draws whatever is named here, so this only names what is there.
    pattern = "" if look.pattern == Pattern.PLAIN else f"{look.pattern} "
    item = f"{look.color} {pattern}{SUBJECTS[look.category]}"
    parts = [words for detail, words in DETAIL_WORDS.items() if detail in look.details]
    details = f" It has {', '.join(parts)}." if parts else ""
    if look.is_worn:
        details += " Where a part of it is missing in the photo, continue the fabric."
    return (
        "Turn this photo into an online shop product photo of the same "
        f"{item}.{details} Keep the item itself unchanged, with the same color, "
        "shape and details, and add nothing to it. Show all of it straight from the "
        "front, neatly pressed without wrinkles, on a plain white background, "
        "without a person, a hanger or anything else in the picture. "
        "Soft even studio light."
    )


def redraw(photo: Image.Image, look: Look) -> Image.Image:
    """Return a new picture of the clothing in the photo.

    The model can lose a part or make one up. The picture is compared with what
    is known about the clothing, and drawn once more if it does not match.
    """
    best, fewest = None, None
    for _ in range(MOST_ATTEMPTS):
        try:
            picture = _draw(photo, prompt_for(look))
        except cloudflare.ModelUnavailable:
            if best is None:
                raise
            break
        mistakes = _count_mistakes(picture, look)
        if fewest is None or mistakes < fewest:
            best, fewest = picture, mistakes
        if mistakes == 0:
            break
    return best


def _count_mistakes(picture: Image.Image, look: Look) -> int:
    if not look.details:
        return 0
    try:
        drawn = describe(picture, look.category).details
    except cloudflare.ModelUnavailable:
        return 0
    return len(set(drawn) ^ set(look.details))


def _draw(photo: Image.Image, prompt: str) -> Image.Image:
    small = photo.convert("RGB")
    small.thumbnail((INPUT_SIZE, INPUT_SIZE))
    content = io.BytesIO()
    small.save(content, "JPEG", quality=95)
    result = cloudflare.run(
        MODEL,
        data={"prompt": prompt, "width": OUTPUT_SIZE, "height": OUTPUT_SIZE},
        files={"input_image_0": ("photo.jpg", content.getvalue(), "image/jpeg")},
    )
    try:
        return open_photo(base64.b64decode(result["image"]))
    except (UnreadablePhoto, KeyError, TypeError, ValueError) as error:
        raise cloudflare.ModelUnavailable from error


def match_color(picture: Image.Image, real: Image.Image, look: Look) -> Image.Image:
    """Shift a redrawn picture back to the color of the real clothing.

    White is left alone, because white clothes look gray in most photos.
    """
    if look.color == "white":
        return picture
    gains = np.clip(_typical_light(real, look) / _typical_light(picture, look), 0.1, 2)
    if look.color in ("black", "gray", "navy"):
        # These only get darker or lighter. A tint would show on their light parts.
        gains = np.full(3, np.median(gains))
    levels = np.arange(256)
    corrected = [
        np.clip(levels * gain ** (1 / GAMMA), 0, 255).astype(np.uint8).tolist()
        for gain in gains
    ]
    return picture.point([*corrected[0], *corrected[1], *corrected[2], *levels])


def _typical_light(cutout: Image.Image, look: Look) -> np.ndarray:
    pixels = np.asarray(cutout.resize((96, 96))).reshape(-1, 4)
    visible = pixels[pixels[:, 3] > 200][:, :3]
    if not len(visible):
        return np.ones(3)
    if look.pattern == Pattern.PLAIN:
        # The middle value leaves out shadows and buttons.
        return np.maximum(np.median(visible, axis=0), 8) ** GAMMA
    # In a pattern, the middle value can be any of its colors.
    return np.maximum((visible / 1.0) ** GAMMA, 8**GAMMA).mean(axis=0)
