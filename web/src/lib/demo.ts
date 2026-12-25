import demo from "./demo-outfits.json";
import type { Item, Occasion } from "./items";
import type { Outfit, Piece } from "./outfits";

// Written by api/app/demo.py, with the same rules the app uses.
type StoredOutfit = Omit<Outfit, "pieces"> & {
  pieces: (Omit<Piece, "item"> & { item: string })[];
};

export const DEMO_ITEMS = demo.items as Item[];
export const DEMO_WEATHERS = ["warm", "cool", "cold", "rainy"] as const;
export type DemoWeather = (typeof DEMO_WEATHERS)[number];

const itemsById = new Map(DEMO_ITEMS.map((item) => [item.id, item]));

function complete(outfit: StoredOutfit): Outfit {
  return {
    ...outfit,
    pieces: outfit.pieces.map((piece) => ({
      ...piece,
      item: itemsById.get(piece.item)!,
    })),
  };
}

export const DEMO_WEEK = (demo.week as StoredOutfit[]).map(complete);

export function demoOutfits(
  occasion: Occasion,
  weather: DemoWeather,
): Outfit[] {
  const suggestions = demo.suggestions as Record<
    Occasion,
    Record<DemoWeather, StoredOutfit[]>
  >;
  return suggestions[occasion][weather].map(complete);
}
