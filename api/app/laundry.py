"""Tracks which clothes are clean and which need washing."""

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import update

from app.auth import CurrentUserId
from app.items import ItemView, OwnItem
from app.models import Category, Item
from app.storage import DatabaseSession

# How often a piece is worn before it needs washing. Others are never washed.
WEARS_BEFORE_WASH = {
    Category.SHIRT: 1,
    Category.T_SHIRT: 1,
    Category.TRADITIONAL: 1,
    Category.DRESS: 1,
    Category.SAREE: 2,
    Category.SHORTS: 2,
    Category.SKIRT: 2,
    Category.TROUSERS: 2,
    Category.JEANS: 3,
    Category.SWEATER: 3,
}

router = APIRouter(prefix="/api", tags=["laundry"])


class LaundryState(BaseModel):
    in_laundry: bool


def record_wear(item: Item) -> None:
    item.wears_since_wash += 1
    _update_state(item)


def undo_wear(item: Item) -> None:
    item.wears_since_wash = max(0, item.wears_since_wash - 1)
    _update_state(item)


def is_dirty_after(item: Item, wears: int) -> bool:
    """Tell whether an item needs washing once it is worn a few more times."""
    limit = WEARS_BEFORE_WASH.get(item.category)
    return limit is not None and item.wears_since_wash + wears >= limit


def _update_state(item: Item) -> None:
    item.in_laundry = is_dirty_after(item, 0)


@router.put("/items/{item_id}/laundry")
def set_laundry(
    state: LaundryState, item: OwnItem, session: DatabaseSession
) -> ItemView:
    item.in_laundry = state.in_laundry
    if not state.in_laundry:
        item.wears_since_wash = 0
    session.commit()
    return ItemView.model_validate(item)


@router.post("/laundry/done", status_code=status.HTTP_204_NO_CONTENT)
def finish_laundry(user_id: CurrentUserId, session: DatabaseSession) -> None:
    session.execute(
        update(Item)
        .where(Item.owner_id == user_id, Item.in_laundry)
        .values(in_laundry=False, wears_since_wash=0)
    )
    session.commit()
