from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import day_plans
from app.weather import Weather, WeatherUnavailable
from tests.conftest import add_item

MONDAY, TUESDAY, WEDNESDAY = "2026-12-28", "2026-12-29", "2026-12-30"


def add(client: TestClient, category: str, *occasions: str) -> dict:
    return add_item(
        client, category=category, occasions=occasions or ["casual", "office"]
    )


def look_at(client: TestClient, day: str, today: str = MONDAY) -> dict:
    week = client.get(f"/api/weeks/{today}").json()
    return next(outfit for outfit in week if outfit["day"] == day)


def change(client: TestClient, method: str, path: str, **body: object) -> dict:
    """Change Tuesday's outfit, with Tuesday as today."""
    answer = client.request(method, f"/api/weeks/{TUESDAY}/{path}", json=body or None)
    return answer.json()[0]


def ids(outfit: dict) -> list[str]:
    return [piece["item"]["id"] for piece in outfit["pieces"]]


def slots(outfit: dict) -> list[str]:
    return [piece["slot"] for piece in outfit["pieces"]]


@pytest.fixture
def client(sign_in) -> TestClient:
    client = sign_in("sam")
    for category in ("shirt", "shirt", "jeans", "trousers", "shoes"):
        add(client, category)
    return client


def test_week_stays_the_same_when_reopened(client) -> None:
    week = client.get(f"/api/weeks/{MONDAY}").json()

    assert [len(outfit["pieces"]) for outfit in week] == [3] * 7
    assert client.get(f"/api/weeks/{MONDAY}").json() == week


def test_office_days_come_from_preferences(client) -> None:
    preferences = client.get("/api/preferences").json() | {"office_days": [0]}
    client.put("/api/preferences", json=preferences)

    assert look_at(client, MONDAY)["occasion"] == "office"
    assert look_at(client, TUESDAY)["occasion"] == "casual"


def test_outfits_differ_while_there_are_new_combinations(client) -> None:
    week = client.get(f"/api/weeks/{MONDAY}").json()

    looks = {tuple(ids(outfit)[:2]) for outfit in week[:4]}

    assert len(looks) == 4


def test_week_says_when_to_wash(client) -> None:
    """Two shirts last two days, and jeans and trousers last longer."""
    week = client.get(f"/api/weeks/{MONDAY}").json()

    washing = [
        [p["item"]["category"] for p in outfit["pieces"] if p["wash_first"]]
        for outfit in week[:3]
    ]

    assert washing == [[], [], ["shirt"]]


def test_later_choice_is_saved_for_its_day(client) -> None:
    shirt = ids(look_at(client, TUESDAY, today=TUESDAY))[0]

    client.put(f"/api/weeks/{TUESDAY}/{WEDNESDAY}/swap", json={"item_id": shirt})

    today, tomorrow = client.get(f"/api/weeks/{TUESDAY}").json()[:2]
    assert ids(tomorrow)[0] == shirt
    assert ids(today)[0] != shirt
    assert not any(piece["wash_first"] for piece in tomorrow["pieces"])


def test_another_suggestion_is_different(client) -> None:
    first = look_at(client, TUESDAY, today=TUESDAY)
    second = change(client, "POST", f"{TUESDAY}/another")

    assert ids(first)[:2] != ids(second)[:2]


def test_suggestions_start_over_when_they_run_out(client) -> None:
    looks = [
        tuple(ids(change(client, "POST", f"{TUESDAY}/another"))[:2]) for _ in range(8)
    ]

    assert len(set(looks)) == 4


def test_swapped_piece_is_kept(client) -> None:
    outfit = look_at(client, TUESDAY, today=TUESDAY)
    options = client.get(f"/api/weeks/{TUESDAY}/{TUESDAY}/options/top").json()
    others = [option["item"]["id"] for option in options]
    assert not set(others) & set(ids(outfit))

    change(client, "PUT", f"{TUESDAY}/swap", item_id=others[0])

    kept = look_at(client, TUESDAY, today=TUESDAY)
    assert ids(kept) == [others[0], *ids(outfit)[1:]]


