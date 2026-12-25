import pytest
from fastapi.testclient import TestClient

from tests.test_day_plans import TUESDAY, add, ids, look_at

URL = "/api/favorites"


@pytest.fixture
def client(sign_in) -> TestClient:
    client = sign_in("sam")
    for category in ("shirt", "shirt", "jeans", "trousers", "shoes"):
        add(client, category)
    return client


def keep(client: TestClient, item_ids: list[str]) -> dict:
    return client.post(URL, json={"item_ids": item_ids}).json()


def wear(client: TestClient, look: dict, day: str = TUESDAY):
    return client.put(f"/api/weeks/{TUESDAY}/{day}/look", json={"item_ids": ids(look)})


def test_a_look_is_kept_once(client) -> None:
    item_ids = ids(look_at(client, TUESDAY, TUESDAY))

    first, second = keep(client, item_ids), keep(client, item_ids[::-1])

    assert first == second
    assert client.get(URL).json() == [first]


def test_a_favorite_can_be_worn_on_another_day(client) -> None:
    items = {}
    for item in client.get("/api/items").json():
        items[item["category"]] = item["id"]
    look = keep(client, [items["shirt"], items["jeans"], items["shoes"]])

    for _ in range(2):
        assert ids(wear(client, look).json()[0]) == ids(look)


def test_a_favorite_waits_for_the_laundry(client) -> None:
    look = keep(client, ids(look_at(client, TUESDAY, TUESDAY)))
    client.put(f"/api/items/{ids(look)[0]}/laundry", json={"in_laundry": True})

    assert wear(client, look).status_code == 409


def test_a_look_goes_when_its_top_is_deleted(client) -> None:
    look = keep(client, ids(look_at(client, TUESDAY, TUESDAY)))
    client.delete(f"/api/items/{ids(look)[0]}")

    assert client.get(URL).json() == []


def test_part_of_an_outfit_is_not_a_look(client) -> None:
    item_ids = ids(look_at(client, TUESDAY, TUESDAY))

    assert client.post(URL, json={"item_ids": item_ids[:1]}).status_code == 422


def test_favorites_are_private(client, sign_in) -> None:
    look = keep(client, ids(look_at(client, TUESDAY, TUESDAY)))
    alex = sign_in("alex")

    assert alex.get(URL).json() == []
    assert alex.post(URL, json={"item_ids": ids(look)}).status_code == 422
    assert wear(alex, look).status_code == 422
    alex.delete(f"{URL}/{look['id']}")

    sam = sign_in("sam")
    assert len(sam.get(URL).json()) == 1
    sam.delete(f"{URL}/{look['id']}")
    assert sam.get(URL).json() == []
