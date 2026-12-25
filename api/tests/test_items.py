import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from tests.conftest import clothing_photo


def add_item(client: TestClient, **photo) -> dict:
    response = client.post(
        "/api/items", files={"photo": ("shirt.jpg", clothing_photo(**photo))}
    )
    assert response.status_code == 201
    return response.json()


def test_uploaded_photo_becomes_an_item_with_its_color(sign_in) -> None:
    client = sign_in("sam")

    item = add_item(client, color="#b22228")

    assert item["color"] == "red"
    assert item["category"] is None
    assert client.get("/api/items").json() == [item]


def test_cutout_is_centered_on_a_transparent_square(sign_in) -> None:
    client = sign_in("sam")
    item = add_item(client)

    photo = client.get(item["photo_url"])
    cutout = Image.open(io.BytesIO(photo.content))

    assert cutout.size == (800, 800)
    assert cutout.getpixel((5, 5))[3] == 0
    assert cutout.getpixel((400, 400))[3] == 255
    left, top, right, bottom = cutout.getchannel("A").getbbox()
    assert abs(left - (800 - right)) <= 1
    assert abs(top - (800 - bottom)) <= 1


def test_details_are_saved(sign_in) -> None:
    client = sign_in("sam")
    item = add_item(client)
    details = {
        "name": "Red check shirt",
        "category": "shirt",
        "color": "orange",
        "occasions": ["casual", "office"],
        "warmth": "medium",
        "fit": "loose",
        "photo": "original",
    }

    client.put(f"/api/items/{item['id']}", json=details)

    saved = client.get(f"/api/items/{item['id']}").json()
    assert saved.items() >= details.items()
    assert saved["photo_url"].endswith("/original?v=1")


def test_unknown_category_is_refused(sign_in) -> None:
    client = sign_in("sam")
    item = add_item(client)

    response = client.put(
        f"/api/items/{item['id']}", json={**item, "category": "spaceship"}
    )

    assert response.status_code == 422


def test_file_that_is_not_a_photo_is_refused(sign_in) -> None:
    client = sign_in("sam")

    response = client.post("/api/items", files={"photo": ("notes.jpg", b"not a photo")})

    assert response.status_code == 422
    assert client.get("/api/items").json() == []


def test_deleting_an_item_removes_its_photos(sign_in, tmp_path) -> None:
    client = sign_in("sam")
    item = add_item(client)

    assert client.delete(f"/api/items/{item['id']}").status_code == 204

    assert client.get("/api/items").json() == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", ""),
        ("PUT", ""),
        ("DELETE", ""),
        ("GET", "/photos/cutout"),
        ("GET", "/photos/original"),
    ],
)
def test_other_users_cannot_reach_an_item(sign_in, method, path) -> None:
    item = add_item(sign_in("sam"))
    other = sign_in("alex")

    body = item if method == "PUT" else None
    response = other.request(method, f"/api/items/{item['id']}{path}", json=body)

    assert response.status_code == 404
    assert other.get("/api/items").json() == []
    assert sign_in("sam").get("/api/items").json() == [item]


def test_visitors_without_an_account_are_refused(real_app) -> None:
    response = TestClient(app).get("/api/items")

    assert response.status_code == 401
