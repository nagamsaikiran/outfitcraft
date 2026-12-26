"""Plans outfits and a packing list for a trip."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from app import cloudflare, outfits
from app.auth import CurrentUserId
from app.items import ItemView
from app.laundry import is_dirty_after
from app.models import Activity, Item, Occasion, Trip
from app.outfits import Day, Outfit, Slot
from app.packing import DAYS_BETWEEN_WASHES, basics
from app.storage import DatabaseSession
from app.trip_reader import TripAnswers, read_trip
from app.weather import Weather, WeatherUnavailable, a_year_earlier, forecast

LONGEST_TRIP = 30
MOST_STOPS = 12
ONE_DAY = timedelta(days=1)

# One of each is enough for a trip, as long as it suits the occasion.
PACKED_ONCE = (Slot.JACKET, Slot.SHOES, Slot.SWEATER)

router = APIRouter(prefix="/api/trips", tags=["trips"])


class Stop(BaseModel):
    """A place on the way, from the day of arrival until the next stop."""

    place: str = Field(min_length=1, max_length=200)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    first_day: date


class TripDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stops: list[Stop] = Field(min_length=1, max_length=MOST_STOPS)
    last_day: date
    activities: list[Activity]
    has_laundry: bool
    for_weather: bool

    @model_validator(mode="after")
    def dates_are_in_order(self) -> Self:
        arrivals = [stop.first_day for stop in self.stops]
        if any(later <= earlier for earlier, later in pairwise(arrivals)):
            raise ValueError("Each stop must start after the one before it.")
        if not arrivals[-1] <= self.last_day < arrivals[0] + LONGEST_TRIP * ONE_DAY:
            raise ValueError("The last day must follow the first within 30 days.")
        return self


class TripSummary(TripDetails):
    id: str


class TripPiece(BaseModel):
    slot: Slot
    item: ItemView
    outside: bool


class TripDay(BaseModel):
    day: date
    place: str
    occasion: Occasion
    weather: Weather | None
    weather_is_estimate: bool
    pieces: list[TripPiece]


class PackingGroup(BaseModel):
    title: str
    things: list[str]


class TripPlan(TripSummary):
    days: list[TripDay]
    clothes: list[ItemView]
    packing: list[PackingGroup]
    packed: list[str]


class Sentence(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    today: date


class TripChanges(BaseModel):
    occasions: dict[date, Occasion]
    packed: list[str]


@dataclass(frozen=True)
class Stay:
    """Where someone is on one day, and the weather there."""

    place: str
    weather: Weather | None
    is_estimate: bool


def own_trip(trip_id: str, user_id: CurrentUserId, session: DatabaseSession) -> Trip:
    trip = session.get(Trip, trip_id)
    if trip is None or trip.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trip not found.")
    return trip


OwnTrip = Annotated[Trip, Depends(own_trip)]


@router.get("")
def list_trips(user_id: CurrentUserId, session: DatabaseSession) -> list[TripSummary]:
    trips = session.scalars(
        select(Trip).where(Trip.owner_id == user_id).order_by(Trip.first_day)
    )
    return [TripSummary.model_validate(trip) for trip in trips]


@router.post("", status_code=status.HTTP_201_CREATED)
def add_trip(
    details: TripDetails, user_id: CurrentUserId, session: DatabaseSession
) -> TripSummary:
    trip = Trip(owner_id=user_id)
    _fill_in(trip, details)
    session.add(trip)
    session.commit()
    return TripSummary.model_validate(trip)


@router.post("/read")
def read_sentence(sentence: Sentence, user_id: CurrentUserId) -> TripAnswers:
    """Turn a sentence about a trip into answers for the form."""
    try:
        if not cloudflare.is_set_up():
            raise cloudflare.ModelUnavailable
        return read_trip(sentence.text, sentence.today)
    except cloudflare.ModelUnavailable as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "This could not be read right now. Please fill in the answers below.",
        ) from error


@router.get("/{trip_id}")
def get_trip(trip: OwnTrip, session: DatabaseSession) -> TripPlan:
    items = session.scalars(select(Item).where(Item.owner_id == trip.owner_id)).all()
    days, clothes = _plan(trip, items)
    known = [day.weather for day in days if day.weather]
    return TripPlan(
        **TripSummary.model_validate(trip).model_dump(),
        days=days,
        clothes=[ItemView.model_validate(item) for item in clothes],
        packing=[
            PackingGroup(title=title, things=things)
            for title, things in basics(trip, known).items()
        ],
        packed=trip.packed,
    )


@router.put("/{trip_id}")
def change_trip(
    changes: TripChanges, trip: OwnTrip, session: DatabaseSession
) -> TripPlan:
    trip.occasions = {day.isoformat(): o for day, o in changes.occasions.items()}
    trip.packed = changes.packed
    session.commit()
    return get_trip(trip, session)


@router.put("/{trip_id}/details")
def change_details(
    details: TripDetails, trip: OwnTrip, session: DatabaseSession
) -> TripSummary:
    _fill_in(trip, details)
    session.commit()
    return TripSummary.model_validate(trip)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(trip: OwnTrip, session: DatabaseSession) -> None:
    session.delete(trip)
    session.commit()


def _fill_in(trip: Trip, details: TripDetails) -> None:
    trip.first_day = details.stops[0].first_day
    trip.last_day = details.last_day
    trip.stops = [stop.model_dump(mode="json") for stop in details.stops]
    trip.activities = details.activities
    trip.has_laundry = details.has_laundry
    trip.for_weather = details.for_weather


def _plan(trip: Trip, items: list[Item]) -> tuple[list[TripDay], list[Item]]:
    """Choose an outfit for each day, and list the clothes they need."""
    stays = _stays(trip)
    packed: dict[str, Item] = {}
    looks: set[tuple[str, ...]] = set()
    last_worn: dict[str, date] = {}
    wears: Counter[str] = Counter()
    days = []

    length = (trip.last_day - trip.first_day).days + 1
    for number in range(length):
        if trip.has_laundry and number % DAYS_BETWEEN_WASHES == 0:
            wears.clear()
        date_ = trip.first_day + number * ONE_DAY
        stay = stays[date_]
        day = Day(
            date=date_,
            occasion=_occasion(trip, number, length),
            weather=stay.weather,
            for_weather=trip.for_weather,
            blocked=frozenset(looks),
            last_worn=dict(last_worn),
            # There is time to wash before leaving, but not always on the way.
            dirty=frozenset(
                i.id for i in items if wears[i.id] and is_dirty_after(i, wears[i.id])
            ),
            can_wash=True,
        )
        outfit = outfits.suggest(_prefer_packed(items, packed, day), day)
        if look := outfits.look_of(outfit):
            looks.add(look)
        wears.update(item.id for item in outfit.values())
        last_worn |= {item.id: date_ for item in outfit.values()}
        packed |= {item.id: item for item in outfit.values()}
        days.append(_describe(day, outfit, stay))

    order = list(Slot)
    clothes = sorted(packed.values(), key=lambda i: order.index(outfits.slot_of(i)))
    return days, clothes


def _describe(day: Day, outfit: Outfit, stay: Stay) -> TripDay:
    return TripDay(
        day=day.date,
        place=stay.place,
        occasion=day.occasion,
        weather=day.weather,
        weather_is_estimate=stay.is_estimate,
        pieces=[
            TripPiece(
                slot=slot,
                item=ItemView.model_validate(outfit[slot]),
                outside=outfits.for_outside(slot, day),
            )
            for slot in Slot
            if slot in outfit
        ],
    )


def _prefer_packed(items: list[Item], packed: dict[str, Item], day: Day) -> list[Item]:
    """Leave out second jackets, shoes and sweaters when a packed one will do."""
    settled = {
        outfits.slot_of(item)
        for item in packed.values()
        if outfits.slot_of(item) in PACKED_ONCE and day.occasion in item.occasions
    }
    return [
        item
        for item in items
        if outfits.slot_of(item) not in settled or item.id in packed
    ]


def _occasion(trip: Trip, number: int, length: int) -> Occasion:
    """Guess what a day is for. The owner can change it."""
    day = trip.first_day + number * ONE_DAY
    if chosen := trip.occasions.get(day.isoformat()):
        return Occasion(chosen)
    if Activity.CELEBRATION in trip.activities and number == length // 2:
        return Occasion.FESTIVE
    if Activity.WORK in trip.activities and day.weekday() < 5:
        return Occasion.OFFICE
    return Occasion.CASUAL


def _stays(trip: Trip) -> dict[date, Stay]:
    stops = [Stop.model_validate(stop) for stop in trip.stops]
    ends = [stop.first_day - ONE_DAY for stop in stops[1:]] + [trip.last_day]
    stays = {}
    for stop, end in zip(stops, ends, strict=True):
        forecasts, estimates = _weather(stop, end)
        for number in range((end - stop.first_day).days + 1):
            day = stop.first_day + number * ONE_DAY
            stays[day] = Stay(
                place=stop.place,
                weather=forecasts.get(day) or estimates.get(day),
                is_estimate=day not in forecasts and day in estimates,
            )
    return stays


def _weather(stop: Stop, end: date) -> tuple[dict[date, Weather], dict[date, Weather]]:
    """Return the forecast, and last year's weather for days it does not reach."""
    try:
        forecasts = forecast(stop.latitude, stop.longitude)
    except WeatherUnavailable:
        forecasts = {}
    if end in forecasts:
        return forecasts, {}
    try:
        return forecasts, a_year_earlier(
            stop.latitude, stop.longitude, stop.first_day, end
        )
    except WeatherUnavailable:
        return forecasts, {}
