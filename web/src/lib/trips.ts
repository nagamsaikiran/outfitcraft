import { fetchJson, sendJson } from "./api";
import type { Item, Occasion } from "./items";
import type { BoardPiece, Weather } from "./outfits";
import type { Place } from "./preferences";

export const TRIPS_URL = "/api/trips";

export const ACTIVITIES = [
  "sightseeing",
  "work",
  "beach",
  "hiking",
  "celebration",
] as const;

export type Activity = (typeof ACTIVITIES)[number];

export type Stop = {
  place: string;
  latitude: number;
  longitude: number;
  /** The day of arrival. The next stop, or the trip, ends the stay. */
  first_day: string;
};

export type TripDetails = {
  stops: Stop[];
  last_day: string;
  activities: Activity[];
  has_laundry: boolean;
  for_weather: boolean;
};

export type TripSummary = TripDetails & { id: string };

export type TripDay = {
  day: string;
  place: string;
  occasion: Occasion;
  weather: Weather | null;
  weather_is_estimate: boolean;
  pieces: BoardPiece[];
};

export type TripPlan = TripSummary & {
  days: TripDay[];
  clothes: Item[];
  packing: { title: string; things: string[] }[];
  packed: string[];
};

export type TripAnswers = {
  stops: { city: string; first_day: string | null }[];
  last_day: string | null;
  activities: Activity[];
};

export function readTrip(text: string, today: string): Promise<TripAnswers> {
  return sendJson("POST", `${TRIPS_URL}/read`, { text, today });
}

/** Adds a trip, or changes the one with this id. */
export function saveTrip(
  details: TripDetails,
  id?: string,
): Promise<TripSummary> {
  return id
    ? sendJson("PUT", `${TRIPS_URL}/${id}/details`, details)
    : sendJson("POST", TRIPS_URL, details);
}

/** Returns "Moab" for "Moab, Utah, United States". */
export function shortName(place: string): string {
  return place.split(",")[0];
}

export function tripTitle(stops: Stop[]): string {
  return stops.map(({ place }) => shortName(place)).join(", ");
}

/** A stop while it is being filled in. */
export type StopDraft = { key: string; place?: Place; first_day: string };

export function newStop(place?: Place, first_day = ""): StopDraft {
  return { key: crypto.randomUUID(), place, first_day };
}

/** Looks up the places in the answers, to fill in the form with them. */
export async function draftFrom(answers: TripAnswers) {
  const stops = await Promise.all(
    answers.stops.map(async ({ city, first_day }) => {
      const url = `/api/places?name=${encodeURIComponent(city)}`;
      const places = await fetchJson<Place[]>(url).catch(() => []);
      return newStop(places[0], first_day ?? "");
    }),
  );
  return {
    ...(stops.length > 0 && { stops }),
    ...(answers.last_day && { last_day: answers.last_day }),
    ...(answers.activities.length > 0 && { activities: answers.activities }),
  };
}

const LONGEST_TRIP_DAYS = 30;

/** Says what is still missing or wrong before a trip can be planned. */
export function findProblem(
  stops: StopDraft[],
  lastDay: string,
): string | undefined {
  if (stops.some(({ place }) => !place)) return "Choose a place for each stop.";
  if (!lastDay || stops.some(({ first_day }) => !first_day)) {
    return "Fill in the day you arrive at each stop, and the day you are back.";
  }
  const arrivals = stops.map(({ first_day }) => first_day);
  if (
    arrivals.some((day, number) => number > 0 && day <= arrivals[number - 1])
  ) {
    return "Each stop has to start on a later day than the one before it.";
  }
  if (lastDay < arrivals[arrivals.length - 1]) {
    return "You are back home before the last stop. Check the days.";
  }
  const days = (Date.parse(lastDay) - Date.parse(arrivals[0])) / 86_400_000 + 1;
  if (days > LONGEST_TRIP_DAYS) return "Trips can be up to 30 days long.";
}
