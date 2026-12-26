"""Plans a week of outfits and keeps the owner's changes and wear.

The days are planned together, in order, so that each one knows what the days
before it use up.
"""

from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import outfits
from app.auth import CurrentUserId
from app.items import ItemView
from app.laundry import is_dirty_after, record_wear, undo_wear
from app.models import DayPlan, Item, Occasion, Preferences
from app.outfits import Day, Outfit, Slot
from app.preferences import load_preferences
from app.storage import DatabaseSession
from app.weather import Weather, WeatherUnavailable, forecast

DAYS_PLANNED = 7
ONE_DAY = timedelta(days=1)

router = APIRouter(prefix="/api/weeks", tags=["outfits"])


class Piece(BaseModel):
    slot: Slot
    item: ItemView
    # A jacket for the weather is not part of the look.
    outside: bool
    carry: bool
    wash_first: bool


class Option(BaseModel):
    item: ItemView
    wash_first: bool


class OutfitView(BaseModel):
    day: date
    occasion: Occasion
    worn: bool
    place: str | None
    weather: Weather | None
    for_weather: bool
    pieces: list[Piece]
    missing: list[Slot]
    reasons: list[str]
    styling: list[str]
    also: list[str]


class OccasionChoice(BaseModel):
    occasion: Occasion


class WeatherChoice(BaseModel):
    for_weather: bool


class Swap(BaseModel):
    item_id: str


class Look(BaseModel):
    item_ids: list[str]


class WornState(BaseModel):
    worn: bool


