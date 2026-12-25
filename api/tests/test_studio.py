import base64
import io

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import cloudflare, studio
from app.models import Category
from tests.conftest import clothing_photo


class Service:
    """Stands in for Cloudflare, and keeps the requests for pictures."""

    def __init__(self) -> None:
        self.status = 200
        self.requests: list[dict] = []

    def post(self, url: str, **request: object) -> httpx2.Response:
        if "flux" in url:
            self.requests.append({"url": url, **request})
        image = base64.b64encode(clothing_photo("#cc4f58")).decode()
        return httpx2.Response(
            self.status,
            json={"result": {"image": image}},
            request=httpx2.Request("POST", url),
        )


@pytest.fixture
def service(monkeypatch) -> Service:
    service = Service()
    monkeypatch.setattr(cloudflare.httpx2, "post", service.post)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    return service


def add_item(client: TestClient, category: str | None = "shirt") -> dict:
    photo = {"photo": ("photo.jpg", clothing_photo("#b22228"))}
    item = client.post("/api/items", files=photo).json() | {"category": category}
    return client.put(f"/api/items/{item['id']}", json=item).json()


def redraw(client: TestClient, item: dict) -> httpx2.Response:
    return client.post(f"/api/items/{item['id']}/redraw")


def test_redrawn_picture_keeps_the_real_color(sign_in, service) -> None:
    client = sign_in("sam")

    item = redraw(client, add_item(client)).json()

    assert item["photo"] == "redrawn"
    picture = Image.open(io.BytesIO(client.get(item["photo_url"]).content))
    red, green, blue, _ = picture.convert("RGBA").getpixel((400, 400))
    assert abs(red - 0xB2) < 12 and abs(green - 0x22) < 12 and abs(blue - 0x28) < 12


def test_white_is_not_turned_gray() -> None:
    white = Image.new("RGBA", (800, 800), "#f4f4f4")
    dim = Image.new("RGBA", (800, 800), "#b0b0b0")

    assert studio.match_color(white, dim, "white") is white


def test_black_does_not_pick_up_a_tint() -> None:
    drawn = Image.new("RGBA", (800, 800), "#3c3c3c")
    photo = Image.new("RGBA", (800, 800), "#1c2622")

    red, green, blue, _ = studio.match_color(drawn, photo, "black").getpixel((9, 9))

    assert red == green == blue < 0x3C


def test_service_gets_a_small_photo_and_the_type(sign_in, service) -> None:
    client = sign_in("sam")
    redraw(client, add_item(client, "shoes"))

    [request] = service.requests
    _, content, _ = request["files"]["input_image_0"]
    assert max(Image.open(io.BytesIO(content)).size) < 512
    assert "pair of shoes" in request["data"]["prompt"]


def test_every_type_can_be_redrawn() -> None:
    assert set(studio.SUBJECTS) == set(Category)


def test_item_keeps_its_cutout_when_the_service_refuses(sign_in, service) -> None:
    service.status = 429
    client = sign_in("sam")
    item = add_item(client)

    assert redraw(client, item).status_code == 503
    assert client.get(f"/api/items/{item['id']}").json() == item


def test_redrawing_gives_the_picture_a_new_address(sign_in, service) -> None:
    client = sign_in("sam")
    item = add_item(client)

    addresses = {redraw(client, item).json()["photo_url"] for _ in range(2)}

    assert len(addresses) == 2


def test_nothing_is_sent_without_a_type_or_a_key(sign_in, service, monkeypatch) -> None:
    client = sign_in("sam")
    assert redraw(client, add_item(client, category=None)).status_code == 422

    monkeypatch.delenv("CLOUDFLARE_API_TOKEN")
    item = add_item(client)
    assert redraw(client, item).status_code == 503

    choice = client.put(f"/api/items/{item['id']}", json=item | {"photo": "redrawn"})
    assert choice.status_code == 422
    assert service.requests == []
