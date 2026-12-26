"""Chooses what to wear. Plain rules, so every choice can be explained."""

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from itertools import product

from app.models import Category, Fit, Item, Occasion, Warmth
from app.weather import Weather


class Slot(StrEnum):
    DRESS = "dress"
    TOP = "top"
    SWEATER = "sweater"
    JACKET = "jacket"
    BOTTOM = "bottom"
    SHOES = "shoes"
    ACCESSORY = "accessory"


SLOTS = {
    Category.SHIRT: Slot.TOP,
    Category.T_SHIRT: Slot.TOP,
    Category.TRADITIONAL: Slot.TOP,
    Category.SWEATER: Slot.SWEATER,
    Category.JACKET: Slot.JACKET,
    Category.DRESS: Slot.DRESS,
    Category.SAREE: Slot.DRESS,
    Category.TROUSERS: Slot.BOTTOM,
    Category.JEANS: Slot.BOTTOM,
    Category.SHORTS: Slot.BOTTOM,
    Category.SKIRT: Slot.BOTTOM,
    Category.SHOES: Slot.SHOES,
    Category.BOOTS: Slot.SHOES,
    Category.ACCESSORY: Slot.ACCESSORY,
}

# A look is either a dress, or a top with a bottom.
LOOK_SLOTS = (Slot.DRESS, Slot.TOP, Slot.BOTTOM)

NEUTRALS = {"black", "gray", "white", "beige", "brown", "navy"}
WARMTH_LEVELS = {Warmth.LIGHT: 0, Warmth.MEDIUM: 1, Warmth.WARM: 2}

# Felt temperatures in °C.
SWEATER_BELOW = 10
JACKET_BELOW = 16
CARRY_JACKET_ABOVE = 18
SHORTS_ABOVE = 22
MILD_DAY = Weather(low=20, high=22, rain=0, snow=0)

RESTED_AFTER_DAYS = 6

# Larger than any other difference in score, so these are last resorts.
UNSUITABLE_PENALTY = 50
DIRTY_PENALTY = 20
RESERVED_PENALTY = 10


@dataclass(frozen=True)
class Day:
    date: date
    occasion: Occasion
    weather: Weather | None = None
    # False when only the looks matter.
    for_weather: bool = True
    # True when the owner chose the jacket as part of the look.
    jacket_in_look: bool = False
    folds_sleeves: bool = False
    # Looks that should not be suggested, by the ids of their clothes.
    blocked: frozenset[tuple[str, ...]] = frozenset()
    last_worn: dict[str, date] = field(default_factory=dict)
    # Items that need washing before this day, and whether there is time for it.
    dirty: frozenset[str] = frozenset()
    can_wash: bool = False
    # Items the owner has already chosen for a later day.
    reserved: frozenset[str] = frozenset()

    @property
    def conditions(self) -> Weather:
        """The weather to dress for."""
        return (self.weather if self.for_weather else None) or MILD_DAY


Outfit = dict[Slot, Item]


def slot_of(item: Item) -> Slot | None:
    return SLOTS.get(item.category)


def can_wear(item: Item, day: Day) -> bool:
    """Tell whether an item fits, and is clean or can be washed in time."""
    return item.fit == Fit.GOOD and (day.can_wash or item.id not in day.dirty)


def by_slot(items: Iterable[Item]) -> Outfit:
    return {slot: item for item in items if (slot := slot_of(item))}


def look_of(outfit: Outfit) -> tuple[str, ...] | None:
    """Two outfits look the same when the dress, or top and bottom, are the same."""
    slots = [slot for slot in LOOK_SLOTS if slot in outfit]
    if slots in ([Slot.DRESS], [Slot.TOP, Slot.BOTTOM]):
        return tuple(outfit[slot].id for slot in slots)
    return None


def suggest(items: Sequence[Item], day: Day) -> Outfit:
    """Return the best outfit. Slots without a match are left out."""
    dresses = [by_slot([dress]) for dress in _candidates(items, Slot.DRESS, day)]
    pairs = [
        by_slot(pair)
        for pair in product(
            _candidates(items, Slot.TOP, day), _candidates(items, Slot.BOTTOM, day)
        )
    ]
    looks = dresses + pairs
    looks = [look for look in looks if look_of(look) not in day.blocked] or looks
    if not looks:
        return {}

    outfit = max(looks, key=lambda look: _look_score(look, day))
    for slot in _extra_slots(day.conditions):
        if choices := rank(items, slot, outfit, day):
            outfit[slot] = choices[0]
    return outfit


def add_weather_jacket(outfit: Outfit, items: Sequence[Item], day: Day) -> Outfit:
    """Complete a chosen look with a jacket for outside, if the day needs one."""
    if needs_jacket(day.conditions):
        if choices := rank(items, Slot.JACKET, outfit, day):
            return outfit | {Slot.JACKET: choices[0]}
    return outfit


