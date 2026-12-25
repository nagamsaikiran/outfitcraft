import json

from app.demo import DEMO_FILE, build


def test_demo_follows_the_current_rules() -> None:
    assert DEMO_FILE.read_text(encoding="utf-8") == build(), (
        "Update the demo with: uv run python -m app.demo"
    )


def test_every_choice_in_the_demo_has_an_outfit() -> None:
    demo = json.loads(build())

    for by_weather in demo["suggestions"].values():
        for outfits in by_weather.values():
            assert outfits and all(len(outfit["pieces"]) >= 3 for outfit in outfits)
