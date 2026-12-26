"""Forecasts and place search from Open-Meteo (https://open-meteo.com)."""

import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"
TIMEOUT_SECONDS = 8
CACHE_SECONDS = 1800
RETRY_SECONDS = 120

# The hours people are usually out, so a cold night does not count.
DAY_STARTS, DAY_ENDS = 8, 20


class WeatherUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Weather:
    """One day outdoors: felt temperatures in °C, rain in mm, snow in cm."""

    low: float
    high: float
    rain: float
    snow: float

    @property
    def is_wet(self) -> bool:
        return self.rain >= 1

    @property
    def is_snowy(self) -> bool:
        return self.snow >= 0.5


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float


# Forecasts by place, with the time they expire. None records a failure.
_recent: dict[tuple[float, float], tuple[float, dict[date, Weather] | None]] = {}

HOURLY = "apparent_temperature,rain,showers,snowfall"


def forecast(latitude: float, longitude: float) -> dict[date, Weather]:
    """Return the coming two weeks, with yesterday for places a day behind."""
    place = round(latitude, 2), round(longitude, 2)
    expires, days = _recent.get(place, (0.0, None))
    if expires <= time.monotonic():
        try:
            days, keep = _load_forecast(*place), CACHE_SECONDS
        except WeatherUnavailable:
            days, keep = None, RETRY_SECONDS
        _recent[place] = time.monotonic() + keep, days
    if days is None:
        raise WeatherUnavailable
    return days


def _load_forecast(latitude: float, longitude: float) -> dict[date, Weather]:
    answer = _get(
        FORECAST_URL,
        TIMEOUT_SECONDS,
        latitude=latitude,
        longitude=longitude,
        hourly=HOURLY,
        past_days=1,
        forecast_days=16,
        timezone="auto",
    )
    return summarize(answer)


@lru_cache(maxsize=256)
def a_year_earlier(
    latitude: float, longitude: float, first: date, last: date
) -> dict[date, Weather]:
    """Return last year's weather, as a guess for days without a forecast yet."""
    year = timedelta(days=364)
    answer = _get(
        ARCHIVE_URL,
        TIMEOUT_SECONDS,
        latitude=latitude,
        longitude=longitude,
        # The archive has no separate showers: its rain includes them.
        hourly="apparent_temperature,rain,snowfall",
        start_date=(first - year).isoformat(),
        end_date=(last - year).isoformat(),
        timezone="auto",
    )
    return {day + year: weather for day, weather in summarize(answer).items()}


def summarize(answer: dict) -> dict[date, Weather]:
    """Reduce an hourly forecast to what matters for clothes on each day."""
    try:
        hourly = answer["hourly"]
        hours_out = defaultdict(list)
        for hour, moment in enumerate(map(datetime.fromisoformat, hourly["time"])):
            if DAY_STARTS <= moment.hour <= DAY_ENDS:
                hours_out[moment.date()].append(hour)

        def values(name: str, day: date) -> list[float]:
            if name not in hourly:
                return []
            readings = hourly[name]
            return [readings[h] for h in hours_out[day] if readings[h] is not None]

        days = {
            day: Weather(
                low=min(felt),
                high=max(felt),
                rain=sum(values("rain", day)) + sum(values("showers", day)),
                snow=sum(values("snowfall", day)),
            )
            for day in hours_out
            if (felt := values("apparent_temperature", day))
        }
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise WeatherUnavailable from error
    if not days:
        raise WeatherUnavailable
    return days


def search_places(name: str, timeout: float = TIMEOUT_SECONDS) -> list[Place]:
    answer = _get(SEARCH_URL, timeout, name=name, count=6)
    return [
        Place(
            name=", ".join(
                dict.fromkeys(
                    result[part]
                    for part in ("name", "admin1", "country")
                    if result.get(part)
                )
            ),
            latitude=result["latitude"],
            longitude=result["longitude"],
        )
        for result in answer.get("results", [])
    ]


def _get(url: str, timeout: float, **parameters: str | float) -> dict:
    query = urllib.parse.urlencode(parameters)
    try:
        with urllib.request.urlopen(f"{url}?{query}", timeout=timeout) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise WeatherUnavailable from error
