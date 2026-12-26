"""Reads a trip out of one plain sentence, such as "Miami, Jan 10 to 14, beach"."""

import json
from datetime import date

from pydantic import BaseModel, ValidationError

from app import cloudflare
from app.models import Activity

MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


class StopAnswer(BaseModel):
    city: str
    first_day: date | None = None


class TripAnswers(BaseModel):
    """What the sentence says. Anything it leaves out stays empty."""

    stops: list[StopAnswer] = []
    last_day: date | None = None
    activities: list[Activity] = []


DAY = {"type": ["string", "null"], "description": "A date such as 2027-01-31"}
ANSWERS = {
    "type": "object",
    "properties": {
        "stops": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"city": {"type": "string"}, "first_day": DAY},
                "required": ["city", "first_day"],
            },
        },
        "last_day": DAY,
        "activities": {
            "type": "array",
            "items": {"type": "string", "enum": [str(a) for a in Activity]},
        },
    },
    "required": ["stops", "last_day", "activities"],
}


def read_trip(sentence: str, today: date) -> TripAnswers:
    result = cloudflare.run(
        MODEL,
        json={
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract travel plans from the user's message as JSON. "
                        f"Today is {today:%A, %Y-%m-%d}, and the trip is in the "
                        "future. List the stops in the order of the trip, each with "
                        "its city, spelled correctly, and the day of arrival. A "
                        "place that is visited twice is listed twice. Leave out the "
                        "home the trip starts from and returns to: last_day is the "
                        "day of the return. For a state or a park, use its name as "
                        "the city. Use null for anything the message does not say."
                    ),
                },
                {"role": "user", "content": sentence},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": ANSWERS,
            },
        },
    )
    try:
        answer = result["response"]
        if isinstance(answer, str):
            answer = json.loads(answer)
        return TripAnswers.model_validate(answer)
    except (KeyError, TypeError, ValueError, ValidationError) as error:
        raise cloudflare.ModelUnavailable from error
