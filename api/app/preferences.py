from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app import places
from app.auth import CurrentUserId
from app.models import Preferences
from app.storage import DatabaseSession
from app.weather import Place, WeatherUnavailable

router = APIRouter(prefix="/api", tags=["preferences"])


class PreferencesView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    place: str | None = Field(max_length=200)
    latitude: float | None = Field(ge=-90, le=90)
    longitude: float | None = Field(ge=-180, le=180)
    office_days: list[Annotated[int, Field(ge=0, le=6)]]
    repeat_after_days: int = Field(ge=0, le=60)
    folds_sleeves: bool
    for_weather: bool

    @model_validator(mode="after")
    def place_is_complete(self) -> Self:
        parts = (self.place, self.latitude, self.longitude)
        if any(part is None for part in parts) and any(
            part is not None for part in parts
        ):
            raise ValueError("A place needs a name, latitude and longitude.")
        return self


def load_preferences(user_id: str, session: DatabaseSession) -> Preferences:
    preferences = session.get(Preferences, user_id)
    if preferences is None:
        preferences = Preferences(owner_id=user_id)
        session.add(preferences)
        session.flush()
    return preferences


@router.get("/preferences")
def get_preferences(
    user_id: CurrentUserId, session: DatabaseSession
) -> PreferencesView:
    return PreferencesView.model_validate(load_preferences(user_id, session))


@router.put("/preferences")
def update_preferences(
    changes: PreferencesView, user_id: CurrentUserId, session: DatabaseSession
) -> PreferencesView:
    preferences = load_preferences(user_id, session)
    for field, value in changes.model_dump().items():
        setattr(preferences, field, value)
    session.commit()
    return PreferencesView.model_validate(preferences)


@router.get("/places")
def find_places(
    name: Annotated[str, Query(min_length=2, max_length=100)],
    user_id: CurrentUserId,
) -> list[Place]:
    try:
        return places.find(name)
    except WeatherUnavailable as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Place search is not available right now.",
        ) from error
