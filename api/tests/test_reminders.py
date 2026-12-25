import base64
import io
import json
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import http_ece
import httpx2
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from PIL import Image

from app import brevo, push, reminders, timer
from app.main import app
from app.photos import photo_store
from app.storage import database_session
from tests.test_day_plans import add

ENDPOINT = "https://web.push.apple.com/device"
# 6:30 in the morning in New York.
SEND_TIME = datetime(2026, 12, 29, 11, 30, tzinfo=UTC)
SETTINGS = {
    "send_at": "06:30",
    "timezone": "America/New_York",
    "fahrenheit": True,
    "email": "sam@example.com",
}


def encode(content: bytes) -> str:
    return base64.urlsafe_b64encode(content).rstrip(b"=").decode()


class Phone:
    """A browser with its own key, so that messages are really decrypted."""

    def __init__(self) -> None:
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = b"0123456789abcdef"
        self.status = 201
        self.messages: list[dict] = []

    def subscription(self, endpoint: str = ENDPOINT) -> dict:
        public = self.key.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint
        )
        keys = {"p256dh": encode(public), "auth": encode(self.auth)}
        return {"endpoint": endpoint, "keys": keys}

    def receive(self, endpoint: str, data: bytes, headers: dict, **_: object):
        assert endpoint == ENDPOINT
        assert "vapid" in headers["authorization"].lower()
        content = http_ece.decrypt(data, private_key=self.key, auth_secret=self.auth)
        self.messages.append(json.loads(content))
        response = push.webpush.__globals__["requests"].Response()
        response.status_code = self.status
        return response


class Mailbox:
    """Stands in for Brevo."""

    def __init__(self) -> None:
        self.status = 201
        self.emails: list[dict] = []

    def post(self, url: str, json: dict, **_: object) -> httpx2.Response:
        self.emails.append(json)
        return httpx2.Response(self.status, request=httpx2.Request("POST", url))


class Timer:
    """Stands in for the Cloudflare Worker."""

    def __init__(self) -> None:
        self.is_down = False
        self.next = ""
        self.pictures: dict[str, bytes] = {}

    def put(self, url: str, content: bytes, headers: dict, **_: object):
        assert headers["Authorization"] == "Bearer secret"
        if self.is_down:
            raise httpx2.ConnectError("down")
        if url == "https://timer.example.com/next":
            self.next = content.decode()
        else:
            self.pictures[url] = content
        return httpx2.Response(204, request=httpx2.Request("PUT", url))


@pytest.fixture
def clock(monkeypatch) -> Timer:
    clock = Timer()
    monkeypatch.setattr(timer.httpx2, "put", clock.put)
    monkeypatch.setenv("TIMER_ADDRESS", "https://timer.example.com/")
    monkeypatch.setenv("TIMER_SECRET", "secret")
    return clock


@pytest.fixture
def phone(monkeypatch) -> Phone:
    phone = Phone()
    requests = push.webpush.__globals__["requests"]
    monkeypatch.setattr(requests, "post", phone.receive)
    return phone


@pytest.fixture
def mailbox(monkeypatch) -> Mailbox:
    mailbox = Mailbox()
    monkeypatch.setattr(brevo.httpx2, "post", mailbox.post)
    return mailbox


@pytest.fixture
def client(sign_in, phone, mailbox, clock, monkeypatch) -> TestClient:
    number = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value
    monkeypatch.setenv("WEB_PUSH_KEY", base64.b64encode(number.to_bytes(32)).decode())
    monkeypatch.setenv("BREVO_API_KEY", "key")
    monkeypatch.setenv("EMAIL_FROM", "outfits@example.com")
    monkeypatch.setenv("WEB_ADDRESS", "http://testserver")
    client = sign_in("sam")
    for category in ("shirt", "jeans", "shoes"):
        add(client, category)
    return client


def send_due(at: datetime = SEND_TIME) -> int:
    with contextmanager(app.dependency_overrides[database_session])() as session:
        return reminders.send_due(at, session, app.dependency_overrides[photo_store]())


def next_due(at: datetime) -> datetime | None:
    with contextmanager(app.dependency_overrides[database_session])() as session:
        return reminders.next_due(at, session)


def test_outfit_arrives_by_email_and_on_the_phone(
    client, phone, mailbox, clock
) -> None:
    client.put("/api/reminder", json=SETTINGS)
    client.put("/api/reminder/devices", json=phone.subscription())

    assert send_due() == 1

    [email], [message] = mailbox.emails, phone.messages
    assert email["to"] == [{"email": "sam@example.com"}]
    assert email["subject"] == message["title"] == "Today: red shirt and red jeans"
    assert message["image"] in email["htmlContent"]
    picture = Image.open(io.BytesIO(clock.pictures[message["image"]]))
    assert picture.size == (800, 1000)


def test_reminder_is_sent_once_a_day(client, mailbox) -> None:
    client.put("/api/reminder", json=SETTINGS)

    times = [SEND_TIME + timedelta(minutes=m) for m in (-1, 0, 5, 24 * 60)]

    assert [send_due(at) for at in times] == [0, 1, 0, 1]


def test_reminder_is_not_sent_hours_late(client) -> None:
    client.put("/api/reminder", json=SETTINGS)

    assert send_due(SEND_TIME + timedelta(hours=2)) == 0


