import base64
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.models import Part
from app.pieces import Finder
from tests.conftest import Clef, clothing_photo, run_queue, send_photos

UNSURE = {"choice": "shirt", "confidence": 0.3}


def add_photo(client: TestClient) -> dict:
    send_photos(client, clothing_photo())
    run_queue()
    return client.get("/api/items").json()[0]


def test_details_are_filled_in_from_the_photo(sign_in, clef) -> None:
    item = add_photo(sign_in("sam"))

    assert item["category"] == "shirt"
    assert item["occasions"] == ["casual", "office"]
    assert item["warmth"] == "medium"
    assert item["pattern"] == "checked"
    assert item["color"] == "navy"
    assert item["details"] == ["hood"]
    assert item["photo"] == "redrawn"
    assert not item["needs_check"]


def test_model_sees_the_photo_itself(sign_in, clef) -> None:
    add_photo(sign_in("sam"))

    kind, content = clef.requests[0]["images"][0].split(",")
    assert kind == "data:image/jpeg;base64"
    assert Image.open(io.BytesIO(base64.b64decode(content))).format == "JPEG"


def test_unsure_color_is_measured_and_has_to_be_checked(sign_in, clef) -> None:
    clef.answers["color"] = {"choice": "navy", "confidence": 0.3}

    item = add_photo(sign_in("sam"))

    assert item["color"] == "red"
    assert item["needs_check"]


@pytest.mark.parametrize(
    "answer",
    [UNSURE, {"choice": "other", "confidence": 0.99}, {"choice": "hat"}, {}],
)
def test_unsure_type_is_left_to_the_owner(sign_in, clef, answer: dict) -> None:
    clef.answers["type"] = answer

    item = add_photo(sign_in("sam"))

    assert item["category"] is None
    assert item["needs_check"] and not item["picture_due"]


def test_item_is_kept_when_the_model_does_not_answer(sign_in, clef) -> None:
    clef.status = 500

    assert add_photo(sign_in("sam"))["category"] is None


def test_screenshots_are_pointed_out(sign_in, clef) -> None:
    clef.answers["screenshot"] = {"noul": 0.95}

    item = add_photo(sign_in("sam"))

    assert item["photo_problem"] == "screenshot"
    assert item["needs_check"]


def outfit_photo() -> bytes:
    photo = Image.new("RGB", (400, 1000), "#e8e4da")
    draw = ImageDraw.Draw(photo)
    draw.rectangle((100, 100, 300, 450), fill="#b22228")
    draw.rectangle((100, 451, 300, 880), fill="#202a50")
    draw.rectangle((100, 881, 300, 950), fill="#69462d")
    output = io.BytesIO()
    photo.save(output, "PNG")
    return output.getvalue()


def area(size: tuple[int, int], *box: int) -> Image.Image:
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).rectangle(box, fill=255)
    return mask


# The garments are found in the photo of the person alone, which starts at 100, 100.
FIND_OUTFIT = Finder(
    subject=lambda photo: area(photo.size, 100, 100, 300, 950),
    garments=lambda photo: {
        Part.TOP: area(photo.size, 0, 0, 200, 350),
        Part.BOTTOM: area(photo.size, 0, 351, 200, 780),
    },
)


def add_outfit(client: TestClient, clef: Clef, **wishes) -> dict[str, dict]:
    clef.answers |= {"worn": {"noul": 0.97}, "shoes": {"noul": 0.9}}
    # Every color is measured, so that the pieces can be told apart.
    clef.answers["color"] = {"choice": "navy", "confidence": 0.1}
    send_photos(client, outfit_photo(), **wishes)
    run_queue(FIND_OUTFIT)
    return {item["color"]: item for item in client.get("/api/items").json()}


def test_every_piece_of_an_outfit_becomes_an_item(sign_in, clef) -> None:
    items = add_outfit(sign_in("sam"), clef)

    types = {color: item["category"] for color, item in items.items()}
    assert types == {"red": "shirt", "navy": "trousers", "brown": "shoes"}


def test_only_the_wanted_pieces_are_added(sign_in, clef) -> None:
    items = add_outfit(sign_in("sam"), clef, parts=["bottom"])

    assert set(items) == {"navy"}


def test_a_cutout_shows_its_own_piece_alone(sign_in, clef) -> None:
    client = sign_in("sam")
    item = add_outfit(client, clef)["red"]

    photo = client.get(f"/api/items/{item['id']}/photos/cutout").content
    cutout = Image.open(io.BytesIO(photo)).convert("RGBA")
    visible = [color for _, color in cutout.getcolors(10**6) if color[3] > 250]
    assert all(red > 120 and blue < 90 for red, _, blue, _ in visible)


def test_a_photo_without_the_wanted_pieces_says_so(sign_in, clef) -> None:
    client = sign_in("sam")
    assert add_outfit(client, clef, parts=["one piece"]) == {}

    [failed] = client.get("/api/uploads").json()["failed"]
    assert "not found" in failed["reason"]
