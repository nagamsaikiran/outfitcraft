from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import batch_message, brevo, photo_queue, push
from app.models import Batch, Device, Member
from app.photo_queue import PICTURES_A_DAY, queue
from tests.conftest import Clef, add_item, clothing_photo, run_queue, send_photos


@pytest.fixture
def emails(monkeypatch, real_app) -> list[tuple]:
    sent = []
    monkeypatch.setattr(brevo, "send_email", lambda *email: sent.append(email))
    with Session(real_app) as session:
        session.add(Member(user_id="sam", email="sam@example.com", password_hash=""))
        session.commit()
    return sent


def progress(client) -> dict:
    return client.get("/api/uploads").json()


def test_photos_wait_until_there_is_time_for_them(sign_in) -> None:
    client = sign_in("sam")
    send_photos(client, *[clothing_photo()] * 3)

    before = progress(client)
    assert (before["photos"], before["photos_read"]) == (3, 0)
    assert before["ready_at"]
    assert client.get("/api/items").json() == []

    run_queue()
    after = progress(client)
    assert (after["photos"], after["photos_read"]) == (3, 3)
    assert after["ready_at"] is None
    assert len(after["items"]) == len(client.get("/api/items").json()) == 3


def test_a_finished_upload_leaves_no_second_copy(sign_in, tmp_path) -> None:
    item = add_item(sign_in("sam"))

    assert [folder.name for folder in tmp_path.iterdir()] == [item["id"]]


def test_file_that_is_not_a_photo_is_refused(sign_in) -> None:
    client = sign_in("sam")
    batch = client.post("/api/uploads", json={}).json()

    photo = {"photo": ("notes.jpg", b"not a photo")}
    answer = client.post(f"/api/uploads/{batch['id']}/photos", files=photo)

    assert answer.status_code == 422
    assert progress(client)["photos"] == 0


def test_one_photo_that_fails_does_not_stop_the_rest(
    sign_in, monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr(photo_queue, "RETRY_AFTER", timedelta(0))
    client = sign_in("sam")
    send_photos(client, clothing_photo())
    [broken] = tmp_path.iterdir()
    (broken / "original.webp").write_bytes(b"broken")
    send_photos(client, clothing_photo())

    run_queue()

    assert len(client.get("/api/items").json()) == 1
    [failed] = progress(client)["failed"]
    url = f"/api/uploads/{failed['id']}"
    assert sign_in("alex").delete(url).status_code == 404

    client = sign_in("sam")
    (broken / "original.webp").write_bytes(clothing_photo())
    client.post(f"{url}/retry")
    run_queue()
    assert len(client.get("/api/items").json()) == 2
    assert progress(client)["failed"] == []


def test_work_that_stopped_halfway_is_done_again(sign_in, real_app) -> None:
    client = sign_in("sam")
    send_photos(client, clothing_photo())
    with Session(real_app) as session:
        assert photo_queue._claim(photo_queue.Upload, session, datetime.now(UTC))

    # Another copy of the app may still be busy with it.
    run_queue()
    assert client.get("/api/items").json() == []

    with Session(real_app) as session:
        long_ago = datetime.now(UTC) - timedelta(seconds=1)
        session.execute(update(photo_queue.Upload).values(busy_until=long_ago))
        session.commit()
    run_queue()
    assert len(client.get("/api/items").json()) == 1


def test_work_waits_for_the_next_free_allowance(
    sign_in,
    clef: Clef,
    monkeypatch,
) -> None:
    client = sign_in("sam")
    answer = clef.post

    def refuse(url: str, **request: object):
        response = answer(url, **request)
        return type(response)(
            429, json={"errors": [{"code": 3036}]}, request=response.request
        )

    monkeypatch.setattr(photo_queue.cloudflare.httpx2, "post", refuse)
    send_photos(client, clothing_photo())
    run_queue()

    waiting = progress(client)
    assert waiting["is_paused"]
    assert waiting["photos_read"] == 0
    tomorrow = datetime.now(UTC).date() + timedelta(days=1)
    assert datetime.fromisoformat(waiting["ready_at"]).date() == tomorrow

    monkeypatch.setattr(photo_queue.cloudflare.httpx2, "post", answer)
    queue.paused_until = None
    run_queue()
    [item] = client.get("/api/items").json()
    assert item["photo"] == "redrawn"


def test_estimate_counts_the_days_of_a_large_batch(sign_in, real_app) -> None:
    client = sign_in("sam")
    with Session(real_app) as session:
        session.add_all(
            photo_queue.Upload(owner_id="sam", batch_id="1")
            for _ in range(PICTURES_A_DAY + 1)
        )
        session.commit()

    ready_at = datetime.fromisoformat(progress(client)["ready_at"])

    assert ready_at.date() == datetime.now(UTC).date() + timedelta(days=1)


def test_email_follows_once_everything_is_done(sign_in, emails) -> None:
    client = sign_in("sam")
    send_photos(client, *[clothing_photo()] * 2, tell_by_email=True)
    assert emails == []

    run_queue()
    run_queue()

    [(to, title, _, text)] = emails
    assert to == "sam@example.com"
    assert title == "Your clothes are ready"
    assert "2 new items from 2 photos. Please check 2 items." in text


def test_nobody_is_told_without_asking(sign_in, emails) -> None:
    add_item(sign_in("sam"))

    assert emails == []


def test_no_message_while_photos_may_still_arrive(sign_in, emails, real_app) -> None:
    client = sign_in("sam")
    batch = client.post("/api/uploads", json={"tell_by_email": True}).json()
    photo = {"photo": ("photo.jpg", clothing_photo())}
    client.post(f"/api/uploads/{batch['id']}/photos", files=photo)
    run_queue()
    assert emails == []

    # The browser was closed before it sent the rest.
    with Session(real_app) as session:
        session.execute(
            update(Batch).values(created_at=datetime.now(UTC) - timedelta(hours=2))
        )
        session.commit()
    run_queue()
    assert len(emails) == 1


def test_phone_gets_a_notification(sign_in, emails, real_app, monkeypatch) -> None:
    messages = []
    monkeypatch.setattr(
        push, "notify", lambda device, contact, **message: messages.append(message)
    )
    with Session(real_app) as session:
        session.add(
            Device(endpoint="e", owner_id="sam", p256dh="", auth="", gets_outfits=False)
        )
        session.commit()

    send_photos(sign_in("sam"), clothing_photo(), tell_by_phone=True)
    run_queue()

    [message] = messages
    assert message["title"] == "Your clothes are ready"
    assert message["address"] == "/wardrobe/add"
    assert emails == []


def test_people_cannot_add_to_the_photos_of_others(sign_in) -> None:
    batch = sign_in("sam").post("/api/uploads", json={}).json()
    photo = {"photo": ("photo.jpg", clothing_photo())}

    answer = sign_in("alex").post(f"/api/uploads/{batch['id']}/photos", files=photo)

    assert answer.status_code == 404


def test_counts_read_well() -> None:
    assert batch_message._count(1, "photo") == "1 photo"
    assert batch_message._count(100, "photo") == "100 photos"