def swap(outfit: Outfit, item: Item, items: Sequence[Item], day: Day) -> Outfit:
    """Put an item into an outfit. A dress and separates replace each other."""
    slot = slot_of(item)
    changed = outfit | {slot: item}
    if slot == Slot.DRESS:
        changed.pop(Slot.TOP, None)
        changed.pop(Slot.BOTTOM, None)
    elif slot in LOOK_SLOTS and changed.pop(Slot.DRESS, None):
        other = Slot.BOTTOM if slot == Slot.TOP else Slot.TOP
        if choices := rank(items, other, changed, day):
            changed[other] = choices[0]
    return changed


def alternatives(
    items: Sequence[Item], slot: Slot, outfit: Outfit, day: Day
) -> list[Item]:
    """List what else could take this place, best match first."""
    choices = rank(items, slot, outfit, day)
    if slot == Slot.TOP:
        choices += rank(items, Slot.DRESS, outfit, day)
    elif slot == Slot.DRESS and _candidates(items, Slot.BOTTOM, day):
        choices += rank(items, Slot.TOP, outfit, day)
    return [item for item in choices if item is not outfit.get(slot)]


def rank(items: Sequence[Item], slot: Slot, outfit: Outfit, day: Day) -> list[Item]:
    """Order the clothes for one slot by how well they fit the rest."""
    others = [item for other, item in outfit.items() if other != slot]

    def score(item: Item) -> float:
        colors = sum(_color_score(item, other) for other in others)
        return _item_score(item, day) + colors + _variety([item], day)

    return sorted(_candidates(items, slot, day), key=score, reverse=True)


def _extra_slots(weather: Weather) -> list[Slot]:
    slots = [Slot.SHOES, Slot.ACCESSORY]
    if weather.low < SWEATER_BELOW:
        slots.append(Slot.SWEATER)
    if needs_jacket(weather):
        slots.append(Slot.JACKET)
    return slots


def _candidates(items: Sequence[Item], slot: Slot, day: Day) -> list[Item]:
    wearable = [i for i in items if slot_of(i) == slot and can_wear(i, day)]
    if day.occasion == Occasion.OFFICE or day.conditions.high < SHORTS_ABOVE:
        wearable = [i for i in wearable if i.category != Category.SHORTS]
    suitable = [i for i in wearable if day.occasion in i.occasions]
    if slot == Slot.ACCESSORY:
        return suitable
    if slot == Slot.SHOES and day.conditions.is_snowy:
        suitable = [i for i in wearable if i.category == Category.BOOTS] or suitable
    return suitable or wearable


def _look_score(look: Outfit, day: Day) -> float:
    pieces = list(look.values())
    # A dress counts twice, so that it compares with a top and a bottom.
    top, bottom = pieces if len(pieces) == 2 else pieces * 2
    colors = 1 if top is bottom else _color_score(top, bottom)
    unsuitable = any(day.occasion not in item.occasions for item in pieces)
    return (
        _item_score(top, day)
        + _item_score(bottom, day)
        + (2 if day.for_weather else 4) * colors
        + _variety(pieces, day)
        - UNSUITABLE_PENALTY * unsuitable
    )


def _item_score(item: Item, day: Day) -> float:
    weather = day.conditions
    wanted = 2 if weather.low < 5 else 1 if weather.low < 14 else 0
    score = -abs(WARMTH_LEVELS[item.warmth] - wanted) if day.for_weather else 0

    if item.category == Category.BOOTS and not weather.is_snowy:
        score += 1 if weather.is_wet else -2

    worn = day.last_worn.get(item.id)
    if worn and slot_of(item) in (*LOOK_SLOTS, Slot.SWEATER):
        days_apart = abs((day.date - worn).days)
        score -= 4 * max(0, 1 - days_apart / RESTED_AFTER_DAYS)
    if item.id in day.dirty:
        score -= DIRTY_PENALTY
    if item.id in day.reserved:
        score -= RESERVED_PENALTY
    return score


def _color_score(one: Item, other: Item) -> float:
    if one.color == other.color:
        return -1
    colors = {one.color, other.color}
    if colors & NEUTRALS or Category.JEANS in (one.category, other.category):
        return 1
    return -2


def _variety(items: Iterable[Item], day: Day) -> float:
    """A small push, fixed for each day, so equal choices take turns."""
    key = day.date.isoformat() + "".join(item.id for item in items)
    return hashlib.sha256(key.encode()).digest()[0] / 256


def for_outside(slot: Slot, day: Day) -> bool:
    """A jacket for the weather is only worn until its owner is inside."""
    return slot == Slot.JACKET and not day.jacket_in_look


