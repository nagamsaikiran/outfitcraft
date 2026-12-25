import { sendJson } from "./api";
import type { Item, Occasion } from "./items";
import type { BoardPiece, Weather } from "./outfits";

export const TRIPS_URL = "/api/trips";

export const ACTIVITIES = [
  "sightseeing",
  "work",
  "beach",
  "hiking",
  "celebration",
] as const;

export type Activity = (typeof ACTIVITIES)[number];

export type TripDetails = {
  place: string;
  latitude: number;
  longitude: number;
  first_day: string;
  last_day: string;
  activities: Activity[];
  has_laundry: boolean;
};

export type TripSummary = TripDetails & { id: string };

export type TripDay = {
  day: string;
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
  city: string | null;
  first_day: string | null;
  last_day: string | null;
  activities: Activity[];
};

export function readTrip(text: string, today: string): Promise<TripAnswers> {
  return sendJson("POST", `${TRIPS_URL}/read`, { text, today });
}

export function addTrip(details: TripDetails): Promise<TripSummary> {
  return sendJson("POST", TRIPS_URL, details);
}