def test_wearing_sends_the_shirt_to_the_laundry_but_not_the_jeans(client) -> None:
    worn = change(client, "PUT", "worn", worn=True)

    in_laundry = {
        piece["item"]["category"]: piece["item"]["in_laundry"]
        for piece in worn["pieces"]
    }
    assert in_laundry.pop("shirt") is True
    assert not any(in_laundry.values())
    another = client.post(f"/api/weeks/{TUESDAY}/{TUESDAY}/another")
    assert another.status_code == 409


def test_worn_by_mistake_can_be_undone(client) -> None:
    before = look_at(client, TUESDAY, today=TUESDAY)
    for worn in (True, True, False):
        after = change(client, "PUT", "worn", worn=worn)

    assert after == before


def test_marking_today_as_worn_leaves_the_plan_alone(client) -> None:
    before = client.get(f"/api/weeks/{TUESDAY}").json()
    after = client.put(f"/api/weeks/{TUESDAY}/worn", json={"worn": True}).json()

    assert [ids(outfit) for outfit in after] == [ids(outfit) for outfit in before]


def test_finished_laundry_makes_clothes_available(client) -> None:
    change(client, "PUT", "worn", worn=True)

    client.post("/api/laundry/done")

    assert not any(i["in_laundry"] for i in client.get("/api/items").json())


def test_outfit_changes_when_a_piece_goes_to_the_laundry(client) -> None:
    shirt = ids(look_at(client, TUESDAY, today=TUESDAY))[0]

    client.put(f"/api/items/{shirt}/laundry", json={"in_laundry": True})

    assert shirt not in ids(look_at(client, TUESDAY, today=TUESDAY))
    swap = client.put(f"/api/weeks/{TUESDAY}/{TUESDAY}/swap", json={"item_id": shirt})
    assert swap.status_code == 422


@pytest.mark.parametrize("chosen", [False, True])
def test_clothes_that_do_not_fit_are_left_out(client, chosen: bool) -> None:
    outfit = look_at(client, TUESDAY, today=TUESDAY)
    shirt = outfit["pieces"][0]["item"]
    swap = f"/api/weeks/{TUESDAY}/{TUESDAY}/swap"
    if chosen:
        client.put(swap, json={"item_id": shirt["id"]})

    client.put(f"/api/items/{shirt['id']}", json=shirt | {"fit": "tight"})

    week = client.get(f"/api/weeks/{TUESDAY}").json()
    assert all(len(outfit["pieces"]) == 3 for outfit in week)
    assert not any(shirt["id"] in ids(outfit) for outfit in week)
    assert client.put(swap, json={"item_id": shirt["id"]}).status_code == 422


def test_worn_outfit_still_shows_a_piece_that_did_not_fit(client) -> None:
    worn = change(client, "PUT", "worn", worn=True)
    shirt = worn["pieces"][0]["item"]

    client.put(f"/api/items/{shirt['id']}", json=shirt | {"fit": "tight"})

    assert shirt["id"] in ids(look_at(client, TUESDAY, today=TUESDAY))


def test_only_the_coming_week_can_be_changed(client) -> None:
    answer = client.post(f"/api/weeks/{TUESDAY}/{MONDAY}/another")

    assert answer.status_code == 404


def test_missing_clothes_are_named(sign_in) -> None:
    client = sign_in("sam")
    add(client, "shirt")

    outfit = look_at(client, TUESDAY)

    assert outfit["pieces"] == []
    assert outfit["missing"] == ["bottom"]


@pytest.mark.parametrize("fails", [False, True])
def test_forecast_is_used_when_there_is_one(client, monkeypatch, fails: bool) -> None:
    def forecast(*_: object) -> dict[date, Weather]:
        if fails:
            raise WeatherUnavailable
        return {date.fromisoformat(TUESDAY): Weather(low=4, high=9, rain=0, snow=0)}

    monkeypatch.setattr(day_plans, "forecast", forecast)
    place = {"place": "Austin", "latitude": 30.27, "longitude": -97.74}
    preferences = client.get("/api/preferences").json() | place
    client.put("/api/preferences", json=preferences)

    week = client.get(f"/api/weeks/{MONDAY}").json()

    assert [outfit["weather"] is None for outfit in week[:3]] == [True, fails, True]
    assert all(len(outfit["pieces"]) == 3 for outfit in week)


