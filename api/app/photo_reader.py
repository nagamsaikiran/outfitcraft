"""Fills in what an item is from its photo.

Clef answers fixed questions with a probability for each allowed option, so it
cannot invent a type the app does not know. Unsure answers are left out.
"""

import base64
import io
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from PIL import Image

from app import cloudflare
from app.colors import PALETTE
from app.models import Category, Detail, Occasion, Part, Pattern, Warmth

MODEL = "@cf/cloudflare/clef-flash"
PHOTO_SIZE = 768
SURE = 0.5
# Colors are close to each other, so a good answer can still be split.
SURE_OF_COLOR = 0.35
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


DETAILS = {
    Detail.HOOD: "Does the {item} have a hood, worn up or lying behind the neck?",
    Detail.COLLAR: "Does the {item} have a folded shirt or polo collar?",
    Detail.BUTTONS: "Does the {item} have buttons down the front?",
    Detail.ZIP: "Does the {item} have a zip down the front?",
    Detail.CHEST_POCKET: "Does the {item} have a pocket on the chest?",
    Detail.FRONT_POCKETS: "Does the {item} have pockets at the front, near the waist?",
    Detail.DRAWSTRINGS: "Does the {item} have drawstrings hanging from the neck?",
    Detail.LOGO: "Is there a logo, a label, a picture or writing on the {item}?",
    Detail.LONG_SLEEVES: "Does the {item} have long sleeves, even if rolled up?",
    Detail.SHORT_SLEEVES: "Does the {item} have short sleeves?",
}
# Only these have details worth asking about.
TOPS = (
    Category.SHIRT,
    Category.T_SHIRT,
    Category.SWEATER,
    Category.JACKET,
    Category.TRADITIONAL,
    Category.DRESS,
)
TYPES_OF_PART = {
    Part.TOP: TOPS[:-1],
    Part.ONE_PIECE: (Category.DRESS, Category.SAREE),
    Part.BOTTOM: (
        Category.TROUSERS,
        Category.JEANS,
        Category.SHORTS,
        Category.SKIRT,
    ),
    Part.SHOES: (Category.SHOES, Category.BOOTS),
}


@dataclass(frozen=True)
class Subject:
    """What a photo is of. An unsure type stays empty."""

    category: Category | None
    is_worn: bool = False
    shows_shoes: bool = False
    is_screenshot: bool = False


@dataclass(frozen=True)
class Description:
    occasions: list[Occasion]
    warmth: Warmth
    # Empty when unsure.
    pattern: Pattern | None
    color: str | None
    details: list[Detail]


def find_subject(photo: Image.Image) -> Subject:
    answers = _ask(
        photo,
        {
            "type": _choice("What is the main item in the photo?", TYPES),
            "worn": _yes_or_no("Is a person wearing the clothes in the photo?"),
            "shoes": _yes_or_no("Are the shoes that the person wears visible?"),
            "screenshot": _yes_or_no(
                "Is this a screenshot, with a clock, buttons or messages on top?"
            ),
        },
    )
    category = answers["type"]
    return Subject(
        category=None if category in (None, OTHER) else Category(category),
        is_worn=answers["worn"],
        shows_shoes=answers["worn"] and answers["shoes"],
        is_screenshot=answers["screenshot"],
    )


def find_type(photo: Image.Image, part: Part) -> Category | None:
    options = {category: TYPES[category] for category in TYPES_OF_PART[part]}
    answers = _ask(
        photo, {"type": _choice("Which piece of clothing is this?", options)}
    )
    return answers["type"] and Category(answers["type"])


def describe(photo: Image.Image, category: Category) -> Description:
    item = _name(category)
    details = {
        detail: _yes_or_no(question.format(item=item))
        for detail, question in DETAILS.items()
        if category in TOPS
    }
    answers = _ask(
        photo,
        {
            "warmth": _choice(f"How warm is the {item} to wear?", WARMTHS),
            "pattern": _choice(f"What pattern does the {item} have?", PATTERNS),
            "color": _choice(
                f"What is the main color of the {item}? For checks or stripes, "
                "choose the color that stands out most.",
                COLORS,
            ),
            **{
                occasion: _yes_or_no(question)
                for occasion, question in OCCASIONS.items()
            },
            **details,
        },
        at_least={"warmth": 0, "color": SURE_OF_COLOR},
    )
    return Description(
        occasions=[occasion for occasion in OCCASIONS if answers[occasion]],
        warmth=Warmth(answers["warmth"]),
        pattern=answers["pattern"] and Pattern(answers["pattern"]),
        color=answers["color"],
        details=[detail for detail in details if answers[detail]],
    )


def _name(category: Category) -> str:
    return "garment" if category == Category.TRADITIONAL else category


def _ask(
    photo: Image.Image,
    questions: dict[str, dict],
    at_least: Mapping[str, float] = MappingProxyType({}),
) -> dict[str, Any]:
    """Return True, False or a choice for each question.

    Unsure choices are None. Some may be less sure than others.
    """
    result = cloudflare.run(
        MODEL,
        timeout=TIMEOUT_SECONDS,
        json={
            "model": "clef-flash",
            "state": "A photo of one item from someone's wardrobe.",
            "images": [_to_data_url(photo)],
            "questions": questions,
        },
    )
    try:
        answers = result["answers"]
        return {
            name: answers[name]["noul"] >= SURE
            if question["type"] == "noul"
            else _pick(answers[name], question["criteria"], at_least.get(name, SURE))
            for name, question in questions.items()
        }
    except (KeyError, TypeError, ValueError) as error:
        raise cloudflare.ModelUnavailable from error


def _yes_or_no(question: str) -> dict:
    return {"type": "noul", "instructions": question}


def _choice(question: str, options: dict[str, str]) -> dict:
    return {"type": "choice", "instructions": question, "criteria": options}


def _pick(answer: dict, options: dict[str, str], sure: float) -> str | None:
    if answer["choice"] not in options:
        raise ValueError("This was not one of the options.")
    return answer["choice"] if answer["confidence"] >= sure else None


def _to_data_url(photo: Image.Image) -> str:
    small = photo.convert("RGB")
    small.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
    output = io.BytesIO()
    small.save(output, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()
