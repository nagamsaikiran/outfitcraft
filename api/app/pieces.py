"""Finds each piece of clothing in a photo, such as a shirt, trousers and shoes."""

from collections.abc import Callable, Collection
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from app import cloudflare
from app.colors import main_color
from app.cutout import (
    clothing_box,
    crop_around,
    cut_out,
    find_clothing,
    find_garments,
)
from app.models import Category, Item, Part, Pattern, PhotoProblem
from app.photo_reader import Subject, describe, find_subject, find_type

# Smaller clothes do not have enough detail for a good picture, in pixels.
SMALLEST_CLOTHING = 260
# The lowest part of a person that is searched for shoes.
SHOE_HEIGHT = 0.12

UNKNOWN = Subject(category=None)


@dataclass(frozen=True)
class Finder:
    """The models that find clothing. Tests use simpler ones."""

    subject: Callable[[Image.Image], Image.Image] = find_clothing
    garments: Callable[[Image.Image], dict[Part, Image.Image]] = find_garments


@dataclass
class Piece:
    item: Item
    cutout: Image.Image = field(repr=False)


def find_pieces(
    photo: Image.Image, find: Finder, parts: Collection[Part], use_reader: bool = True
) -> list[Piece]:
    """Describe each piece. Without the reader, the owner has to do that."""
    mask = find.subject(photo)
    box = clothing_box(mask)
    use_reader = use_reader and cloudflare.is_set_up()
    subject = find_subject(crop_around(box, photo)) if use_reader else UNKNOWN
    if subject.is_worn:
        masks = _find_worn(photo, mask, subject, find)
        wanted = {part: mask for part, mask in masks.items() if part in parts}
        if masks:
            return [
                _describe(
                    photo,
                    mask,
                    subject,
                    # A whole look is named after its main piece, so ask again.
                    find_type(_alone(photo, mask), part)
                    if len(masks) > 1 or subject.category is None
                    else subject.category,
                    use_reader,
                )
                for part, mask in wanted.items()
            ]
    return [_describe(photo, mask, subject, subject.category, use_reader)]


def picture_of(item: Item, original: Image.Image, cutout: Image.Image) -> Image.Image:
    """Return the best view of an item, without the clothes around it."""
    if item.is_worn:
        return _on_white(cutout)
    return crop_around(item.clothing_box, original)


def _find_worn(
    photo: Image.Image, person: Image.Image, subject: Subject, find: Finder
) -> dict[Part, Image.Image]:
    box = clothing_box(person)
    found = {
        part: _place(mask, box, photo.size)
        for part, mask in find.garments(photo.crop(box)).items()
    }
    if found and subject.category in (Category.DRESS, Category.SAREE):
        # A model that looks for tops and bottoms can split these in two.
        found = {Part.ONE_PIECE: _join(found.values())}
    if subject.shows_shoes and (shoes := _find_shoes(person, found)):
        found[Part.SHOES] = shoes
    return {part: found[part] for part in Part if part in found}


def _find_shoes(
    person: Image.Image, garments: dict[Part, Image.Image]
) -> Image.Image | None:
    """Take whatever is below the clothes, down to the ground."""
    _, top, _, bottom = clothing_box(person)
    start = bottom - round((bottom - top) * SHOE_HEIGHT)
    shoes = np.array(person)
    shoes[:start] = 0
    if garments:
        shoes[np.asarray(_join(garments.values())) > 25] = 0
    return Image.fromarray(shoes) if (shoes > 128).any() else None


def _describe(
    photo: Image.Image,
    mask: Image.Image,
    subject: Subject,
    category: Category | None,
    use_reader: bool,
) -> Piece:
    box = clothing_box(mask)
    cutout = cut_out(photo, mask)
    item = Item(
        category=category,
        color=main_color(cutout),
        pattern=Pattern.PLAIN,
        occasions=[],
        clothing_box=box,
        is_worn=subject.is_worn if use_reader else None,
        photo_problem=_problem(box, subject),
        picture_due=use_reader and category is not None,
    )
    is_sure = category is not None
    if use_reader and category:
        view = _alone(photo, mask) if subject.is_worn else crop_around(box, photo)
        found = describe(view, category)
        item.occasions = found.occasions
        item.warmth = found.warmth
        item.pattern = found.pattern or Pattern.PLAIN
        item.color = found.color or item.color
        item.details = found.details
        is_sure = found.pattern is not None and found.color is not None
    item.needs_check = not is_sure or item.photo_problem is not None
    return Piece(item, cutout)


def _problem(box: tuple[int, int, int, int], subject: Subject) -> PhotoProblem | None:
    if subject.is_screenshot:
        return PhotoProblem.SCREENSHOT
    left, top, right, bottom = box
    if max(right - left, bottom - top) < SMALLEST_CLOTHING:
        return PhotoProblem.SMALL
    return None


def _alone(photo: Image.Image, mask: Image.Image) -> Image.Image:
    return _on_white(cut_out(photo, mask))


def _on_white(cutout: Image.Image) -> Image.Image:
    white = Image.new("RGBA", cutout.size, "white")
    return Image.alpha_composite(white, cutout.convert("RGBA")).convert("RGB")


def _place(
    mask: Image.Image, box: tuple[int, int, int, int], size: tuple[int, int]
) -> Image.Image:
    whole = Image.new("L", size)
    whole.paste(mask, box[:2])
    return whole


def _join(masks: Collection[Image.Image]) -> Image.Image:
    return Image.fromarray(np.max([np.asarray(mask) for mask in masks], axis=0))
