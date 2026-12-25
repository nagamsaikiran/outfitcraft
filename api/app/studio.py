"""Redraws a photo of clothing the way a shop would show it.

Uses FLUX.2 [klein] 4B, an open model under the Apache 2.0 license.
"""

import base64
import io

import numpy as np
from PIL import Image

from app import cloudflare
from app.cutout import UnreadablePhoto, open_photo
from app.models import Category

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
# The service takes photos smaller than 512 x 512.
INPUT_SIZE = 496
OUTPUT_SIZE = 1024
GAMMA = 2.2

# The model has to be told what it is looking at, or it may draw something else.
SUBJECTS = {
    Category.SHIRT: "button-up shirt, laid flat with the sleeves at its sides",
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


def prompt_for(category: str) -> str:
    # It also draws any detail that is named here, so this names none.
    return (
        "Turn this photo into an online shop product photo of the same "
        f"{SUBJECTS[category]}. Keep the item itself unchanged, with the same color, "
        "shape and details, and add nothing to it. Show all of it straight from the "
        "front, neatly pressed without wrinkles, on a plain white background, "
        "without a hanger or anything else in the picture. Soft even studio light."
    )


def redraw(photo: Image.Image, category: str) -> Image.Image:
    """Return a new picture of the clothing in the photo."""
    small = photo.convert("RGB")
    small.thumbnail((INPUT_SIZE, INPUT_SIZE))
    content = io.BytesIO()
    small.save(content, "JPEG", quality=95)
    result = cloudflare.run(
        MODEL,
        data={
            "prompt": prompt_for(category),
            "width": OUTPUT_SIZE,
            "height": OUTPUT_SIZE,
        },
        files={"input_image_0": ("photo.jpg", content.getvalue(), "image/jpeg")},
    )
    try:
        return open_photo(base64.b64decode(result["image"]))
    except (UnreadablePhoto, KeyError, TypeError, ValueError) as error:
        raise cloudflare.ModelUnavailable from error


def match_color(picture: Image.Image, real: Image.Image, color: str) -> Image.Image:
    """Shift a redrawn picture back to the color of the real clothing.

    White is left alone, because white clothes look gray in most photos.
    """
    if color == "white":
        return picture
    gains = np.clip(_typical_light(real) / _typical_light(picture), 0.1, 2)
    if color in ("black", "gray", "navy"):
        # These only get darker or lighter. A tint would show on their light parts.
        gains = np.full(3, np.median(gains))
    levels = np.arange(256)
    corrected = [
        np.clip(levels * gain ** (1 / GAMMA), 0, 255).astype(np.uint8).tolist()
        for gain in gains
    ]
    return picture.point([*corrected[0], *corrected[1], *corrected[2], *levels])


def _typical_light(cutout: Image.Image) -> np.ndarray:
    pixels = np.asarray(cutout.resize((96, 96))).reshape(-1, 4)
    visible = pixels[pixels[:, 3] > 200][:, :3]
    if not len(visible):
        return np.ones(3)
    return np.maximum(np.median(visible, axis=0), 8) ** GAMMA