class Week:
    """The outfits of one person for today and the six days after it."""

    def __init__(self, user_id: str, today: date, session: Session) -> None:
        self.session = session
        self.today = today
        self.preferences: Preferences = load_preferences(user_id, session)
        self.items = list(session.scalars(select(Item).where(Item.owner_id == user_id)))
        self.forecast = self._load_forecast()

        look_back = max(self.preferences.repeat_after_days, outfits.RESTED_AFTER_DAYS)
        last_day = today + (DAYS_PLANNED - 1) * ONE_DAY
        saved = session.scalars(
            select(DayPlan).where(
                DayPlan.owner_id == user_id,
                DayPlan.day >= today - look_back * ONE_DAY,
                DayPlan.day <= last_day,
            )
        ).all()
        # An earlier day only matters if its outfit was worn. Yesterday always
        # counts, in case it was not marked yet.
        self.past = [
            plan
            for plan in saved
            if plan.day < today and (plan.worn or plan.day == today - ONE_DAY)
        ]
        self.plans = {plan.day: plan for plan in saved if plan.day >= today}
        for offset in range(DAYS_PLANNED):
            day = today + offset * ONE_DAY
            if day not in self.plans:
                plan = DayPlan(owner_id=user_id, day=day, item_ids=[], rejected=[])
                session.add(plan)
                self.plans[day] = plan
        session.flush()

        self.days: dict[date, Day] = {}
        self.arrange()

    def arrange(self) -> None:
        """Suggest outfits again for every day the owner has not settled."""
        for _, plan in sorted(self.plans.items()):
            day = self.days[plan.day] = self._describe(plan)
            if plan.worn or self._keeps_choice(plan, day):
                continue
            plan.chosen = plan.jacket_in_look = False
            day = self.days[plan.day] = replace(day, jacket_in_look=False)
            suggestion = outfits.suggest(self.items, day)
            plan.item_ids = [item.id for item in suggestion.values()]

    def _keeps_choice(self, plan: DayPlan, day: Day) -> bool:
        wearable = {i.id for i in self.items if outfits.can_wear(i, day)}
        return plan.chosen and wearable.issuperset(plan.item_ids)

    def outfit(self, plan: DayPlan) -> Outfit:
        return outfits.by_slot(i for i in self.items if i.id in plan.item_ids)

    def _describe(self, plan: DayPlan) -> Day:
        earlier = [p for p in self.plans.values() if p.day < plan.day]
        chosen_later = [p for p in self.plans.values() if p.day > plan.day and p.chosen]

        blocked = {tuple(look) for look in plan.rejected}
        last_worn: dict[str, date] = {}
        others = [*self.past, *earlier, *chosen_later]
        # Nearest last, so that it decides how rested a piece is.
        for other in sorted(others, key=lambda p: -abs(p.day - plan.day)):
            last_worn |= dict.fromkeys(other.item_ids, other.day)
            days_apart = abs((other.day - plan.day).days)
            look = outfits.look_of(self.outfit(other))
            if look and days_apart <= max(1, self.preferences.repeat_after_days):
                blocked.add(look)

        # Worn outfits are already counted on the items themselves.
        wears = Counter(id for p in earlier if not p.worn for id in p.item_ids)
        is_office_day = plan.day.weekday() in self.preferences.office_days
        usual = Occasion.OFFICE if is_office_day else Occasion.CASUAL
        return Day(
            date=plan.day,
            occasion=Occasion(plan.occasion or usual),
            weather=self.forecast.get(plan.day),
            for_weather=(
                self.preferences.for_weather
                if plan.for_weather is None
                else plan.for_weather
            ),
            jacket_in_look=plan.jacket_in_look,
            folds_sleeves=self.preferences.folds_sleeves,
            blocked=frozenset(blocked),
            last_worn=last_worn,
            dirty=frozenset(
                item.id
                for item in self.items
                if item.in_laundry or is_dirty_after(item, wears[item.id])
            ),
            can_wash=plan.day > self.today,
            reserved=frozenset(id for p in chosen_later for id in p.item_ids),
        )

    def _load_forecast(self) -> dict[date, Weather]:
        if self.preferences.place is None:
            return {}
        try:
            return forecast(self.preferences.latitude, self.preferences.longitude)
        except WeatherUnavailable:
            return {}

    def open_plan(self, day: date) -> DayPlan:
        """Return a day that can still be changed."""
        plan = self.plans.get(day)
        if plan is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "This day is not in the week."
            )
        if plan.worn:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "This outfit is already marked as worn."
            )
        return plan

    def save(self) -> list[OutfitView]:
        self.arrange()
        self.session.commit()
        return [self._view(plan) for _, plan in sorted(self.plans.items())]

    def _view(self, plan: DayPlan) -> OutfitView:
        outfit, day = self.outfit(plan), self.days[plan.day]
        complete = outfits.look_of(outfit) is not None
        return OutfitView(
            day=day.date,
            occasion=day.occasion,
            worn=plan.worn,
            place=self.preferences.place,
            weather=day.weather,
            for_weather=day.for_weather,
            pieces=[
                Piece(
                    slot=slot,
                    item=ItemView.model_validate(outfit[slot]),
                    outside=outfits.for_outside(slot, day),
                    carry=slot == Slot.JACKET and outfits.carries_jacket(outfit, day),
                    wash_first=not plan.worn and outfit[slot].id in day.dirty,
                )
                for slot in Slot
                if slot in outfit
            ],
            missing=[] if complete else self._missing(day),
            reasons=outfits.reasons(outfit, self.items, day) if complete else [],
            styling=outfits.styling(outfit, day) if complete else [],
            also=outfits.also_take(outfit, day) if complete else [],
        )

    def _missing(self, day: Day) -> list[Slot]:
        return [
            slot
            for slot in (Slot.TOP, Slot.BOTTOM)
            if not outfits.rank(self.items, slot, {}, day)
        ]


def open_week(today: date, user_id: CurrentUserId, session: DatabaseSession) -> Week:
    return Week(user_id, today, session)


CurrentWeek = Annotated[Week, Depends(open_week)]


@router.get("/{today}")
def get_week(week: CurrentWeek) -> list[OutfitView]:
    return week.save()


