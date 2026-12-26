import { COLORS, type Item, itemTitle, type Occasion } from "./items";

export const WEEKS_URL = "/api/weeks/";

export type Slot =
  "dress" | "top" | "sweater" | "jacket" | "bottom" | "shoes" | "accessory";

/** A look is either a dress, or a top with a bottom. */
export const LOOK_SLOTS: Slot[] = ["dress", "top", "bottom"];

export type Weather = {
  low: number;
  high: number;
  rain: number;
  snow: number;
};

export type BoardPiece = {
  slot: Slot;
  item: Item;
  /** True for a jacket that is only worn until its owner is inside. */
  outside?: boolean;
};

export type Piece = BoardPiece & {
  carry: boolean;
  wash_first: boolean;
};

export type SwapOption = { item: Item; wash_first: boolean };

export type Outfit = {
  day: string;
  occasion: Occasion;
  worn: boolean;
  place: string | null;
  weather: Weather | null;
  for_weather: boolean;
  pieces: Piece[];
  missing: Slot[];
  reasons: string[];
  styling: string[];
  also: string[];
};

/** Leaves out the jacket for outside, which would cover the rest. */
export function withoutJacket<T extends BoardPiece>(pieces: T[]): T[] {
  return pieces.filter(({ outside }) => !outside);
}

/** Returns a local calendar date such as 2026-12-29. */
export function dayFromToday(offset: number, now = new Date()): string {
  const day = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + offset,
  );
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

export function formatDay(
  day: string,
  options: Intl.DateTimeFormatOptions,
): string {
  // Noon keeps the date the same in every time zone.
  return new Date(`${day}T12:00`).toLocaleDateString(undefined, options);
}

/** Names an outfit after its main clothes: "Blue shirt and navy trousers". */
export function outfitTitle(pieces: BoardPiece[]): string {
  const [first = "", second] = pieces
    .filter(({ slot }) => LOOK_SLOTS.includes(slot))
    .map(({ item }) => itemTitle(item));
  if (!second) return first;
  // A color loses its capital, but a brand keeps it.
  const isColor = second.split(" ")[0].toLowerCase() in COLORS;
  return `${first} and ${
    isColor ? second.charAt(0).toLowerCase() + second.slice(1) : second
  }`;
}

/** Lists what to wash, under the first day that needs it. */
export function washingByDay(week: Outfit[]): { day: string; items: Item[] }[] {
  const listed = new Set<string>();
  return week
    .map(({ day, pieces }) => {
      const items = pieces
        .filter((piece) => piece.wash_first && !listed.has(piece.item.id))
        .map((piece) => piece.item);
      items.forEach((item) => listed.add(item.id));
      return { day, items };
    })
    .filter(({ items }) => items.length > 0);
}

export function describeWeather(weather: Weather, locale: string): string {
  const fahrenheit = locale.endsWith("-US");
  const degrees = (celsius: number) =>
    Math.round(fahrenheit ? celsius * 1.8 + 32 : celsius);
  const low = degrees(weather.low);
  const high = degrees(weather.high);
  const range = low === high ? `${low}` : `${low} to ${high}`;
  const sky =
    weather.snow >= 0.5 ? "snow" : weather.rain >= 1 ? "rain" : "mostly dry";
  return `${range} °${fahrenheit ? "F" : "C"}, ${sky}`;
}
