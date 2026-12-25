import base64
import io

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import cloudflare
from tests.conftest import clothing_photo


class Clef:
    """Stands in for the model on Cloudflare."""

    def __init__(self) -> None:
        self.status = 200
        self.request: dict = {}
        self.type = {"choice": "shirt", "confidence": 0.97}
        self.color = {"choice": "navy", "confidence": 0.8}
        self.pattern = {"choice": "checked", "confidence": 0.9}

    def post(self, url: str, json: dict, **_: object) -> httpx2.Response:
        self.request = json
        answers = {
            "type": self.type,
            "pattern": self.pattern,
            "color": self.color,
            "warmth": {"choice": "medium", "confidence": 0.4},
            "casual": {"noul": 0.92},
            "office": {"noul": 0.61},
            "festive": {"noul": 0.08},
        }
        return httpx2.Response(
            self.status,
            json={"result": {"answers": answers}},
            request=httpx2.Request("POST", url),
        )


@pytest.fixture
def clef(monkeypatch) -> Clef:
    clef = Clef()
    monkeypatch.setattr(cloudflare.httpx2, "post", clef.post)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    return clef


def add_photo(client: TestClient) -> dict:
    answer = client.post("/api/items", files={"photo": ("photo.jpg", clothing_photo())})
    assert answer.status_code == 201
    return answer.json()


def test_details_are_filled_in_from_the_photo(sign_in, clef) -> None:
    item = add_photo(sign_in("sam"))

    assert item["category"] == "shirt"
    assert item["occasions"] == ["casual", "office"]
    assert item["warmth"] == "medium"
    assert item["pattern"] == "checked"
    assert item["color"] == "navy"


def test_model_sees_the_photo_itself(sign_in, clef) -> None:
    add_photo(sign_in("sam"))

    kind, content = clef.request["images"][0].split(",")
    assert kind == "data:image/jpeg;base64"
    assert Image.open(io.BytesIO(base64.b64decode(content))).format == "JPEG"


def test_unsure_color_is_measured_instead(sign_in, clef) -> None:
    clef.color = {"choice": "navy", "confidence": 0.3}

    assert add_photo(sign_in("sam"))["color"] == "red"


@pytest.mark.parametrize(
    "answer",
    [
        {"choice": "shirt", "confidence": 0.3},
        {"choice": "other", "confidence": 0.99},
    ],
)
def test_unsure_type_is_left_to_the_owner(sign_in, clef, answer: dict) -> None:
    clef.type = answer

    assert add_photo(sign_in("sam"))["category"] is None


@pytest.mark.parametrize("answer", [{}, {"choice": "hat", "confidence": 1}])
def test_item_is_kept_when_the_answer_makes_no_sense(sign_in, clef, answer) -> None:
    clef.type = answer

    assert add_photo(sign_in("sam"))["category"] is None


def test_item_is_kept_when_the_free_allowance_is_used_up(sign_in, clef) -> None:
    clef.status = 429

    assert add_photo(sign_in("sam"))["category"] is None
