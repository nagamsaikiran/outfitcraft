"""Reads a trip out of one plain sentence, such as "Miami, Jan 10 to 14, beach"."""

import json
from datetime import date

from pydantic import BaseModel, ValidationError

from app import cloudflare
from app.models import Activity

MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


class TripAnswers(BaseModel):
    """What the sentence says. Anything it leaves out stays empty."""

    city: str | None = None
    first_day: date | None = None
    last_day: date | None = None
    activities: list[Activity] = []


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
                        "future. Use null for anything the message does not say."
                    ),
                },
                {"role": "user", "content": sentence},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": TripAnswers.model_json_schema(),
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
