"""Fills in what an item is from its photo.

Clef answers fixed questions with a probability for each allowed option, so it
cannot invent a type the app does not know. Unsure answers are left out.
"""

import base64
import io
from dataclasses import dataclass, field

from PIL import Image

from app import cloudflare
from app.colors import PALETTE
from app.models import Category, Occasion, Pattern, Warmth

MODEL = "@cf/cloudflare/clef-flash"
PHOTO_SIZE = 768
SURE = 0.5
TIMEOUT_SECONDS = 20

OTHER = "other"
TYPES = {
    Category.SHIRT: "Shirt or blouse with a collar and buttons down the front",
    Category.T_SHIRT: "T-shirt, polo or other light top without a full button front",
    Category.SWEATER: "Sweater, sweatshirt, hoodie, fleece or cardigan",
    Category.JACKET: "Jacket, coat, blazer or other outer layer",
    Category.TRADITIONAL: "Traditional top such as a kurta or sherwani",
    Category.DRESS: "Dress, gown or jumpsuit: top and lower half in one piece",
    Category.SAREE: "Saree, folded or draped",
    Category.TROUSERS: "Trousers, chinos or joggers that are not denim",
    Category.JEANS: "Denim jeans",
    Category.SHORTS: "Shorts that end above or at the knee",
    Category.SKIRT: "Skirt, without a top attached",
    Category.SHOES: "Shoes, sneakers or sandals",
    Category.BOOTS: "Boots that cover the ankle",
    Category.ACCESSORY: "Belt, watch, jewelry, tie, scarf, hat or bag",
    OTHER: "Not clothing, or none of these",
}
OCCASIONS = {
    Occasion.CASUAL: "Does this suit relaxed everyday wear?",
    Occasion.OFFICE: "Does this suit a business casual office?",
    Occasion.FESTIVE: "Is this dressy enough for a wedding or festival?",
}
WARMTHS = {
    Warmth.LIGHT: "Thin, for warm days",
    Warmth.MEDIUM: "Mid-weight, for mild days",
    Warmth.WARM: "Thick, padded or knitted, for cold days",
}
PATTERNS = {
    Pattern.PLAIN: "One color, apart from a small logo",
    Pattern.STRIPED: "Stripes",
    Pattern.CHECKED: "Checks, plaid or tartan",
    Pattern.FLORAL: "Flowers or leaves",
    Pattern.PRINTED: "A printed picture, text or another pattern",
}
COLORS = {color: f"Mostly {color}" for color in PALETTE}


@dataclass(frozen=True)
class PhotoDetails:
    """What the photo shows. Anything unsure stays empty."""

    category: Category | None = None
    occasions: list[Occasion] = field(default_factory=list)
    warmth: Warmth = Warmth.LIGHT
    pattern: Pattern = Pattern.PLAIN
    color: str | None = None


def read_details(photo: Image.Image) -> PhotoDetails:
    result = cloudflare.run(
        MODEL,
        timeout=TIMEOUT_SECONDS,
        json={
            "model": "clef-flash",
            "state": "A photo of one item from someone's wardrobe.",
            "images": [_to_data_url(photo)],
            "questions": {
                "type": _choice("What is the main item in the photo?", TYPES),
                "warmth": _choice("How warm is it to wear?", WARMTHS),
                "pattern": _choice("What pattern does the fabric have?", PATTERNS),
                "color": _choice("What is the main color of the item?", COLORS),
                **{
                    occasion: {"type": "noul", "instructions": question}
                    for occasion, question in OCCASIONS.items()
                },
            },
        },
    )
    try:
        answers = result["answers"]
        category = _sure(answers["type"])
        if category in (None, OTHER):
            return PhotoDetails()
        return PhotoDetails(
            category=Category(category),
            occasions=[o for o in OCCASIONS if answers[o]["noul"] >= SURE],
            warmth=Warmth(answers["warmth"]["choice"]),
            pattern=Pattern(_sure(answers["pattern"]) or Pattern.PLAIN),
            color=_sure(answers["color"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise cloudflare.ModelUnavailable from error


def _choice(question: str, options: dict[str, str]) -> dict:
    return {"type": "choice", "instructions": question, "criteria": options}


def _sure(answer: dict) -> str | None:
    return answer["choice"] if answer["confidence"] >= SURE else None


def _to_data_url(photo: Image.Image) -> str:
    small = photo.convert("RGB")
    small.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
    output = io.BytesIO()
    small.save(output, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()
