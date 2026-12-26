from datetime import UTC, datetime
from typing import get_args

import httpx2
import pytest

from app import photos
from app.main import app
from app.photos import PhotoKind, PhotosUnavailable, R2Photos
from app.s3_signature import sign
from tests.conftest import add_item, clothing_photo

BUCKET_ADDRESS = "https://account.r2.cloudflarestorage.com/outfitcraft-photos/"


class Bucket:
    """Answers like Cloudflare R2, and remembers files."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.is_down = False
        self.requests = 0

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        if self.is_down:
            raise httpx2.ConnectError("down")
        assert "Credential=key-id/" in request.headers["authorization"]
        self.requests += 1
        name = str(request.url).removeprefix(BUCKET_ADDRESS)
        match request.method:
            case "PUT":
                self.files[name] = request.content
                return httpx2.Response(200)
            case "DELETE":
                self.files.pop(name, None)
                return httpx2.Response(204)
        if name not in self.files:
            return httpx2.Response(404)
        return httpx2.Response(200, content=self.files[name])


@pytest.fixture
def bucket() -> Bucket:
    return Bucket()


@pytest.fixture
def store(bucket) -> R2Photos:
    store = R2Photos("account", "key-id", "secret")
    store.client = httpx2.Client(transport=httpx2.MockTransport(bucket.answer))
    return store


@pytest.fixture
def clients(sign_in, store):
    app.dependency_overrides[photos.photo_store] = lambda: store
    return sign_in


def test_signature_is_the_one_that_amazon_makes() -> None:
    # Made with Amazon's own library, botocore, for the same request.
    headers = sign(
        "PUT",
        f"{BUCKET_ADDRESS}item/cutout.webp",
        b"photo",
        "key-id",
        "secret",
        now=datetime(2026, 12, 25, 4, 20, 1, tzinfo=UTC),
    )
    assert headers["authorization"].endswith(
        "06ec247df412e6ce0575d22718312447e5047ee92b6cc86c38b24ff78f9fd56d"
    )


def test_a_new_picture_replaces_the_old_one(store) -> None:
    store.save("item", "redrawn", b"first")
    store.save("item", "redrawn", b"second")
    assert store.read("item", "redrawn") == b"second"


def test_only_the_photos_of_these_items_are_deleted(bucket, store) -> None:
    for item_id in ("shirt", "jeans", "shoes"):
        store.save(item_id, "original", b"photo")
    store.delete(["shirt", "jeans"])
    assert list(bucket.files) == ["shoes/original.webp"]


def test_photos_reach_their_owner_and_nobody_else(bucket, clients) -> None:
    item = add_item(clients("sam"))
    urls = [f"/api/items/{item['id']}/photos/{kind}" for kind in get_args(PhotoKind)]

    answers = [clients("sam").get(url) for url in urls]
    assert [answer.status_code for answer in answers] == [200, 200, 404]
    assert answers[0].headers["content-type"] == "image/webp"
    assert answers[0].headers["cache-control"].startswith("private")

    asked = bucket.requests
    assert [clients("alex").get(url).status_code for url in urls] == [404] * 3
    # The bucket is not even asked.
    assert bucket.requests == asked


def test_an_item_stays_until_its_photos_are_gone(bucket, clients) -> None:
    client = clients("sam")
    item = add_item(client)

    bucket.is_down = True
    assert client.delete(f"/api/items/{item['id']}").status_code == 503
    assert len(client.get("/api/items").json()) == 1

    bucket.is_down = False
    assert client.delete(f"/api/items/{item['id']}").status_code == 204
    assert bucket.files == {}


def test_a_failed_upload_adds_no_item(bucket, clients) -> None:
    client = clients("sam")
    bucket.is_down = True
    batch = client.post("/api/uploads", json={}).json()
    photo = {"photo": ("photo.jpg", clothing_photo())}
    answer = client.post(f"/api/uploads/{batch['id']}/photos", files=photo)
    assert answer.status_code == 503
    assert "try again" in answer.json()["detail"]
    assert client.get("/api/uploads").json()["photos"] == 0


def test_photos_are_not_kept_on_a_server_that_forgets_them(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://example")
    monkeypatch.delenv("R2_ACCESS_KEY_ID", raising=False)
    with pytest.raises(PhotosUnavailable):
        photos.photo_store.__wrapped__()
