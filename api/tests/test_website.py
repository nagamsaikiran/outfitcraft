import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.website import Website


@pytest.fixture
def visitor(tmp_path) -> TestClient:
    for name in (
        "index.html",
        "404.html",
        "wardrobe.html",
        "wardrobe/item.html",
        "_next/static/a1b2.js",
    ):
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(name)
    app = FastAPI()
    app.mount("/", Website(tmp_path))
    return TestClient(app)


@pytest.mark.parametrize(
    ("address", "status", "file"),
    [
        ("/", 200, "index.html"),
        # There is a folder with this name too.
        ("/wardrobe", 200, "wardrobe.html"),
        ("/wardrobe/item?id=1", 200, "wardrobe/item.html"),
        ("/nothing", 404, "404.html"),
        ("/../conftest.py", 404, "404.html"),
    ],
)
def test_addresses_open_their_pages(visitor, address, status, file) -> None:
    answer = visitor.get(address)
    assert (answer.status_code, answer.text) == (status, file)


def test_browsers_keep_only_files_that_never_change(visitor) -> None:
    assert "immutable" in visitor.get("/_next/static/a1b2.js").headers["Cache-Control"]
    for address in ("/", "/_next/static/old.js"):
        assert visitor.get(address).headers["Cache-Control"] == "no-cache"
