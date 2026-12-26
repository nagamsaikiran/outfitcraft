from datetime import date, timedelta
from itertools import count

import pytest

from app.models import Item
from app.outfits import (
    Day,
    Slot,
    also_take,
    alternatives,
    look_of,
    reasons,
    styling,
    suggest,
    swap,
)
from app.weather import Weather

TUESDAY = date(2026, 12, 29)
MILD = Weather(low=17, high=21, rain=0, snow=0)
HOT = Weather(low=24, high=31, rain=0, snow=0)
FREEZING = Weather(low=-4, high=1, rain=0, snow=0)
SNOW = Weather(low=-4, high=1, rain=0, snow=6)

ids = count()


def clothes(category: str, color: str = "navy", *occasions: str, **fields) -> Item:
    defaults = {"warmth": "light", "name": "", "fit": "good"}
    return Item(
        id=f"{category}-{next(ids)}",
        category=category,
        color=color,
        occasions=list(occasions or ("casual", "office")),
        **(defaults | fields),
    )


def day(occasion: str = "casual", weather: Weather = MILD, **fields) -> Day:
    return Day(date=TUESDAY, occasion=occasion, weather=weather, **fields)


def test_office_day_uses_office_clothes() -> None:
    office_shirt = clothes("shirt", "white", "office")
    chinos = clothes("trousers", "beige", "office")
    casual = [clothes("t-shirt", "navy", "casual"), clothes("shorts", "gray", "casual")]

    outfit = suggest([*casual, office_shirt, chinos], day("office"))

    assert outfit == {Slot.TOP: office_shirt, Slot.BOTTOM: chinos}


def test_clothes_in_the_laundry_are_skipped() -> None:
    dirty = clothes("shirt", "white")
    clean = clothes("shirt", "orange")
    in_laundry = frozenset({dirty.id})

    items = [dirty, clean, clothes("jeans")]
    assert suggest(items, day(dirty=in_laundry))[Slot.TOP] is clean
    assert suggest(items, day(dirty=in_laundry, can_wash=True))[Slot.TOP] is clean


def test_washing_beats_wearing_the_wrong_clothes() -> None:
    office_shirt = clothes("shirt", "white", "office")
    items = [office_shirt, clothes("t-shirt", "navy", "casual"), clothes("trousers")]
    in_laundry = frozenset({office_shirt.id})

    today = suggest(items, day("office", dirty=in_laundry))
    later = suggest(items, day("office", dirty=in_laundry, can_wash=True))

    assert today[Slot.TOP] is not office_shirt
    assert later[Slot.TOP] is office_shirt


def test_same_top_and_bottom_are_not_repeated() -> None:
    shirts = [clothes("shirt", "white"), clothes("shirt", "red")]
    items = [*shirts, clothes("jeans"), clothes("shoes", "black")]
    first = suggest(items, day())

    second = suggest(items, day(blocked=frozenset({look_of(first)})))

    assert look_of(second) != look_of(first)
    assert second[Slot.BOTTOM] is first[Slot.BOTTOM]


def test_repeats_with_a_reason_when_nothing_else_is_clean() -> None:
    items = [clothes("shirt"), clothes("jeans")]
    today = day(blocked=frozenset({(items[0].id, items[1].id)}))

    outfit = suggest(items, today)

    assert outfit[Slot.TOP] is items[0]
    assert any(
        "every other clean combination" in r for r in reasons(outfit, items, today)
    )


def test_a_shirt_worn_yesterday_gets_a_rest() -> None:
    worn, rested = clothes("shirt", "white"), clothes("shirt", "white")
    yesterday = TUESDAY - timedelta(days=1)

    outfit = suggest(
        [worn, rested, clothes("jeans")], day(last_worn={worn.id: yesterday})
    )

    assert outfit[Slot.TOP] is rested


