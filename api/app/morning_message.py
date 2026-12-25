"""Puts the outfit of the day into words, for an email or a notification."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import time

from app import outfits
from app.auth import website
from app.colors import PALETTE
from app.day_plans import OutfitView
from app.email_layout import email_page
from app.models import Item, Pattern, Reminder
from app.outfits import Slot
from app.weather import Weather

COLOR_WORDS = {word for color in PALETTE for word in color.split()}


@dataclass(frozen=True)
class Message:
    title: str
    summary: str
    html: str
    text: str


def write_message(outfit: OutfitView, picture_url: str, reminder: Reminder) -> Message:
    names = {piece.slot: _name(piece.item) for piece in outfit.pieces}
    if outfit.missing:
        title = "No complete outfit for today"
        lines = [f"You need a clean {' and a clean '.join(outfit.missing)}."]
    else:
        look = [names[slot] for slot in outfits.LOOK_SLOTS if slot in names]
        title = f"Today: {' and '.join(look)}"
        lines = [
            f"{'Carry' if piece.carry else 'Wear'} the {names[piece.slot]}."
            for piece in outfit.pieces
            if piece.slot == Slot.JACKET
        ]
    if outfit.weather:
        lines.insert(0, f"Feels like {_describe(outfit.weather, reminder.fahrenheit)}.")

    also = [thing[0].lower() + thing[1:] for thing in outfit.also]
    sections = {
        "What to wear": [_list(names.values())] if names else [],
        "How to wear it": outfit.styling,
        "Don't forget": [_list(also)] if also else [],
    }
    sections = {heading: notes for heading, notes in sections.items() if notes}
    summary = " ".join(lines)
    app_url = f"{website()}/outfits"
    return Message(
        title=title,
        summary=summary,
        html=email_page(
            title,
            summary,
            ("Change this outfit" if names else "See your outfits", app_url),
            above_title=f"{outfit.day:%A, %B} {outfit.day.day}",
            picture=("Your outfit for today", picture_url) if picture_url else None,
            sections=sections,
            footer=f"You get this every day at {_clock(reminder.send_at)}.",
            footer_link=("Change the time or stop it", f"{website()}/settings"),
        ),
        text=_text(title, summary, sections, app_url),
    )


def _text(title: str, summary: str, sections: dict[str, list[str]], url: str) -> str:
    blocks = [title, summary]
    blocks += ["\n".join([heading, *lines]) for heading, lines in sections.items()]
    return "\n\n".join([*blocks, f"Change this outfit: {url}"])


def _name(item: Item) -> str:
    """Return the name as it reads inside a sentence."""
    pattern = "" if item.pattern == Pattern.PLAIN else f"{item.pattern} "
    name = item.name or f"{item.color} {pattern}{item.category}"
    # "Navy trousers" loses its capital, but a brand such as "Levi's" keeps it.
    is_color = name.partition(" ")[0].lower() in COLOR_WORDS
    return name[0].lower() + name[1:] if is_color else name


def _list(names: Iterable[str]) -> str:
    text = ", ".join(names)
    return text[:1].upper() + text[1:]


def _clock(moment: time) -> str:
    return f"{moment.hour % 12 or 12}:{moment:%M %p}"


def _describe(weather: Weather, fahrenheit: bool) -> str:
    low, high = (
        round(degrees * 1.8 + 32 if fahrenheit else degrees)
        for degrees in (weather.low, weather.high)
    )
    felt = f"{low}" if low == high else f"{low} to {high}"
    sky = "snow" if weather.is_snowy else "rain" if weather.is_wet else "mostly dry"
    return f"{felt} °{'F' if fahrenheit else 'C'}, {sky}"
