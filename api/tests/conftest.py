import base64
import io
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import cloudflare, photo_queue
from app.auth import current_user_id
from app.main import app
from app.models import Base
from app.photo_queue import finish_batches, queue
from app.photos import FolderPhotos, photo_store
from app.pieces import Finder
from app.storage import database_session, open_postgres

CLOTHING_BOX = (100, 50, 300, 350)


def clothing_photo(color: str = "#b22228") -> bytes:
    """A plain rectangle of cloth on a pale floor."""
    photo = Image.new("RGB", (400, 400), "#e8e4da")
    ImageDraw.Draw(photo).rectangle(CLOTHING_BOX, fill=color)
    output = io.BytesIO()
    photo.save(output, "JPEG")
    return output.getvalue()


def find_rectangle(photo: Image.Image) -> Image.Image:
    mask = Image.new("L", photo.size)
    ImageDraw.Draw(mask).rectangle(CLOTHING_BOX, fill=255)
    return mask


def run_queue(find: Finder | None = None) -> None:
    """Do the work that waits, like the background thread of the real app."""
    find = find or Finder(subject=find_rectangle, garments=lambda _: {})
    photos = app.dependency_overrides[photo_store]()
    with contextmanager(app.dependency_overrides[database_session])() as session:
        while queue.work_once(session, photos, find):
            finish_batches(session)
        finish_batches(session)


def send_photos(client: TestClient, *contents: bytes, **wishes) -> None:
    batch = client.post("/api/uploads", json=wishes).json()
    for content in contents:
        answer = client.post(
            f"/api/uploads/{batch['id']}/photos", files={"photo": ("p.jpg", content)}
        )
        assert answer.status_code == 202
    client.post(f"/api/uploads/{batch['id']}/complete")


def add_item(client: TestClient, color: str = "#b22228", **changes) -> dict:
    """Add an item from a photo, and make the changes its owner would make."""
    send_photos(client, clothing_photo(color))
    run_queue()
    item = client.get("/api/items").json()[0]
    if changes:
        item = client.put(f"/api/items/{item['id']}", json=item | changes).json()
    return item


class Clef:
    """Stands in for the model on Cloudflare. Each answer can be changed."""

    def __init__(self) -> None:
        self.status = 200
        self.requests: list[dict] = []
        self.answers = {
            "type": {"choice": "shirt", "confidence": 0.97},
            "color": {"choice": "navy", "confidence": 0.8},
            "pattern": {"choice": "checked", "confidence": 0.9},
            "warmth": {"choice": "medium", "confidence": 0.4},
            "casual": {"noul": 0.92},
            "office": {"noul": 0.61},
            "hood": {"noul": 0.9},
        }

    def post(self, url: str, json: dict | None = None, **_: object) -> httpx2.Response:
        image = base64.b64encode(clothing_photo("#cc4f58")).decode()
        result = {"image": image}
        if json:
            self.requests.append(json)
            result = {
                "answers": {
                    name: self.answers.get(name, {"noul": 0.05})
                    for name in json["questions"]
                }
            }
            types = json["questions"].get("type", {}).get("criteria", ["other"])
            if "other" not in types:
                # The question about one piece of an outfit.
                result["answers"]["type"] = {"choice": [*types][0], "confidence": 1}
        return httpx2.Response(
            self.status,
            json={"result": result},
            request=httpx2.Request("POST", url),
        )


@pytest.fixture
def clef(monkeypatch) -> Clef:
    clef = Clef()
    monkeypatch.setattr(cloudflare.httpx2, "post", clef.post)
    monkeypatch.setattr(photo_queue, "RETRY_AFTER", timedelta(0))
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    return clef


@pytest.fixture
def engine() -> Iterator[Engine]:
    """An empty database: SQLite, or PostgreSQL if TEST_DATABASE_URL is set."""
    if address := os.environ.get("TEST_DATABASE_URL"):
        engine = open_postgres(address)
        Base.metadata.create_all(engine)
        yield engine
        Base.metadata.drop_all(engine)
        engine.dispose()
        return
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine


@pytest.fixture
def real_app(engine: Engine, tmp_path: Path) -> Iterator[Engine]:
    """The app as it is deployed, with nobody signed in, and its own storage."""

    def session() -> Iterator[Session]:
        with Session(engine) as open_session:
            yield open_session

    app.dependency_overrides |= {
        database_session: session,
        photo_store: lambda: FolderPhotos(tmp_path),
    }
    queue.paused_until = None
    yield engine
    app.dependency_overrides.clear()


@pytest.fixture
def sign_in(real_app: Engine) -> Callable[[str], TestClient]:
    """Return a function that switches the test client to the given user."""
    client = TestClient(app)

    def as_user(user_id: str) -> TestClient:
        app.dependency_overrides[current_user_id] = lambda: user_id
        return client

    return as_user