@pytest.mark.parametrize(
    ("weather", "expected"),
    [(HOT, set()), (FREEZING, {Slot.SWEATER, Slot.JACKET})],
)
def test_layers_follow_the_weather(weather: Weather, expected: set[Slot]) -> None:
    items = [
        clothes("shirt"),
        clothes("jeans"),
        clothes("sweater", warmth="warm"),
        clothes("jacket", warmth="warm"),
    ]

    outfit = suggest(items, day(weather=weather))

    assert set(outfit) - {Slot.TOP, Slot.BOTTOM} == expected


def test_boots_in_snow_with_office_shoes_to_change_into() -> None:
    boots = clothes("boots", "brown", "casual")
    items = [
        clothes("shirt"),
        clothes("trousers", "gray"),
        clothes("shoes", "black", "office"),
        boots,
    ]
    snowy_office_day = day("office", SNOW)

    outfit = suggest(items, snowy_office_day)

    assert outfit[Slot.SHOES] is boots
    assert "Office shoes to change into" in also_take(outfit, snowy_office_day)


def test_clashing_colors_are_avoided() -> None:
    gray = clothes("trousers", "gray")
    items = [clothes("shirt", "red"), clothes("trousers", "green"), gray]

    assert suggest(items, day())[Slot.BOTTOM] is gray


def test_folded_sleeves_only_for_people_who_like_them() -> None:
    outfit = suggest([clothes("shirt"), clothes("jeans")], day())

    def mentions_sleeves(folds: bool) -> bool:
        return any("sleeves" in t for t in styling(outfit, day(folds_sleeves=folds)))

    assert mentions_sleeves(True)
    assert not mentions_sleeves(False)


def test_no_outfit_without_a_bottom() -> None:
    assert suggest([clothes("shirt"), clothes("shoes")], day()) == {}


def test_says_which_office_clothes_are_missing() -> None:
    items = [clothes("shirt"), clothes("trousers"), clothes("shoes", "black", "casual")]
    office_day = day("office")

    notes = reasons(suggest(items, office_day), items, office_day)

    assert any(note.startswith("You have no clean office shoes") for note in notes)


def test_a_dress_needs_no_top_or_bottom() -> None:
    dress, shoes = clothes("dress", "red"), clothes("shoes", "black")

    outfit = suggest([dress, clothes("shirt"), shoes], day())

    assert outfit == {Slot.DRESS: dress, Slot.SHOES: shoes}
    assert look_of(outfit) == (dress.id,)
    assert reasons(outfit, [], day()) == ["Red goes well with black."]


def test_dresses_and_separates_take_turns() -> None:
    items = [clothes("dress"), clothes("shirt", "white"), clothes("trousers")]
    first = suggest(items, day())

    second = suggest(items, day(blocked=frozenset({look_of(first)})))

    assert (Slot.DRESS in first) != (Slot.DRESS in second)


def test_a_suitable_dress_beats_unsuitable_separates() -> None:
    dress = clothes("dress", "navy", "office", warmth="warm")
    casual = [clothes("t-shirt", "white", "casual"), clothes("jeans", "blue", "casual")]

    assert suggest([*casual, dress], day("office", HOT))[Slot.DRESS] is dress


def test_a_dress_and_separates_replace_each_other() -> None:
    dress, shirt, jeans = clothes("dress"), clothes("shirt"), clothes("jeans")
    items = [dress, shirt, jeans]
    separates = {Slot.TOP: shirt, Slot.BOTTOM: jeans}

    assert alternatives(items, Slot.TOP, separates, day()) == [dress]
    assert swap(separates, dress, items, day()) == {Slot.DRESS: dress}
    assert alternatives(items, Slot.DRESS, {Slot.DRESS: dress}, day()) == [shirt]
    assert swap({Slot.DRESS: dress}, shirt, items, day()) == separates
    assert alternatives([dress, shirt], Slot.DRESS, {Slot.DRESS: dress}, day()) == []


def test_a_saree_comes_with_what_it_needs() -> None:
    outfit = suggest([clothes("saree", "red", "festive")], day("festive"))

    assert "pallu" in styling(outfit, day("festive"))[0]
    assert "Blouse and petticoat" in also_take(outfit, day("festive"))
