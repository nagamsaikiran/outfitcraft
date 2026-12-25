from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from tests.test_day_plans import add, ids

TODAY = datetime.now(UTC).date()


@pytest.fixture
def client(sign_in) -> TestClient:
    client = sign_in("sam")
    for category in ("shirt", "jeans", "shoes", "shoes"):
        add(client, category)
    return client


def wear(client: TestClient, day: date, worn: bool = True) -> list[str]:
    client.post("/api/laundry/done")
    week = client.put(f"/api/weeks/{day}/worn", json={"worn": worn}).json()
    return ids(week[0])


def insights(client: TestClient, today: date = TODAY) -> dict:
    return client.get(f"/api/insights/{today}").json()


def test_wears_are_counted_from_worn_outfits(client) -> None:
    wear(client, TODAY - timedelta(days=1))
    item_ids = wear(client, TODAY)

    found = insights(client)

    assert (found["outfits_worn"], found["items"]) == (2, 4)
    shirt = next(u for u in found["most_worn"] if u["item"]["id"] == item_ids[0])
    assert shirt["wears"] == 2
    assert shirt["last_worn"] == TODAY.isoformat()


def test_undone_wear_is_not_counted(client) -> None:
    wear(client, TODAY)
    wear(client, TODAY, worn=False)

    assert insights(client)["most_worn"] == []


def test_price_is_shared_over_the_wears(client) -> None:
    for item in client.get("/api/items").json():
        client.put(f"/api/items/{item['id']}", json=item | {"price": 30})
    wear(client, TODAY - timedelta(days=1))
    wear(client, TODAY)

    costs = insights(client)["costs"]

    assert costs[0]["cost_per_wear"] == 15
    assert all(use["wears"] for use in costs)


def test_clothes_unworn_for_half_a_year_are_listed(client) -> None:
    everything = {item["id"] for item in client.get("/api/items").json()}
    wear(client, TODAY)
    half_a_year_later = TODAY + timedelta(days=183)

    assert insights(client)["unworn"] == []
    unworn = insights(client, half_a_year_later)["unworn"]
    assert {use["item"]["id"] for use in unworn} == everything

    worn_again = wear(client, TODAY + timedelta(days=150))
    unworn = insights(client, half_a_year_later)["unworn"]
    assert {use["item"]["id"] for use in unworn} == everything - set(worn_again)


def test_clothes_that_do_not_fit_are_not_called_unworn(client) -> None:
    for item in client.get("/api/items").json():
        client.put(f"/api/items/{item['id']}", json=item | {"fit": "tight"})

    assert insights(client, TODAY + timedelta(days=400))["unworn"] == []


def test_insights_are_private(client, sign_in) -> None:
    wear(client, TODAY)

    assert insights(sign_in("alex"))["outfits_worn"] == 0
