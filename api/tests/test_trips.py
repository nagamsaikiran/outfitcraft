from datetime import date, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import cloudflare, trips
from app.weather import Weather, WeatherUnavailable
from tests.test_day_plans import add

SUNDAY = date(2027, 1, 10)
WARM = Weather(low=20, high=27, rain=0, snow=0)
COLD = Weather(low=-2, high=3, rain=0, snow=0)


@pytest.fixture
def client(sign_in, monkeypatch) -> TestClient:
    monkeypatch.setattr(trips, "forecast", lambda *_: {SUNDAY: WARM})
    monkeypatch.setattr(
        trips,
        "a_year_earlier",
        lambda *_: {SUNDAY + timedelta(days=n): COLD for n in range(9)},
    )
    client = sign_in("sam")
    for category in ("shirt", "shirt", "jeans", "trousers", "shoes", "shoes"):
        add(client, category)
    return client


def plan_trip(client: TestClient, days: int = 5, **details: object) -> dict:
    trip = {
        "place": "Miami, Florida, United States",
        "latitude": 25.77,
        "longitude": -80.19,
        "first_day": SUNDAY.isoformat(),
        "last_day": (SUNDAY + timedelta(days=days - 1)).isoformat(),
        "activities": [],
        "has_laundry": False,
    }
    answer = client.post("/api/trips", json=trip | details)
    assert answer.status_code == 201
    return client.get(f"/api/trips/{answer.json()['id']}").json()


def things(trip: dict) -> list[str]:
    return [thing for group in trip["packing"] for thing in group["things"]]


def test_every_day_has_an_outfit_from_the_packed_clothes(client) -> None:
    trip = plan_trip(client)

    worn = {p["item"]["id"] for day in trip["days"] for p in day["pieces"]}

    assert [len(day["pieces"]) for day in trip["days"]] == [3] * 5
    assert worn == {item["id"] for item in trip["clothes"]}


def test_clothes_that_do_not_fit_stay_home(client) -> None:
    shirt = next(c for c in plan_trip(client)["clothes"] if c["category"] == "shirt")

    client.put(f"/api/items/{shirt['id']}", json=shirt | {"fit": "loose"})

    assert shirt["id"] not in {item["id"] for item in plan_trip(client)["clothes"]}


def test_one_pair_of_shoes_is_enough(client) -> None:
    shoes = [c for c in plan_trip(client)["clothes"] if c["category"] == "shoes"]

    assert len(shoes) == 1


def test_days_follow_the_activities(client) -> None:
    trip = plan_trip(client, activities=["work", "celebration", "beach"])

    occasions = [day["occasion"] for day in trip["days"]]

    assert occasions == ["casual", "office", "festive", "office", "office"]
    assert {"Swimwear", "Laptop and charger", "Sunscreen"} <= set(things(trip))


def test_days_past_the_forecast_use_last_year(client) -> None:
    days = plan_trip(client)["days"]

    assert [day["weather_is_estimate"] for day in days] == [False] + [True] * 4
    assert days[0]["weather"]["high"] == 27
    assert days[1]["weather"]["high"] == 3


def test_trip_works_without_any_weather(client, monkeypatch) -> None:
    def fail(*_: object) -> None:
        raise WeatherUnavailable

    monkeypatch.setattr(trips, "forecast", fail)
    monkeypatch.setattr(trips, "a_year_earlier", fail)

    assert all(day["weather"] is None for day in plan_trip(client)["days"])


def test_laundry_on_the_way_means_packing_less(client) -> None:
    without = plan_trip(client, days=9)
    with_laundry = plan_trip(client, days=9, has_laundry=True)

    assert "Socks, 9 pairs" in things(without)
    assert "Socks, 5 pairs" in things(with_laundry)


def test_changes_are_kept(client) -> None:
    trip = plan_trip(client)
    changes = {"occasions": {str(SUNDAY): "office"}, "packed": ["Comb"]}

    client.put(f"/api/trips/{trip['id']}", json=changes)

    saved = client.get(f"/api/trips/{trip['id']}").json()
    assert saved["days"][0]["occasion"] == "office"
    assert saved["packed"] == ["Comb"]


@pytest.mark.parametrize("days", [0, 31])
def test_impossible_dates_are_refused(client, days: int) -> None:
    trip = plan_trip(client)
    trip["last_day"] = str(SUNDAY + timedelta(days=days - 1))

    assert client.post("/api/trips", json=trip).status_code == 422


def test_people_only_see_their_own_trips(client, sign_in) -> None:
    trip = plan_trip(client)
    other = sign_in("alex")

    assert other.get("/api/trips").json() == []
    assert other.get(f"/api/trips/{trip['id']}").status_code == 404
    assert other.delete(f"/api/trips/{trip['id']}").status_code == 404


@pytest.fixture
def model(monkeypatch) -> dict:
    """Stands in for the language model. Its answer can be changed."""
    model = {"answer": {"city": "Miami", "first_day": "2027-01-10", "last_day": None}}

    def post(url: str, **_: object) -> httpx2.Response:
        body = {"result": {"response": model["answer"]}}
        return httpx2.Response(200, json=body, request=httpx2.Request("POST", url))

    monkeypatch.setattr(cloudflare.httpx2, "post", post)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    return model


def test_sentence_becomes_answers(client, model) -> None:
    sentence = {"text": "Miami from Jan 10", "today": "2026-12-24"}

    answers = client.post("/api/trips/read", json=sentence).json()

    assert answers == {
        "city": "Miami",
        "first_day": "2027-01-10",
        "last_day": None,
        "activities": [],
    }


@pytest.mark.parametrize("answer", ["I like trips!", {"first_day": "soon"}, None])
def test_nonsense_from_the_model_is_not_passed_on(client, model, answer) -> None:
    model["answer"] = answer
    sentence = {"text": "Somewhere nice", "today": "2026-12-24"}

    assert client.post("/api/trips/read", json=sentence).status_code == 503
