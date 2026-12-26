from datetime import date, time

import pytest

from app import accounts, brevo
from app.accounts import Purpose
from app.day_plans import OutfitView, Piece
from app.items import ItemView
from app.models import Item, Reminder
from app.morning_message import write_message
from app.outfits import Slot

LINK = "https://outfits.example.com/choose-password#key"


@pytest.fixture
def sent(monkeypatch) -> list[tuple[str, str, str, str]]:
    monkeypatch.setenv("WEB_ADDRESS", "https://outfits.example.com")
    emails = []
    monkeypatch.setattr(brevo, "send_email", lambda *email: emails.append(email))
    return emails


def test_invitation_says_who_sent_it(sent) -> None:
    accounts._email_link("sam@example.com", Purpose.INVITATION, LINK, "max@example.com")

    [(to, subject, html, text)] = sent
    assert to == "sam@example.com"
    assert subject == "You are invited to OutfitCraft"
    for body in (html, text):
        assert "max@example.com invited you to join." in body
        assert LINK in body
    assert "https://outfits.example.com/invitation.jpg" in html


def test_reset_email_shows_the_address_as_text_too(sent) -> None:
    accounts._email_link("sam@example.com", Purpose.RESET, LINK, "")

    [(_, _, html, _)] = sent
    # Once in the button, and once to copy.
    assert html.count(LINK) == 2


def test_morning_email_reads_well(monkeypatch) -> None:
    monkeypatch.setenv("WEB_ADDRESS", "https://outfits.example.com")
    clothes = {
        Slot.TOP: ("Levi's shirt", "shirt"),
        Slot.BOTTOM: ("Navy trousers", "trousers"),
    }
    pieces = [
        Piece(
            slot=slot, item=_item(*item), outside=False, carry=False, wash_first=False
        )
        for slot, item in clothes.items()
    ]
    outfit = OutfitView(
        day=date(2027, 1, 4),
        occasion="office",
        worn=False,
        for_weather=True,
        place=None,
        weather=None,
        pieces=pieces,
        missing=[],
        reasons=[],
        styling=["Tuck the shirt in."],
        also=["Belt", "Socks"],
    )
    reminder = Reminder(send_at=time(6, 5), fahrenheit=True)

    message = write_message(outfit, "https://outfits.example.com/picture", reminder)

    assert message.title == "Today: Levi's shirt and navy trousers"
    assert "Monday, January 4" in message.html
    assert "every day at 6:05 AM" in message.html
    assert "https://outfits.example.com/settings" in message.html
    assert "Tuck the shirt in." in message.html
    assert "Belt" in message.text


def _item(name: str, category: str) -> ItemView:
    item = Item(
        id=category,
        name=name,
        category=category,
        color="navy",
        pattern="plain",
        occasions=[],
        warmth="light",
        fit="good",
        photo="cutout",
        photo_version=1,
        in_laundry=False,
        has_redrawn=False,
        picture_due=False,
        needs_check=False,
    )
    return ItemView.model_validate(item)
