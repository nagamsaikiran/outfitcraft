"""Draws a person in other clothes, with FLUX.2 klein on Workers AI.

This is the only file that knows which model does it. To use another service,
keep `dress` and change what is inside.
"""

import base64
import io
from collections.abc import Mapping, Sequence

from PIL import Image

from app import cloudflare
from app.cutout import UnreadablePhoto, open_photo
from app.outfits import Slot

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
# Four pictures fit in a request, each smaller than 512 x 512 pixels.
INPUT_SIZE = 511
# As wide as the widest box on the website, so that only the sides are cut off
# where it is narrower. The model works in blocks of 16 pixels.
OUTPUT_SIZE = (1152, 896)

# Every garment picture shows a part of the body, from top to bottom.
GROUPS: Sequence[Mapping[Slot, str]] = (
    {
        Slot.TOP: "top",
        Slot.DRESS: "dress",
        Slot.SWEATER: "sweater, over the top",
        Slot.JACKET: "jacket, open, as the outer layer",
    },
    {Slot.BOTTOM: "lower garment"},
    {Slot.SHOES: "shoes", Slot.ACCESSORY: "accessory"},
)


def dress(
    person: Image.Image, clothes: Mapping[Slot, tuple[str, Image.Image]]
) -> Image.Image:
    """Return the person in these clothes, each given with its name."""
    pictures, lines = [person], []
    for group in GROUPS:
        worn = {slot: clothes[slot] for slot in group if slot in clothes}
        if worn:
            pictures.append(_side_by_side([picture for _, picture in worn.values()]))
            lines += [
                f"the {name} from image {len(pictures)} as the {group[slot]}"
                for slot, (name, _) in worn.items()
            ]
    result = cloudflare.run(
        MODEL,
        data={
            "prompt": prompt_for(lines),
            "width": OUTPUT_SIZE[0],
            "height": OUTPUT_SIZE[1],
        },
        files={
            f"input_image_{number}": ("photo.jpg", _to_jpeg(picture), "image/jpeg")
            for number, picture in enumerate(pictures)
        },
    )
    try:
        return open_photo(base64.b64decode(result["image"]))
    except (UnreadablePhoto, KeyError, TypeError, ValueError) as error:
        raise cloudflare.ModelUnavailable from error


def prompt_for(lines: Sequence[str]) -> str:
    return (
        "Change the clothes of the person in image 1. The person now wears "
        f"{', '.join(lines)}. Copy the color, pattern and details of each piece "
        "exactly, and let it fit naturally. Keep the same face, hair, skin, body "
        "shape and pose as in image 1. Make the picture wide: show the whole person "
        "from head to shoes in the middle, with a little space above and below, "
        "and continue the same background on both sides. Realistic photo."
    )


def _side_by_side(pictures: Sequence[Image.Image]) -> Image.Image:
    size = INPUT_SIZE // (1 if len(pictures) == 1 else 2)
    board = Image.new("RGB", (INPUT_SIZE, INPUT_SIZE), "white")
    for place, picture in enumerate(pictures):
        small = picture.convert("RGBA").resize((size, size))
        board.paste(small, (place % 2 * size, place // 2 * size), small)
    return board


def _to_jpeg(picture: Image.Image) -> bytes:
    small = picture.convert("RGB")
    small.thumbnail((INPUT_SIZE, INPUT_SIZE))
    content = io.BytesIO()
    small.save(content, "JPEG", quality=95)
    return content.getvalue()
