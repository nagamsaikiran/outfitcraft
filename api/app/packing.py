"""Lists what to pack besides the outfits."""

from app.models import Activity, Trip
from app.weather import Weather

# Fewer than this many days do not need a wash on the way.
DAYS_BETWEEN_WASHES = 5

TOILETRIES = [
    "Toothbrush and toothpaste",
    "Deodorant",
    "Shampoo and soap",
    "Comb",
    "Razor",
]
ESSENTIALS = ["ID or passport", "Wallet", "Phone and charger", "Medicines"]

FOR_ACTIVITY = {
    Activity.WORK: ["Laptop and charger", "Belt"],
    Activity.BEACH: ["Swimwear", "Beach towel", "Sandals", "Sunglasses"],
    Activity.HIKING: ["Hiking shoes", "Day bag", "Water bottle", "Insect repellent"],
    Activity.CELEBRATION: ["Gift"],
}


def basics(trip: Trip, weather: list[Weather]) -> dict[str, list[str]]:
    """Group the things to pack. Quantities follow the length of the trip."""
    days = (trip.last_day - trip.first_day).days + 1
    sets = min(days, DAYS_BETWEEN_WASHES) if trip.has_laundry else days
    clothes = [f"Innerwear, {sets + 1} sets", f"Socks, {sets} pairs"]
    if days > 1:
        clothes.append("Sleepwear")
    toiletries = list(TOILETRIES)
    if any(day.high >= 24 for day in weather) or Activity.BEACH in trip.activities:
        toiletries.append("Sunscreen")
    if any(day.low < 5 for day in weather):
        clothes.append("Gloves and a scarf")
        toiletries.append("Lip balm and moisturizer")
        if not trip.for_weather:
            clothes.append("A warm coat")
    essentials = list(ESSENTIALS)
    if any(day.is_wet for day in weather):
        essentials.append("Umbrella")
    for activity, things in FOR_ACTIVITY.items():
        if activity in trip.activities:
            essentials += things
    return {
        "Basics": clothes,
        "Toiletries": toiletries,
        "Essentials": essentials,
    }
