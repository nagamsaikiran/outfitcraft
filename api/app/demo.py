"""Writes the outfits for the public demo, using the same rules as the app.

The demo needs no server or account: the website reads the file this makes.
Run it again after changing the rules: uv run python -m app.demo
"""

import json
from datetime import date, timedelta
from pathlib import Path

from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.cutout import to_webp
from app.day_plans import OutfitView, Week, suggest_another
from app.folding import fold
from app.items import ItemView
from app.models import Base, Category, Item, Occasion, Preferences, Warmth
from app.outfits import look_of
from app.weather import Weather

WEB = Path(__file__).parents[2] / "web"
DEMO_FILE = WEB / "src" / "lib" / "demo-outfits.json"
PICTURES = WEB / "public" / "demo"

OWNER = "demo"
MONDAY = date(2027, 1, 4)
MAX_SUGGESTIONS = 4

WARM = Weather(low=20, high=25, rain=0, snow=0)
COOL = Weather(low=12, high=16, rain=0, snow=0)
COLD = Weather(low=2, high=7, rain=0, snow=0)
RAINY = Weather(low=10, high=13, rain=6, snow=0)
WEATHERS = {"warm": WARM, "cool": COOL, "cold": COLD, "rainy": RAINY}
WEEK = [COOL, RAINY, COOL, COLD, COLD, COOL, WARM]

CASUAL, OFFICE, FESTIVE = Occasion.CASUAL, Occasion.OFFICE, Occasion.FESTIVE
CLOTHES = [
    ("blue-shirt", "Blue shirt", Category.SHIRT, "light blue", [OFFICE]),
    ("white-shirt", "White shirt", Category.SHIRT, "white", [OFFICE, FESTIVE]),
    ("navy-shirt", "Navy checked shirt", Category.SHIRT, "navy", [CASUAL]),
    ("flannel-shirt", "Flannel shirt", Category.SHIRT, "gray", [CASUAL]),
    ("sweater", "Green sweater", Category.SWEATER, "green", [CASUAL, OFFICE]),
    ("jacket", "Black jacket", Category.JACKET, "black", [CASUAL, OFFICE, FESTIVE]),
    ("jeans", "Blue jeans", Category.JEANS, "blue", [CASUAL]),
    ("trousers", "Navy trousers", Category.TROUSERS, "navy", [CASUAL, OFFICE, FESTIVE]),
    ("sneakers", "Black sneakers", Category.SHOES, "black", [CASUAL, OFFICE, FESTIVE]),
]
WARMTHS = {"flannel-shirt": Warmth.MEDIUM, "sweater": Warmth.WARM}


class DemoWeek(Week):
    """A week in a fresh sample wardrobe, with weather that never changes."""

    def __init__(self, weather: list[Weather]) -> None:
        self.weather = weather
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        session = Session(engine)
        session.add(Preferences(owner_id=OWNER))
        session.add_all(
            Item(
                id=id,
                owner_id=OWNER,
                name=name,
                category=category,
                color=color,
                occasions=occasions,
                warmth=WARMTHS.get(id, Warmth.LIGHT),
                photo="redrawn",
                has_redrawn=True,
                photo_version=1,
                wears_since_wash=0,
                in_laundry=False,
            )
            for id, name, category, color, occasions in CLOTHES
        )
        session.flush()
        super().__init__(OWNER, MONDAY, session)

    def _load_forecast(self) -> dict[date, Weather]:
        return {MONDAY + timedelta(n): day for n, day in enumerate(self.weather)}


def _suggestions(occasion: Occasion, weather: Weather) -> list[OutfitView]:
    """Ask for another outfit until they start to repeat."""
    week = DemoWeek([weather] * 7)
    week.plans[MONDAY].occasion = occasion
    found: list[OutfitView] = []
    looks = set()
    outfit = week.save()[0]
    while len(found) < MAX_SUGGESTIONS:
        look = look_of(week.outfit(week.plans[MONDAY]))
        if look in looks:
            break
        looks.add(look)
        found.append(outfit)
        outfit = suggest_another(MONDAY, week)[0]
    return found


def _outfit(view: OutfitView) -> dict:
    outfit = view.model_dump(mode="json")
    for piece in outfit["pieces"]:
        # The clothes are listed once, so an outfit only names them.
        piece["item"] = piece["item"]["id"]
    return outfit


def _item(item: Item) -> dict:
    view = ItemView.model_validate(item).model_dump(mode="json")
    return view | {
        "photo_url": f"/demo/{item.id}.webp",
        "folded_url": f"/demo/{item.id}-folded.webp",
    }


def build() -> str:
    week = DemoWeek(WEEK)
    demo = {
        "items": [_item(item) for item in week.items],
        "suggestions": {
            occasion: {
                name: [_outfit(view) for view in _suggestions(occasion, weather)]
                for name, weather in WEATHERS.items()
            }
            for occasion in Occasion
        },
        "week": [_outfit(view) for view in week.save()],
    }
    return json.dumps(demo, indent=1) + "\n"


def fold_pictures() -> None:
    for id, _, category, *_ in CLOTHES:
        folded = fold(Image.open(PICTURES / f"{id}.webp"), category)
        (PICTURES / f"{id}-folded.webp").write_bytes(to_webp(folded))


if __name__ == "__main__":
    fold_pictures()
    DEMO_FILE.write_text(build(), encoding="utf-8", newline="\n")
