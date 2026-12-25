"""Shows how the wardrobe is used, from the outfits marked as worn."""

from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.auth import CurrentUserId
from app.items import ItemView
from app.models import DayPlan, Fit, Item
from app.storage import DatabaseSession

MOST_WORN = 5
UNWORN_AFTER = timedelta(days=182)

router = APIRouter(prefix="/api/insights", tags=["insights"])


class ItemUse(BaseModel):
    item: ItemView
    wears: int
    last_worn: date | None
    cost_per_wear: float | None


class Insights(BaseModel):
    outfits_worn: int
    items: int
    items_worn: int
    most_worn: list[ItemUse]
    # Longest unworn first.
    unworn: list[ItemUse]
    # Best value first.
    costs: list[ItemUse]


@router.get("/{today}")
def get_insights(
    today: date, user_id: CurrentUserId, session: DatabaseSession
) -> Insights:
    items = session.scalars(select(Item).where(Item.owner_id == user_id)).all()
    worn_days = session.scalars(
        select(DayPlan)
        .where(DayPlan.owner_id == user_id, DayPlan.worn)
        .order_by(DayPlan.day)
    ).all()
    wears = Counter(id for plan in worn_days for id in plan.item_ids)
    last_worn = {id: plan.day for plan in worn_days for id in plan.item_ids}

    uses = {
        item.id: ItemUse(
            item=ItemView.model_validate(item),
            wears=wears[item.id],
            last_worn=last_worn.get(item.id),
            cost_per_wear=item.price / wears[item.id]
            if item.price is not None and wears[item.id]
            else None,
        )
        for item in items
    }
    # New clothes get as much time as those worn on the day they were added.
    last_used = {i.id: last_worn.get(i.id, i.created_at.date()) for i in items}
    worn = [use for use in uses.values() if use.wears]
    priced = [use for use in uses.values() if use.cost_per_wear is not None]
    return Insights(
        outfits_worn=len(worn_days),
        items=len(items),
        items_worn=len(worn),
        most_worn=sorted(worn, key=lambda use: -use.wears)[:MOST_WORN],
        unworn=[
            uses[item.id]
            for item in sorted(items, key=lambda item: last_used[item.id])
            if item.fit == Fit.GOOD and today - last_used[item.id] > UNWORN_AFTER
        ],
        costs=sorted(priced, key=lambda use: use.cost_per_wear),
    )
