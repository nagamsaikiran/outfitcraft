import io
from dataclasses import replace
from datetime import timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import cloudflare, photo_queue, studio
from app.models import Category, Detail, Item, Pattern
from tests.conftest import Clef, add_item, run_queue


class Service(Clef):
    """Also keeps the requests for pictures."""

    def __init__(self) -> None:
        super().__init__()
        self.pictures: list[dict] = []

    def post(self, url: str, **request: object) -> httpx2.Response:
        if "flux" in url:
            self.pictures.append(request)
        return super().post(url, **request)


@pytest.fixture
def service(clef: Clef, monkeypatch) -> Service:
    service = Service()
    monkeypatch.setattr(cloudflare.httpx2, "post", service.post)
    return service


def look(**changes) -> studio.Look:
    shirt = studio.Look(Category.SHIRT, "red", Pattern.PLAIN)
    return replace(shirt, **changes)


def redraw(client: TestClient, item: dict) -> dict:
    answer = client.post(f"/api/items/{item['id']}/redraw")
    assert answer.status_code == 202
    assert answer.json()["picture_due"]
    run_queue()
    return client.get(f"/api/items/{item['id']}").json()


def test_redrawn_picture_keeps_the_real_color(sign_in, service) -> None:
    service.answers |= {
        "color": {"choice": "red", "confidence": 0.9},
        "pattern": {"choice": "plain", "confidence": 0.9},
    }
    client = sign_in("sam")

    item = redraw(client, add_item(client))

    assert item["photo"] == "redrawn"
    picture = Image.open(io.BytesIO(client.get(item["photo_url"]).content))
    red, green, blue, _ = picture.convert("RGBA").getpixel((400, 400))
    assert abs(red - 0xB2) < 12 and abs(green - 0x22) < 12 and abs(blue - 0x28) < 12


def test_white_is_not_turned_gray() -> None:
    white = Image.new("RGBA", (800, 800), "#f4f4f4")
    dim = Image.new("RGBA", (800, 800), "#b0b0b0")

    assert studio.match_color(white, dim, look(color="white")) is white


def test_black_does_not_pick_up_a_tint() -> None:
    drawn = Image.new("RGBA", (800, 800), "#3c3c3c")
    photo = Image.new("RGBA", (800, 800), "#1c2622")

    red, green, blue, _ = studio.match_color(
        drawn, photo, look(color="black")
    ).getpixel((9, 9))

    assert red == green == blue < 0x3C


def test_checks_get_back_their_strongest_color() -> None:
    # Two thirds white and one third red. The middle value is white.
    real, drawn = (Image.new("RGBA", (90, 90), "#f0f0f0") for _ in range(2))
    real.paste("#c01020", (0, 0, 30, 90))
    drawn.paste("#c0a0a8", (0, 0, 30, 90))

    matched = studio.match_color(drawn, real, look(pattern=Pattern.CHECKED))

    red, green, blue, _ = matched.getpixel((9, 9))
    assert red - green > 0xC0 - 0xA0


def test_service_gets_a_small_photo_and_the_type(sign_in, service) -> None:
    client = sign_in("sam")
    redraw(client, add_item(client, category="shoes"))

    request = service.pictures[-1]
    _, content, _ = request["files"]["input_image_0"]
    assert max(Image.open(io.BytesIO(content)).size) < 512
    assert "pair of shoes" in request["data"]["prompt"]


def test_only_the_details_of_the_item_are_named() -> None:
    prompt = studio.prompt_for(look(details=[Detail.HOOD, Detail.DRAWSTRINGS]))

    assert "hood" in prompt and "drawstring" in prompt
    assert "collar" not in prompt and "button" not in prompt


def test_every_type_can_be_redrawn() -> None:
    assert set(studio.SUBJECTS) == set(Category)


def test_item_keeps_its_cutout_when_no_picture_can_be_made(
    sign_in, service, monkeypatch
) -> None:
    monkeypatch.setattr(photo_queue, "RETRY_AFTER", timedelta(0))
    client = sign_in("sam")
    item = add_item(client)
    service.status = 500

    after = add_item(client, category="shirt")
    after = redraw(client, after)

    assert after["photo"] == "cutout"
    assert after["needs_check"] and not after["picture_due"]
    assert client.get(f"/api/items/{item['id']}").json() == item


def test_redrawing_gives_the_picture_a_new_address(sign_in, service) -> None:
    client = sign_in("sam")
    item = add_item(client, category="shirt")

    addresses = {redraw(client, item)["photo_url"] for _ in range(2)}

    assert len(addresses) == 2


def test_nothing_is_sent_without_a_type_or_a_key(sign_in, service, monkeypatch) -> None:
    client = sign_in("sam")
    service.answers["type"] = {}
    item = add_item(client)
    assert client.post(f"/api/items/{item['id']}/redraw").status_code == 422

    monkeypatch.delenv("CLOUDFLARE_API_TOKEN")
    item = add_item(client, category="shirt")
    assert client.post(f"/api/items/{item['id']}/redraw").status_code == 503

    choice = client.put(f"/api/items/{item['id']}", json=item | {"photo": "redrawn"})
    assert choice.status_code == 422
    assert service.pictures == []


def test_an_item_from_before_is_read_again(sign_in, service, real_app) -> None:
    client = sign_in("sam")
    item = add_item(client, color="#202a50")
    # Older versions of the app did not look for these.
    with Session(real_app) as session:
        session.execute(update(Item).values(is_worn=None, details=None, color="gray"))
        session.commit()

    after = redraw(client, item)

    assert after["color"] == "navy"
    assert after["details"] == ["hood"]
    assert "hood" in service.pictures[-1]["data"]["prompt"]
