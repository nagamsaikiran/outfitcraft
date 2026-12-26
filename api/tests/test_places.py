import pytest

from app import places
from app.weather import Place, WeatherUnavailable

SPRINGDALE = Place("Springdale, Utah, United States", 37.19, -113.0)


@pytest.fixture
def asked(monkeypatch) -> list[str]:
    """Stands in for Open-Meteo, and keeps what it was asked."""
    asked = []

    def search(name: str, timeout: float) -> list[Place]:
        asked.append(name)
        return [SPRINGDALE] if "pringdale" in name else []

    monkeypatch.setattr(places, "search_places", search)
    return asked


@pytest.mark.parametrize(
    ("typed", "first"),
    [
        ("losange", "Los Angeles, California"),
        ("los angles", "Los Angeles, California"),
        ("pitsburgh", "Pittsburgh, Pennsylvania"),
        ("san fransico", "San Francisco, California"),
        ("salt lake", "Salt Lake City, Utah"),
        ("Utah", "Salt Lake City, Utah"),
        ("paris tx", "Paris, Texas"),
        ("Paris, France", "Paris, Île-de-France"),
        ("vegas", "Las Vegas, Nevada"),
        ("NYC", "New York City, New York"),
        ("bombay", "Mumbai, Maharashtra"),
        ("saint louis", "St. Louis, Missouri"),
        ("koln", "Köln, North Rhine-Westphalia"),
    ],
)
def test_the_likely_place_comes_first(asked, typed: str, first: str) -> None:
    assert places.find(typed)[0].name.startswith(first)


def test_small_places_come_from_open_meteo(asked) -> None:
    assert places.find("springdale utah")[0] == SPRINGDALE
    assert asked == ["springdale, utah"]


def test_well_known_places_need_no_request(asked) -> None:
    places.find("Los Angeles")

    assert asked == []


def test_guesses_still_work_without_open_meteo(monkeypatch) -> None:
    def fail(*_: object) -> None:
        raise WeatherUnavailable

    monkeypatch.setattr(places, "search_places", fail)

    assert places.find("chicgo")[0].name.startswith("Chicago")
    with pytest.raises(WeatherUnavailable):
        places.find("15213")
