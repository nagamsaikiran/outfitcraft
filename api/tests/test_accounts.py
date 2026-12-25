import json
import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import accounts, brevo
from app.main import app
from app.models import Base, Member
from tests.conftest import clothing_photo

OWNER = "owner@example.com"
FRIEND = "friend@example.com"
PASSWORD = "four plain words here"


class Mailbox:
    def __init__(self) -> None:
        self.emails: list[tuple[str, str, str]] = []
        self.is_down = False

    def send(self, to: str, subject: str, html: str, text: str) -> None:
        if self.is_down:
            raise brevo.EmailNotSent
        self.emails.append((to, subject, text))

    def key_for(self, email: str) -> str:
        body = [text for to, _, text in self.emails if to == email][-1]
        return re.search(r"/choose-password#(\S+)", body)[1]


@pytest.fixture
def mailbox(monkeypatch) -> Mailbox:
    mailbox = Mailbox()
    monkeypatch.setattr(brevo, "send_email", mailbox.send)
    return mailbox


@pytest.fixture(autouse=True)
def deployed(real_app, mailbox, monkeypatch) -> None:
    monkeypatch.setenv("OWNER_EMAIL", "Owner@example.com")


def choose_password(key: str, password: str = PASSWORD) -> TestClient:
    browser = TestClient(app)
    answer = browser.post(
        "/api/account/password", json={"key": key, "password": password}
    )
    assert answer.status_code == 204, answer.text
    return browser


def sign_in(email: str, password: str = PASSWORD) -> tuple[TestClient, int]:
    browser = TestClient(app)
    answer = browser.post(
        "/api/account/sign-in", json={"email": email, "password": password}
    )
    return browser, answer.status_code


def forgot(email: str) -> int:
    url = "/api/account/forgot-password"
    return TestClient(app).post(url, json={"email": email}).status_code


@pytest.fixture
def owner(engine, mailbox) -> TestClient:
    assert forgot(OWNER) == 204
    return choose_password(mailbox.key_for(OWNER))


@pytest.fixture
def friend(owner, mailbox) -> TestClient:
    answer = owner.post("/api/account/people", json={"email": f" {FRIEND.title()} "})
    assert answer.status_code == 204
    return choose_password(mailbox.key_for(FRIEND))


def test_every_private_address_asks_to_sign_in(engine) -> None:
    open_to_all = {
        ("GET", "/api/health"),
        ("POST", "/api/account/sign-in"),
        ("POST", "/api/account/sign-out"),
        ("POST", "/api/account/forgot-password"),
        ("POST", "/api/account/link"),
        ("POST", "/api/account/password"),
    }
    visitor = TestClient(app)
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method.upper(), path) in open_to_all:
                continue
            url = re.sub(r"\{(today|day)\}", "2026-12-24", path)
            url = re.sub(r"\{\w+\}", "x", url)
            answer = visitor.request(method.upper(), url)
            assert answer.status_code == 401, (method, path, answer.text)
            checked += 1
    assert checked > 25


def test_owner_joins_and_stays_signed_in(owner) -> None:
    assert owner.get("/api/account").json() == {"email": OWNER, "is_owner": True}
    assert owner.get("/api/items").status_code == 200


def test_cookie_is_out_of_reach_and_not_stored(engine, mailbox, monkeypatch) -> None:
    monkeypatch.setenv("WEB_ADDRESS", "https://outfits.example.com")
    forgot(OWNER)
    key = mailbox.key_for(OWNER)
    answer = TestClient(app).post(
        "/api/account/password", json={"key": key, "password": PASSWORD}
    )
    cookie = answer.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=lax" in cookie

    value = re.match(r"session=([^;]+)", cookie)[1]
    with engine.connect() as connection:
        stored = [
            str(row)
            for table in Base.metadata.sorted_tables
            for row in connection.execute(select(table))
        ]
    assert stored
    assert not any(value in row or PASSWORD in row for row in stored)


def test_people_cannot_reach_each_others_clothes(owner, friend) -> None:
    photo = {"photo": ("photo.jpg", clothing_photo())}
    item = owner.post("/api/items", files=photo).json()
    url = f"/api/items/{item['id']}"

    assert friend.get("/api/items").json() == []
    assert friend.get(url).status_code == 404
    assert friend.get(f"{url}/photos/original").status_code == 404
    assert friend.put(url, json=item).status_code == 404
    assert friend.delete(url).status_code == 404
    assert len(owner.get("/api/items").json()) == 1


def test_only_the_owner_manages_people(owner, friend) -> None:
    assert friend.get("/api/account").json()["is_owner"] is False
    assert friend.get("/api/account/people").status_code == 403
    assert (
        friend.post("/api/account/people", json={"email": "x@example.com"}).status_code
        == 403
    )
    assert friend.delete(f"/api/account/people/{OWNER}").status_code == 403


def test_strangers_get_no_email_and_no_hint(owner, mailbox) -> None:
    sent = len(mailbox.emails)
    assert forgot("stranger@example.com") == 204
    assert len(mailbox.emails) == sent


def test_wrong_password_and_unknown_email_look_the_same(owner) -> None:
    wrong = {"email": OWNER, "password": "wrong"}
    unknown = {"email": "stranger@example.com", "password": "wrong"}
    answers = [
        TestClient(app).post("/api/account/sign-in", json=body)
        for body in (wrong, unknown)
    ]
    assert [answer.status_code for answer in answers] == [401, 401]
    assert answers[0].json() == answers[1].json()