def test_failed_email_is_tried_again(client, mailbox) -> None:
    client.put("/api/reminder", json=SETTINGS)
    mailbox.status = 500
    assert send_due() == 0

    mailbox.status = 201
    assert send_due(SEND_TIME + timedelta(minutes=5)) == 1


def test_removed_app_gets_no_more_notifications(client, phone) -> None:
    client.put("/api/reminder", json=SETTINGS | {"email": ""})
    client.put("/api/reminder/devices", json=phone.subscription())
    phone.status = 410

    send_due()
    send_due(SEND_TIME + timedelta(minutes=5))

    assert len(phone.messages) == 1


def test_names_cannot_add_html_to_the_email(client, mailbox) -> None:
    shirt = client.get("/api/items").json()[-1]
    client.put(f"/api/items/{shirt['id']}", json=shirt | {"name": "<img src=x>"})
    client.put("/api/reminder", json=SETTINGS)

    send_due()

    assert "<img src=x>" not in mailbox.emails[0]["htmlContent"]


def test_missing_clothes_are_reported(client, mailbox) -> None:
    for item in client.get("/api/items").json():
        client.delete(f"/api/items/{item['id']}")
    client.put("/api/reminder", json=SETTINGS)

    send_due()

    assert mailbox.emails[0]["subject"] == "No complete outfit for today"
    assert "Your outfit for today" not in mailbox.emails[0]["htmlContent"]


def test_message_arrives_without_a_picture_if_the_timer_is_away(
    client, mailbox, clock
) -> None:
    client.put("/api/reminder", json=SETTINGS)
    clock.is_down = True

    assert send_due() == 1
    assert "Your outfit for today" not in mailbox.emails[0]["htmlContent"]


def test_timer_learns_when_the_next_message_is_due(client, phone, clock) -> None:
    client.put("/api/reminder", json=SETTINGS | {"email": ""})
    # Nobody wants a message yet, so the app can sleep.
    assert clock.next == ""

    client.put("/api/reminder/devices", json=phone.subscription())
    due = datetime.fromisoformat(clock.next)
    assert due > datetime.now(UTC) - reminders.SEND_WITHIN
    assert due.astimezone(ZoneInfo("America/New_York")).time() == time(6, 30)


def test_next_message_is_the_earliest_one(client, sign_in, mailbox) -> None:
    client.put("/api/reminder", json=SETTINGS)
    sign_in("alex").put("/api/reminder", json=SETTINGS | {"send_at": "08:00"})
    sams, alexs = SEND_TIME, SEND_TIME + timedelta(minutes=90)

    assert next_due(sams - timedelta(hours=1)) == sams
    # A failed message stays due, so the timer calls again.
    mailbox.status = 500
    send_due(sams)
    assert next_due(sams) == sams

    mailbox.status = 201
    send_due(sams + timedelta(minutes=5))
    assert next_due(sams + timedelta(minutes=5)) == alexs


def test_message_keeps_its_local_time_when_the_clocks_change(client) -> None:
    client.put("/api/reminder", json=SETTINGS)
    day_before = datetime(2027, 3, 13, 13, 0, tzinfo=UTC)

    assert next_due(day_before) == datetime(2027, 3, 14, 10, 30, tzinfo=UTC)


def test_settings_are_not_saved_if_the_timer_does_not_know(client, clock) -> None:
    client.put("/api/reminder", json=SETTINGS)
    clock.is_down = True

    answer = client.put("/api/reminder", json=SETTINGS | {"send_at": "09:00"})

    assert answer.status_code == 503
    assert client.get("/api/reminder").json()["send_at"] == "06:30:00"


def test_only_the_timer_can_send_what_is_due(client, monkeypatch) -> None:
    key = {"Authorization": "Bearer secret"}
    assert client.post("/api/reminder/due").status_code == 401
    assert client.post("/api/reminder/due", headers=key).json() == {"sent": 0}

    monkeypatch.delenv("TIMER_SECRET")
    no_key = {"Authorization": "Bearer "}
    assert client.post("/api/reminder/due", headers=no_key).status_code == 401


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://web.push.apple.com/device",
        "https://localhost/device",
        "https://push.apple.com.example.com/device",
    ],
)
def test_only_real_push_services_are_accepted(client, phone, endpoint) -> None:
    device = phone.subscription(endpoint)

    assert client.put("/api/reminder/devices", json=device).status_code == 422


@pytest.mark.parametrize("wrong", [{"timezone": "Mars"}, {"email": "sam"}])
def test_wrong_settings_are_refused(client, wrong: dict) -> None:
    assert client.put("/api/reminder", json=SETTINGS | wrong).status_code == 422


def test_other_people_cannot_remove_a_device(client, sign_in, phone) -> None:
    client.put("/api/reminder/devices", json=phone.subscription())
    sign_in("alex").delete("/api/reminder/devices", params={"endpoint": ENDPOINT})

    sign_in("sam").post("/api/reminder/test")

    assert len(phone.messages) == 1


def test_nothing_is_set_up_without_keys(sign_in) -> None:
    client = sign_in("sam")

    settings = client.get("/api/reminder").json()

    assert settings["push_key"] is None
    assert settings["can_email"] is False
    assert client.post("/api/reminder/test").status_code == 503
