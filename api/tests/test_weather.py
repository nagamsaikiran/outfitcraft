from datetime import date

import pytest

from app import weather
from app.weather import WeatherUnavailable, forecast, summarize

TUESDAY, WEDNESDAY = date(2026, 12, 29), date(2026, 12, 30)


def hourly(**changed: list) -> dict:
    values = {
        "time": [f"{TUESDAY}T{hour:02}:00" for hour in range(24)],
        "apparent_temperature": [-20.0] * 8 + [5.0] * 6 + [9.0] * 7 + [-20.0] * 3,
        "rain": [0.0] * 24,
        "showers": [0.0] * 24,
        "snowfall": [0.0] * 24,
    }
    return {"hourly": values | changed}


def test_only_daytime_hours_count() -> None:
    day = summarize(hourly(rain=[5.0] * 8 + [0.5] * 4 + [0.0] * 12))[TUESDAY]

    assert (day.low, day.high) == (5, 9)
    assert day.rain == 2
    assert day.is_wet


def test_days_are_kept_apart() -> None:
    one = hourly()["hourly"]
    two = {name: values * 2 for name, values in one.items()}
    two["time"] = one["time"] + [
        moment.replace(str(TUESDAY), str(WEDNESDAY)) for moment in one["time"]
    ]
    two["snowfall"] = [0.0] * 24 + [1.0] * 24

    days = summarize({"hourly": two})

    assert [day.is_snowy for day in days.values()] == [False, True]
    assert list(days) == [TUESDAY, WEDNESDAY]


@pytest.mark.parametrize("fails", [False, True])
def test_the_service_is_asked_once(monkeypatch, fails: bool) -> None:
    requests = []

    def answer(*_: object, **parameters: object) -> dict:
        requests.append(parameters)
        if fails:
            raise WeatherUnavailable
        return hourly()

    monkeypatch.setattr(weather, "_get", answer)
    monkeypatch.setattr(weather, "_recent", {})

    for _ in range(3):
        try:
            assert TUESDAY in forecast(30.27, -97.74)
        except WeatherUnavailable:
            assert fails

    assert len(requests) == 1


@pytest.mark.parametrize(
    "answer", [{}, {"hourly": {}}, hourly(apparent_temperature=[None] * 24)]
)
def test_incomplete_forecast_is_reported(answer: dict) -> None:
    with pytest.raises(WeatherUnavailable):
        summarize(answer)