def test_guessing_is_stopped_and_a_reset_helps(owner, mailbox) -> None:
    for _ in range(accounts.FAILURES_ALLOWED):
        assert sign_in(OWNER, "wrong")[1] == 401
    assert sign_in(OWNER)[1] == 429

    forgot(OWNER)
    choose_password(mailbox.key_for(OWNER), "another long password")
    assert sign_in(OWNER, "another long password")[1] == 204


def test_sign_out_ends_the_session(owner) -> None:
    key = owner.cookies["session"]
    assert owner.post("/api/account/sign-out").status_code == 204
    assert "session" not in owner.cookies
    # Even a copied cookie is worth nothing now.
    thief = TestClient(app, cookies={"session": key})
    assert thief.get("/api/account").status_code == 401


def test_reset_signs_out_other_devices(owner, mailbox) -> None:
    forgot(OWNER)
    key = mailbox.key_for(OWNER)
    link = owner.post("/api/account/link", json={"key": key})
    assert link.json() == {"email": OWNER, "purpose": "reset"}

    phone = choose_password(key, "another long password")
    assert phone.get("/api/account").status_code == 200
    assert owner.get("/api/account").status_code == 401
    assert sign_in(OWNER)[1] == 401


def test_a_link_works_once(owner, mailbox) -> None:
    answer = TestClient(app).post(
        "/api/account/password",
        json={"key": mailbox.key_for(OWNER), "password": PASSWORD},
    )
    assert answer.status_code == 404


def test_a_link_expires(engine, mailbox, monkeypatch) -> None:
    monkeypatch.setitem(
        accounts.VALID_FOR, accounts.Purpose.INVITATION, timedelta(seconds=-1)
    )
    forgot(OWNER)
    answer = TestClient(app).post(
        "/api/account/link", json={"key": mailbox.key_for(OWNER)}
    )
    assert answer.status_code == 404


def test_a_refused_password_does_not_use_up_the_link(engine, mailbox) -> None:
    forgot(OWNER)
    key = mailbox.key_for(OWNER)
    answer = TestClient(app).post(
        "/api/account/password", json={"key": key, "password": "short"}
    )
    assert answer.status_code == 422
    choose_password(key)


def test_asking_again_right_away_sends_one_email(owner, mailbox) -> None:
    sent = len(mailbox.emails)
    forgot(OWNER)
    forgot(OWNER)
    assert len(mailbox.emails) == sent + 1


def test_invitation_can_be_sent_again_and_cancelled(owner, mailbox) -> None:
    owner.post("/api/account/people", json={"email": FRIEND})
    first = mailbox.key_for(FRIEND)
    owner.post("/api/account/people", json={"email": FRIEND})
    second = mailbox.key_for(FRIEND)
    assert owner.get("/api/account/people").json() == [
        {"email": OWNER, "has_joined": True},
        {"email": FRIEND, "has_joined": False},
    ]

    visitor = TestClient(app)
    assert visitor.post("/api/account/link", json={"key": first}).status_code == 404
    assert owner.delete(f"/api/account/people/{FRIEND}").status_code == 204
    assert visitor.post("/api/account/link", json={"key": second}).status_code == 404


def test_failed_invitation_email_leaves_no_invitation(owner, mailbox) -> None:
    mailbox.is_down = True
    answer = owner.post("/api/account/people", json={"email": FRIEND})
    assert answer.status_code == 503
    assert len(owner.get("/api/account/people").json()) == 1


def test_a_member_is_not_invited_again(owner, friend) -> None:
    answer = owner.post("/api/account/people", json={"email": FRIEND})
    assert answer.status_code == 409


def test_removing_someone_deletes_everything(
    owner, friend, engine, mailbox, tmp_path
) -> None:
    photo = {"photo": ("photo.jpg", clothing_photo())}
    owner.post("/api/items", files=photo)
    friend.post("/api/items", files=photo)
    friend.get("/api/preferences")
    with engine.connect() as connection:
        friend_id = connection.scalar(
            select(Member.user_id).where(Member.email == FRIEND)
        )
    assert len(list(tmp_path.glob("*/*.webp"))) == 4

    assert owner.delete(f"/api/account/people/{FRIEND}").status_code == 204

    assert friend.get("/api/items").status_code == 401
    assert sign_in(FRIEND)[1] == 401
    assert len(list(tmp_path.glob("*/*.webp"))) == 2
    with engine.connect() as connection:
        for table in Base.metadata.sorted_tables:
            rows = connection.execute(select(table)).all()
            assert friend_id not in json.dumps([list(map(str, row)) for row in rows])
    assert len(owner.get("/api/items").json()) == 1

    # They can be invited again, and start with nothing.
    owner.post("/api/account/people", json={"email": FRIEND})
    back = choose_password(mailbox.key_for(FRIEND))
    assert back.get("/api/items").json() == []


def test_the_owner_stays(owner) -> None:
    assert owner.delete(f"/api/account/people/{OWNER}").status_code == 409


def test_other_websites_cannot_make_changes(owner) -> None:
    for sender, status in (("cross-site", 403), ("same-site", 403)):
        answer = owner.post("/api/account/sign-out", headers={"Sec-Fetch-Site": sender})
        assert answer.status_code == status
    headers = {"Sec-Fetch-Site": "same-origin"}
    assert owner.post("/api/account/sign-out", headers=headers).status_code == 204
