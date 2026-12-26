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


def stop(place: str, day: int, latitude: float = 25.77) -> dict:
    """Arrive at a place some days after the trip starts."""
    return {
        "place": place,
        "latitude": latitude,
        "longitude": -80.19,
        "first_day": (SUNDAY + timedelta(days=day)).isoformat(),
    }


def plan_trip(client: TestClient, days: int = 5, **details: object) -> dict:
    trip = {
        "stops": [stop("Miami, Florida, United States", 0)],
        "last_day": (SUNDAY + timedelta(days=days - 1)).isoformat(),
        "activities": [],
        "has_laundry": False,
        "for_weather": True,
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


def test_each_stop_has_its_own_weather(client, monkeypatch) -> None:
    def weather_at(latitude: float, _: float) -> dict[date, Weather]:
        weather = WARM if latitude == 34 else COLD
        return {SUNDAY + timedelta(days=n): weather for n in range(9)}

    monkeypatch.setattr(trips, "forecast", weather_at)
    stops = [
        stop("Los Angeles", 0, latitude=34),
        stop("Moab", 2, latitude=39),
        stop("Los Angeles", 4, latitude=34),
    ]
    trip = plan_trip(client, stops=stops)

    assert [(day["place"], day["weather"]["high"]) for day in trip["days"]] == [
        ("Los Angeles", 27),
        ("Los Angeles", 27),
        ("Moab", 3),
        ("Moab", 3),
        ("Los Angeles", 27),
    ]
    assert {"Sunscreen", "Gloves and a scarf"} <= set(things(trip))


def test_stops_must_follow_each_other(client) -> None:
    trip = plan_trip(client)

    for days in ([0, 0], [2, 1], [0, 9]):
        stops = [stop("Moab", day) for day in days]
        answer = client.post("/api/trips", json=trip | {"stops": stops})
        assert answer.status_code == 422


def test_a_changed_route_keeps_what_is_packed(client) -> None:
    trip = plan_trip(client)
    url = f"/api/trips/{trip['id']}"
    client.put(url, json={"occasions": {}, "packed": ["Comb"]})

    stops = [*trip["stops"], stop("Moab", 3)]
    client.put(f"{url}/details", json=trip | {"stops": stops})

    changed = client.get(url).json()
    assert [day["place"] for day in changed["days"]][-2:] == ["Moab", "Moab"]
    assert changed["packed"] == ["Comb"]


def test_a_trip_can_ignore_the_weather(client) -> None:
    add(client, "jacket")

    for for_weather in (True, False):
        trip = plan_trip(client, for_weather=for_weather)
        worn = {piece["slot"] for day in trip["days"] for piece in day["pieces"]}
        assert ("jacket" in worn) == for_weather
        assert ("A warm coat" in things(trip)) != for_weather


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
    stops = [
        {"city": "Los Angeles", "first_day": "2027-01-10"},
        {"city": "Utah", "first_day": None},
    ]
    model = {"answer": {"stops": stops, "last_day": None, "activities": []}}

    def post(url: str, **_: object) -> httpx2.Response:
        body = {"result": {"response": model["answer"]}}
        return httpx2.Response(200, json=body, request=httpx2.Request("POST", url))

    monkeypatch.setattr(cloudflare.httpx2, "post", post)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token")
    return model


def test_sentence_becomes_answers(client, model) -> None:
    sentence = {"text": "LA from Jan 10, then Utah", "today": "2026-12-24"}

    answers = client.post("/api/trips/read", json=sentence).json()

    assert answers == {
        "stops": model["answer"]["stops"],
        "last_day": None,
        "activities": [],
    }


@pytest.mark.parametrize("answer", ["I like trips!", {"last_day": "soon"}, None])
def test_nonsense_from_the_model_is_not_passed_on(client, model, answer) -> None:
    model["answer"] = answer
    sentence = {"text": "Somewhere nice", "today": "2026-12-24"}

    assert client.post("/api/trips/read", json=sentence).status_code == 503
