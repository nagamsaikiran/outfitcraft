"""Keeps the outfits people like, so that they can wear them again."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import outfits
from app.auth import CurrentUserId
from app.items import ItemView
from app.models import Favorite, Item
from app.outfits import Slot
from app.storage import DatabaseSession

router = APIRouter(prefix="/api/favorites", tags=["outfits"])


class NewFavorite(BaseModel):
    item_ids: list[str] = Field(max_length=len(Slot))


class FavoritePiece(BaseModel):
    slot: Slot
    item: ItemView


class FavoriteView(BaseModel):
    id: str
    pieces: list[FavoritePiece]


@router.get("")
def list_favorites(
    user_id: CurrentUserId, session: DatabaseSession
) -> list[FavoriteView]:
    items = _own_items(user_id, session)
    favorites = session.scalars(
        select(Favorite)
        .where(Favorite.owner_id == user_id)
        .order_by(Favorite.created_at.desc())
    )
    looks = [
        (
            favorite.id,
            outfits.by_slot(items[i] for i in favorite.item_ids if i in items),
        )
        for favorite in favorites
    ]
    # A look is gone once its dress, top or bottom has been deleted.
    return [_view(id, outfit) for id, outfit in looks if outfits.look_of(outfit)]


@router.post("", status_code=status.HTTP_201_CREATED)
def add_favorite(
    new: NewFavorite, user_id: CurrentUserId, session: DatabaseSession
) -> FavoriteView:
    items = _own_items(user_id, session)
    outfit = _outfit(new.item_ids, items)
    if len(outfit) != len(new.item_ids) or not outfits.look_of(outfit):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "This is not a complete outfit."
        )
    item_ids = sorted(item.id for item in outfit.values())
    saved = session.scalars(select(Favorite).where(Favorite.owner_id == user_id))
    favorite = next((f for f in saved if f.item_ids == item_ids), None)
    if favorite is None:
        favorite = Favorite(owner_id=user_id, item_ids=item_ids)
        session.add(favorite)
        session.commit()
    return _view(favorite.id, outfit)


@router.delete("/{favorite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_favorite(
    favorite_id: str, user_id: CurrentUserId, session: DatabaseSession
) -> None:
    favorite = session.get(Favorite, favorite_id)
    if favorite and favorite.owner_id == user_id:
        session.delete(favorite)
        session.commit()


def _own_items(user_id: str, session: Session) -> dict[str, Item]:
    items = session.scalars(select(Item).where(Item.owner_id == user_id))
    return {item.id: item for item in items}


def _outfit(item_ids: list[str], items: dict[str, Item]) -> outfits.Outfit:
    return outfits.by_slot(items[id] for id in item_ids if id in items)


def _view(id: str, outfit: outfits.Outfit) -> FavoriteView:
    return FavoriteView(
        id=id,
        pieces=[
            FavoritePiece(slot=slot, item=ItemView.model_validate(outfit[slot]))
            for slot in Slot
            if slot in outfit
        ],
    )