@router.put("/{today}/worn")
def set_worn(state: WornState, week: CurrentWeek) -> list[OutfitView]:
    plan = week.plans[week.today]
    outfit = week.outfit(plan)
    if state.worn and not outfit:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "There is no outfit to wear."
        )
    if state.worn != plan.worn:
        change = record_wear if state.worn else undo_wear
        for item in outfit.values():
            change(item)
        plan.worn = state.worn
        plan.chosen = True
    return week.save()


@router.put("/{today}/{day}/occasion")
def set_occasion(
    day: date, choice: OccasionChoice, week: CurrentWeek
) -> list[OutfitView]:
    plan = week.open_plan(day)
    plan.occasion = choice.occasion
    plan.chosen = False
    plan.rejected = []
    return week.save()


@router.put("/{today}/{day}/for-weather")
def set_for_weather(
    day: date, choice: WeatherChoice, week: CurrentWeek
) -> list[OutfitView]:
    """Dress for the weather on this day, or only for looks."""
    plan = week.open_plan(day)
    plan.for_weather = choice.for_weather
    plan.chosen = False
    plan.rejected = []
    return week.save()


@router.post("/{today}/{day}/another")
def suggest_another(day: date, week: CurrentWeek) -> list[OutfitView]:
    plan = week.open_plan(day)
    if look := outfits.look_of(week.outfit(plan)):
        # A repeated look means the choices ran out, so start over.
        seen = look in week.days[day].blocked
        plan.rejected = [list(look)] if seen else [*plan.rejected, list(look)]
    plan.chosen = False
    return week.save()


@router.get("/{today}/{day}/options/{slot}")
def list_options(day: date, slot: Slot, week: CurrentWeek) -> list[Option]:
    """List the clothes that could take this place, best match first."""
    outfit = week.outfit(week.open_plan(day))
    described = week.days[day]
    return [
        Option(
            item=ItemView.model_validate(item), wash_first=item.id in described.dirty
        )
        for item in outfits.alternatives(week.items, slot, outfit, described)
    ]


@router.put("/{today}/{day}/swap")
def swap_piece(day: date, swap: Swap, week: CurrentWeek) -> list[OutfitView]:
    plan = week.open_plan(day)
    item = next((i for i in week.items if i.id == swap.item_id), None)
    described = week.days[day]
    if (
        item is None
        or outfits.slot_of(item) is None
        or not outfits.can_wear(item, described)
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "This item cannot be worn."
        )
    before = week.outfit(plan)
    if outfits.slot_of(item) == Slot.JACKET and Slot.JACKET not in before:
        plan.jacket_in_look = True
    outfit = outfits.swap(before, item, week.items, described)
    plan.item_ids = [piece.id for piece in outfit.values()]
    plan.chosen = True
    return week.save()


@router.delete("/{today}/{day}/jacket")
def take_off_jacket(day: date, week: CurrentWeek) -> list[OutfitView]:
    plan = week.open_plan(day)
    outfit = week.outfit(plan)
    outfit.pop(Slot.JACKET, None)
    plan.item_ids = [piece.id for piece in outfit.values()]
    plan.jacket_in_look = False
    plan.chosen = True
    return week.save()


@router.put("/{today}/{day}/look")
def wear_look(day: date, look: Look, week: CurrentWeek) -> list[OutfitView]:
    """Wear a whole outfit, such as a favorite, on this day."""
    plan = week.open_plan(day)
    pieces = [item for item in week.items if item.id in look.item_ids]
    if len(pieces) != len(look.item_ids) or not outfits.look_of(
        outfits.by_slot(pieces)
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "This is not a complete outfit."
        )
    if not all(outfits.can_wear(item, week.days[day]) for item in pieces):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Part of this outfit is in the laundry or does not fit.",
        )
    outfit = outfits.by_slot(pieces)
    plan.jacket_in_look = Slot.JACKET in outfit
    if not plan.jacket_in_look:
        outfit = outfits.add_weather_jacket(outfit, week.items, week.days[day])
    plan.item_ids = [item.id for item in outfit.values()]
    plan.chosen = True
    return week.save()
