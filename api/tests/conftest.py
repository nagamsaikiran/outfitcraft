import io
import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import current_user_id
from app.items import clothing_finder
from app.main import app
from app.models import Base
from app.photos import FolderPhotos, photo_store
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


@pytest.fixture
def engine() -> Iterator[Engine]:
    """An empty database: SQLite, or PostgreSQL if TEST_DATABASE_URL is set."""
    if address := os.environ.get("TEST_DATABASE_URL"):
        engine = open_postgres(address)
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
        clothing_finder: lambda: find_rectangle,
    }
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