def carries_jacket(outfit: Outfit, day: Day) -> bool:
    is_mild = day.conditions.high >= CARRY_JACKET_ABOVE
    return Slot.JACKET in outfit and for_outside(Slot.JACKET, day) and is_mild


def needs_jacket(weather: Weather) -> bool:
    return weather.low < JACKET_BELOW or weather.is_wet or weather.is_snowy


def reasons(outfit: Outfit, items: Sequence[Item], day: Day) -> list[str]:
    """Say why this outfit was chosen, and where the wardrobe fell short."""
    weather = day.conditions
    notes = []

    unsuitable = [
        slot
        for slot, item in outfit.items()
        if day.occasion not in item.occasions
        and slot in (*LOOK_SLOTS, Slot.SHOES)
        and item.category != Category.BOOTS
    ]
    if unsuitable:
        clean = "" if day.can_wash else "clean "
        notes.append(
            f"You have no {clean}{day.occasion} {' or '.join(unsuitable)}, "
            "so this is the closest match."
        )
    if look_of(outfit) in day.blocked:
        notes.append("You have worn or skipped every other clean combination lately.")

    if not day.for_weather:
        notes.append("This is chosen for its looks, not for the weather.")
    elif day.weather is None or day.jacket_in_look:
        pass
    elif Slot.JACKET in outfit and weather.low >= JACKET_BELOW:
        notes.append("It is mild but wet, so take the jacket for the rain.")
    elif carries_jacket(outfit, day):
        notes.append("It warms up later, so carry the jacket when you don't need it.")
    elif weather.low < SWEATER_BELOW and Slot.SWEATER in outfit:
        notes.append("It stays cold, so there is a sweater under the outer layer.")
    elif Slot.JACKET in outfit:
        notes.append("It is cool enough for a jacket all day.")
    has_jacket = Slot.JACKET in outfit or _candidates(items, Slot.JACKET, day)
    if weather.low < JACKET_BELOW and not has_jacket:
        notes.append("A jacket would help, but you have no clean one in your wardrobe.")

    main = [outfit[slot] for slot in (*LOOK_SLOTS, Slot.SHOES) if slot in outfit]
    if len(main) > 1 and _color_score(*main[:2]) > 0:
        one, other = main[:2]
        notes.append(f"{one.color.capitalize()} goes well with {other.color}.")
    return notes


def styling(outfit: Outfit, day: Day) -> list[str]:
    """Say how to wear the outfit."""
    weather = day.conditions
    main = outfit.get(Slot.DRESS) or outfit[Slot.TOP]
    tips = []

    if main.category == Category.SHIRT:
        if day.occasion == Occasion.OFFICE:
            tips.append("Tuck the shirt in and match your belt to your shoes.")
        else:
            tips.append("Leave the shirt untucked with the top button open.")
            if day.folds_sleeves and weather.high >= CARRY_JACKET_ABOVE:
                tips.append(
                    "If the sleeves are long, fold them twice, to just below the elbow."
                )
        if Slot.SWEATER in outfit:
            tips.append("Keep the shirt collar inside the neck of the sweater.")
    elif main.category == Category.T_SHIRT:
        tips.append("Leave the T-shirt untucked.")
    elif main.category == Category.SAREE:
        tips.append("Pin the pleats at the waist and the pallu at the shoulder.")
    elif main.category == Category.DRESS and Slot.SWEATER in outfit:
        tips.append("Wear the sweater over the dress.")
    return tips


def also_take(outfit: Outfit, day: Day) -> list[str]:
    """List the basics that are not photographed."""
    # Even an outfit chosen for its looks has to get through the real weather.
    weather = day.weather or MILD_DAY
    is_cold = weather.low < SWEATER_BELOW
    main = outfit.get(Slot.DRESS)
    if main is None:
        basics = ["Innerwear", "Warm socks" if is_cold else "Socks"]
    elif main.category == Category.SAREE:
        basics = ["Innerwear", "Blouse and petticoat", "Safety pins"]
    else:
        basics = ["Innerwear", *(["Warm tights"] if is_cold else [])]
    if not day.for_weather and weather.low < JACKET_BELOW:
        basics.append("A coat for outdoors" if is_cold else "A jacket for later")
    if weather.is_wet:
        basics.append("Umbrella")
    if weather.low < 3:
        basics.append("Gloves and a scarf")
    shoes = outfit.get(Slot.SHOES)
    if weather.is_snowy and shoes and day.occasion == Occasion.OFFICE:
        if shoes.category == Category.BOOTS:
            basics.append("Office shoes to change into")
        else:
            basics.append("Waterproof boots for the way, if you have them")
    return basics
