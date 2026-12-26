import io
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import photo_queue
from app.photo_queue import queue
from tests.conftest import Clef, add_item, run_queue


@pytest.fixture
def pictures(clef: Clef, monkeypatch) -> list[dict]:
    """The requests for pictures of a person."""
    requests = []
    answer = clef.post

    def post(url: str, **request: object) -> httpx2.Response:
        if "person" in request.get("data", {}).get("prompt", "")[:40]:
            requests.append(request)
        return answer(url, **request)

    monkeypatch.setattr(photo_queue.cloudflare.httpx2, "post", post)
    return requests


def add_photo(client: TestClient, size: tuple[int, int] = (300, 600)) -> None:
    photo = io.BytesIO()
    Image.new("RGB", size, "#887766").save(photo, "PNG")
    files = {"photo": ("me.png", photo.getvalue())}
    assert client.put("/api/try-on/photo", files=files).status_code == 204


def outfit(client: TestClient, *types: str) -> dict:
    return {"item_ids": [add_item(client, category=type)["id"] for type in types]}


def looks(client: TestClient) -> list[dict]:
    return client.get("/api/try-on").json()["looks"]


def test_an_outfit_is_drawn_on_the_person(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers", "shoes")

    look = client.post("/api/try-on", json=clothes).json()
    assert look["ready_at"] and not look["picture_url"]
    run_queue()

    [look] = looks(client)
    assert look["ready_at"] is None
    assert client.get(look["picture_url"]).headers["content-type"] == "image/webp"
    person = Image.open(io.BytesIO(client.get(look["cutout_url"]).content))
    assert person.size == (201, 301)
    [request] = pictures
    assert list(request["files"]) == [f"input_image_{n}" for n in range(4)]
    for _, content, _ in request["files"].values():
        assert max(Image.open(io.BytesIO(content)).size) < 512
    # The picture fills the widest box on the website.
    assert (request["data"]["width"], request["data"]["height"]) == (1152, 896)
    assert "shirt with a hood" in request["data"]["prompt"]


def test_a_saved_picture_is_not_made_again(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers")
    first = client.post("/api/try-on", json=clothes).json()
    run_queue()

    again = client.post(
        "/api/try-on", json={"item_ids": clothes["item_ids"][::-1]}
    ).json()
    run_queue()

    assert again["id"] == first["id"]
    assert again["picture_url"] and not again["ready_at"]
    assert len(pictures) == 1

    client.post(f"/api/try-on/{first['id']}/redo")
    # The old picture stays until the new one is there.
    assert looks(client)[0]["picture_url"] == again["picture_url"]
    run_queue()
    assert looks(client)[0]["picture_url"] != again["picture_url"]
    assert len(pictures) == 2


def test_a_jacket_and_sweater_share_a_picture(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(
        client, "shirt", "sweater", "jacket", "trousers", "shoes", "accessory"
    )
    client.post("/api/try-on", json=clothes)
    run_queue()

    assert len(pictures[0]["files"]) == 4


def test_a_new_photo_or_none_deletes_the_old_pictures(
    sign_in, pictures, tmp_path
) -> None:
    client = sign_in("sam")
    clothes = outfit(client, "shirt", "trousers")
    folders = len(list(tmp_path.iterdir()))
    add_photo(client)
    client.post("/api/try-on", json=clothes)
    run_queue()
    assert len(list(tmp_path.iterdir())) == folders + 2

    add_photo(client)
    assert looks(client) == []
    assert len(list(tmp_path.iterdir())) == folders + 1

    client.delete("/api/try-on/photo")
    assert client.get("/api/try-on").json()["photo_url"] is None
    assert client.get("/api/try-on/photo").status_code == 404
    assert len(list(tmp_path.iterdir())) == folders


def test_deleting_an_item_deletes_its_pictures(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers")
    client.post("/api/try-on", json=clothes)
    run_queue()

    client.delete(f"/api/items/{clothes['item_ids'][0]}")

    assert looks(client) == []


def test_nobody_else_sees_the_pictures(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers")
    look = client.post("/api/try-on", json=clothes).json()
    run_queue()
    url = looks(client)[0]["picture_url"]

    other = sign_in("alex")
    assert other.get(url).status_code == 404
    assert other.get("/api/try-on/photo").status_code == 404
    assert other.post(f"/api/try-on/{look['id']}/redo").status_code == 404
    add_photo(other)
    assert other.post("/api/try-on", json=clothes).status_code == 422


def test_it_needs_a_photo_and_a_whole_outfit(sign_in, pictures) -> None:
    client = sign_in("sam")
    clothes = outfit(client, "shirt", "trousers")
    assert client.post("/api/try-on", json=clothes).status_code == 422

    add_photo(client)
    alone = {"item_ids": clothes["item_ids"][:1]}
    assert client.post("/api/try-on", json=alone).status_code == 422


def test_it_waits_for_the_next_free_allowance(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers")
    queue.paused_until = datetime.now(UTC) + timedelta(hours=5)

    client.post("/api/try-on", json=clothes)
    run_queue()

    room = client.get("/api/try-on").json()
    assert room["is_paused"]
    assert room["looks"][0]["ready_at"]
    assert pictures == []


def test_a_failure_is_explained(sign_in, clef, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)
    clothes = outfit(client, "shirt", "trousers")
    clef.status = 500
    client.post("/api/try-on", json=clothes)
    run_queue()

    [look] = looks(client)
    assert look["failure"] and not look["ready_at"]


def test_a_file_that_is_not_a_photo_keeps_the_old_one(sign_in, pictures) -> None:
    client = sign_in("sam")
    add_photo(client)

    files = {"photo": ("me.png", b"not a photo")}
    assert client.put("/api/try-on/photo", files=files).status_code == 422
    assert client.get("/api/try-on/photo").status_code == 200


def test_work_on_something_deleted_leaves_nothing(
    sign_in, pictures, monkeypatch, tmp_path
) -> None:
    client = sign_in("sam")
    clothes = outfit(client, "shirt", "trousers")
    folders = len(list(tmp_path.iterdir()))
    add_photo(client)
    client.post("/api/try-on", json=clothes)
    make = photo_queue.make_try_on

    def slow(*work: object) -> None:
        make(*work)
        client.delete("/api/try-on/photo")

    monkeypatch.setattr(photo_queue, "make_try_on", slow)
    run_queue()

    assert looks(client) == []
    assert len(list(tmp_path.iterdir())) == folders
