"""Finds a place from what someone types, even half a name or a misspelled one.

`places.tsv.gz` lists the world's towns of 5,000 people or more, from GeoNames
(https://www.geonames.org), largest first. Smaller places, parks and postal codes
come from Open-Meteo.
"""

import gzip
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process

from app.weather import Place, WeatherUnavailable, search_places

TOWNS_FILE = Path(__file__).parent / "places.tsv.gz"
MOST_RESULTS = 6

# How well a name matches. Population adds up to about 22, so that a big city
# with a typing mistake comes before a village that is spelled exactly like it.
EXACT, AREA, STARTS, HAS_WORD = 30, 26, 24, 18
POPULATION_WEIGHT = 3
WELL_KNOWN = STARTS + POPULATION_WEIGHT * 5
# Guesses are left out below this, or when another one is this much closer.
LEAST_SIMILAR, CLOSER_BY = 70, 12
SHORTEST_GUESS = 4
# Suggestions appear while someone types, so they cannot wait long.
TIMEOUT_SECONDS = 3

SHORT_WORDS = {"saint": "st", "fort": "ft", "mount": "mt"}
OTHER_NAMES = {
    "usa": "unitedstates",
    "america": "unitedstates",
    "uk": "unitedkingdom",
    "england": "unitedkingdom",
    "uae": "unitedarabemirates",
}


@dataclass(frozen=True)
class Towns:
    """Every town, in the order of the file. Names are in plain letters."""

    lines: list[str]
    names: list[str]
    spaced_names: list[str]
    # Towns by another name they go by, and by their region or country.
    by_other_name: dict[str, list[int]]
    by_area: dict[str, list[int]]
    size: np.ndarray

    def place(self, number: int) -> Place:
        name, region, _, country, _, latitude, longitude, *_ = self.lines[number].split(
            "\t"
        )
        return Place(
            name=", ".join(dict.fromkeys(filter(None, (name, region, country)))),
            latitude=float(latitude),
            longitude=float(longitude),
        )


@cache
def _towns() -> Towns:
    lines = gzip.decompress(TOWNS_FILE.read_bytes()).decode().split("\n")
    spaced_names, population = [], []
    by_other_name, by_area = defaultdict(list), defaultdict(list)
    plain = cache(_plain)
    for number, line in enumerate(lines):
        name, region, code, country, country_code, _, _, people, others = line.split(
            "\t"
        )
        spaced_names.append(_plain(name))
        population.append(int(people))
        for other in others.split():
            by_other_name[other].append(number)
        areas = {plain(area) for area in (region, code, country, country_code)}
        for area in areas - {""}:
            by_area[area.replace(" ", "")].append(number)
    return Towns(
        lines=lines,
        names=[name.replace(" ", "") for name in spaced_names],
        spaced_names=spaced_names,
        by_other_name=dict(by_other_name),
        by_area=dict(by_area),
        size=POPULATION_WEIGHT * np.log10(np.array(population) + 1),
    )


def find(text: str) -> list[Place]:
    """Return the most likely places, best first."""
    if any(letter.isdigit() for letter in text):
        return search_places(text, TIMEOUT_SECONDS)

    numbers, certain = _find_towns(text)
    towns = [_towns().place(number) for number in numbers]
    if certain:
        return towns
    # Nothing is spelled like this, so it may be a place too small for the list.
    try:
        smaller = search_places(_with_comma(text), TIMEOUT_SECONDS)
    except WeatherUnavailable:
        if not towns:
            raise
        smaller = []
    typed = _plain(text) + " "
    same = [p for p in smaller if typed.startswith(_plain(p.name.split(",")[0]) + " ")]
    others = [place for place in smaller if place not in same]
    return [*same, *towns, *others][:MOST_RESULTS]


def _find_towns(text: str) -> tuple[list[int], bool]:
    """Return the best towns, and whether any has the name as it was typed."""
    words = _plain(text).split()
    if not words:
        return [], False
    scores = _score(words)
    if not scores.any() and (split := _split_area(words)):
        name, area = split
        in_area = np.zeros(len(scores), dtype=bool)
        in_area[_towns().by_area[area]] = True
        scores = _score(name) * in_area
    certain = scores.any()
    # A small town can share its name with a misspelled city.
    if not certain or scores.max() < WELL_KNOWN:
        scores = np.maximum(scores, _score_guesses("".join(words)))
    best = np.argsort(-scores, kind="stable")[:MOST_RESULTS]
    return [int(number) for number in best if scores[number] > 0], bool(certain)


def _score(words: list[str]) -> np.ndarray:
    """Score the towns whose name or area matches as it was typed."""
    towns = _towns()
    text, spaced = "".join(words), " " + " ".join(words)
    match = np.zeros(len(towns.names))

    if len(text) > 2:
        match[[n for n, name in enumerate(towns.spaced_names) if spaced in name]] = (
            HAS_WORD
        )
    match[[n for n, name in enumerate(towns.names) if name.startswith(text)]] = STARTS
    match[towns.by_area.get(OTHER_NAMES.get(text, text), [])] = AREA
    match[towns.by_other_name.get(text, [])] = EXACT
    match[[n for n, name in enumerate(towns.names) if name == text]] = EXACT
    return np.where(match > 0, match + towns.size, 0)


def _score_guesses(text: str) -> np.ndarray:
    """Score the towns that are spelled almost like this, or start that way."""
    towns = _towns()
    if len(text) < SHORTEST_GUESS:
        return np.zeros(len(towns.names))
    starts = [name[: len(text) + 1] for name in towns.names]
    similar = process.cdist(
        [text], starts, scorer=fuzz.ratio, score_cutoff=LEAST_SIMILAR
    )[0]
    for group in (towns.by_other_name, towns.by_area):
        closest = process.extractOne(
            text, group.keys(), scorer=fuzz.ratio, score_cutoff=LEAST_SIMILAR + 5
        )
        if closest:
            name, likeness, _ = closest
            similar[group[name]] = np.maximum(similar[group[name]], likeness)
    similar[similar < similar.max() - CLOSER_BY] = 0
    return np.where(similar > 0, STARTS - (100 - similar) / 2 + towns.size, 0)


def _split_area(words: list[str]) -> tuple[list[str], str] | None:
    """Split "salt lake city utah" into the name and the area it is in."""
    for cut in range(1, len(words)):
        area = "".join(words[cut:])
        area = OTHER_NAMES.get(area, area)
        if area in _towns().by_area:
            return words[:cut], area
    return None


def _with_comma(text: str) -> str:
    """Write a name and its area the way Open-Meteo reads them."""
    words = text.replace(",", " ").split()
    split = _split_area(_plain(text).split())
    if split is None or len(words) != len(_plain(text).split()):
        return text
    cut = len(split[0])
    return f"{' '.join(words[:cut])}, {' '.join(words[cut:])}"


def _plain(text: str) -> str:
    """Return lowercase words without accents or punctuation."""
    if not text.isascii():
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))
    return " ".join(SHORT_WORDS.get(word, word) for word in words)