def test_people_only_get_their_own_clothes(client, sign_in) -> None:
    item_id = ids(look_at(client, TUESDAY, today=TUESDAY))[0]
    other = sign_in("alex")

    swap = other.put(f"/api/weeks/{TUESDAY}/{TUESDAY}/swap", json={"item_id": item_id})
    laundry = other.put(f"/api/items/{item_id}/laundry", json={"in_laundry": True})

    assert look_at(other, TUESDAY)["pieces"] == []
    assert swap.status_code == 422
    assert laundry.status_code == 404


def test_a_dress_can_replace_a_top_and_bottom(client) -> None:
    dress = add(client, "dress")

    outfit = change(client, "PUT", f"{TUESDAY}/swap", item_id=dress["id"])

    assert [piece["slot"] for piece in outfit["pieces"]] == ["dress", "shoes"]
    assert outfit["missing"] == []


def test_a_day_can_ignore_the_weather(client, monkeypatch) -> None:
    cold = Weather(low=1, high=4, rain=0, snow=0)
    monkeypatch.setattr(day_plans, "forecast", lambda *_: {date(2026, 12, 29): cold})
    place = {"place": "Austin", "latitude": 30.27, "longitude": -97.74}
    preferences = client.get("/api/preferences").json() | place
    client.put("/api/preferences", json=preferences)
    add(client, "jacket")

    assert "jacket" in slots(look_at(client, TUESDAY))
    outfit = change(client, "PUT", f"{TUESDAY}/for-weather", for_weather=False)
    assert "jacket" not in slots(outfit)
    assert "A coat for outdoors" in outfit["also"]

    client.put("/api/preferences", json=preferences | {"for_weather": False})
    assert not look_at(client, WEDNESDAY)["for_weather"]
    outfit = change(client, "PUT", f"{TUESDAY}/for-weather", for_weather=True)
    assert "jacket" in slots(outfit)


def test_a_jacket_for_the_weather_is_kept_out_of_the_look(client, monkeypatch) -> None:
    cold = Weather(low=8, high=12, rain=0, snow=0)
    monkeypatch.setattr(day_plans, "forecast", lambda *_: {date(2026, 12, 29): cold})
    place = {"place": "Austin", "latitude": 30.27, "longitude": -97.74}
    client.put("/api/preferences", json=client.get("/api/preferences").json() | place)
    jacket = add(client, "jacket")

    def jacket_in(outfit: dict) -> list[bool]:
        return [p["outside"] for p in outfit["pieces"] if p["slot"] == "jacket"]

    suggested = look_at(client, TUESDAY, today=TUESDAY)
    assert jacket_in(suggested) == [True]

    without = change(client, "DELETE", f"{TUESDAY}/jacket")
    assert jacket_in(without) == []
    assert not any("jacket" in reason for reason in without["reasons"])

    added = change(client, "PUT", f"{TUESDAY}/swap", item_id=jacket["id"])
    assert jacket_in(added) == [False]
    assert jacket_in(look_at(client, TUESDAY, today=TUESDAY)) == [False]

    look = [p["item"]["id"] for p in suggested["pieces"] if not p["outside"]]
    again = change(client, "PUT", f"{TUESDAY}/look", item_ids=look)
    assert jacket_in(again) == [True]

    another = change(client, "POST", f"{TUESDAY}/another")
    assert jacket_in(another) == [True]


def test_a_jacket_can_be_added_on_a_mild_day(client) -> None:
    jacket = add(client, "jacket")
    assert "jacket" not in slots(look_at(client, TUESDAY, today=TUESDAY))
    options = client.get(f"/api/weeks/{TUESDAY}/{TUESDAY}/options/jacket").json()
    assert [option["item"]["id"] for option in options] == [jacket["id"]]

    outfit = change(client, "PUT", f"{TUESDAY}/swap", item_id=jacket["id"])

    piece = next(p for p in outfit["pieces"] if p["slot"] == "jacket")
    assert not piece["outside"]
    assert not piece["carry"]
