import type { Item } from "./items";

export const INSIGHTS_URL = "/api/insights/";

export type ItemUse = {
  item: Item;
  wears: number;
  last_worn: string | null;
  cost_per_wear: number | null;
};

export type Insights = {
  outfits_worn: number;
  items: number;
  items_worn: number;
  most_worn: ItemUse[];
  unworn: ItemUse[];
  costs: ItemUse[];
};
