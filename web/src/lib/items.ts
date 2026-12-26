export const CATEGORIES = [
  "shirt",
  "t-shirt",
  "sweater",
  "jacket",
  "traditional",
  "dress",
  "saree",
  "trousers",
  "jeans",
  "shorts",
  "skirt",
  "shoes",
  "boots",
  "accessory",
] as const;

/** How the wardrobe is arranged. */
export const GROUPS: { label: string; categories: Category[] }[] = [
  { label: "Tops", categories: ["shirt", "t-shirt", "traditional"] },
  { label: "Dresses", categories: ["dress", "saree"] },
  { label: "Bottoms", categories: ["trousers", "jeans", "shorts", "skirt"] },
  { label: "Layers", categories: ["sweater", "jacket"] },
  { label: "Shoes", categories: ["shoes", "boots"] },
  { label: "Accessories", categories: ["accessory"] },
];

/** Types with details that are worth naming, such as a hood. */
export const HAS_DETAILS: Category[] = [
  "shirt",
  "t-shirt",
  "sweater",
  "jacket",
  "traditional",
  "dress",
];

export const COLORS = {
  black: "#1c1c1e",
  gray: "#87878a",
  white: "#f2f1ee",
  beige: "#d6c4a5",
  brown: "#69462d",
  red: "#b22228",
  pink: "#e8a0b4",
  orange: "#e1782d",
  yellow: "#ebc846",
  green: "#377346",
  olive: "#6e6e41",
  "light blue": "#96bee1",
  blue: "#2d5fb4",
  navy: "#202a50",
  purple: "#6e418c",
} as const;

export const PATTERNS = [
  "plain",
  "striped",
  "checked",
  "floral",
  "printed",
] as const;
/** Parts that a shop-style picture has to keep. */
export const DETAILS = [
  "hood",
  "collar",
  "buttons",
  "zip",
  "chest pocket",
  "front pockets",
  "drawstrings",
  "logo or print",
  "long sleeves",
  "short sleeves",
] as const;
export const OCCASIONS = ["casual", "office", "festive"] as const;
export const WARMTHS = ["light", "medium", "warm"] as const;

export const FIT_LABELS = {
  good: "Fits well",
  tight: "Too tight",
  loose: "Too loose",
} as const;

export type Fit = keyof typeof FIT_LABELS;
export type Category = (typeof CATEGORIES)[number];
export type Color = keyof typeof COLORS;
type Pattern = (typeof PATTERNS)[number];
export type Detail = (typeof DETAILS)[number];
export type Occasion = (typeof OCCASIONS)[number];
type Warmth = (typeof WARMTHS)[number];

export type Item = {
  id: string;
  name: string;
  category: Category | null;
  color: Color;
  pattern: Pattern;
  /** Null when nobody has looked for them yet. */
  details: Detail[] | null;
  occasions: Occasion[];
  warmth: Warmth;
  fit: Fit;
  photo: "original" | "cutout" | "redrawn";
  has_redrawn: boolean;
  /** True while a new shop-style picture is on its way. */
  picture_due: boolean;
  /** True until someone has looked at details that may be wrong. */
  needs_check: boolean;
  photo_problem: "screenshot" | "small" | null;
  photo_url: string;
  /** The same picture, folded as it lies in an outfit. */
  folded_url: string;
  in_laundry: boolean;
  price: number | null;
};

export function itemTitle(item: Item): string {
  if (item.name) return item.name;
  const pattern = item.pattern === "plain" ? "" : `${item.pattern} `;
  const title = `${item.color} ${pattern}${item.category ?? "item"}`;
  return title.charAt(0).toUpperCase() + title.slice(1);
}

/** The currency of the prices people enter. */
const CURRENCY = "USD";

export function formatPrice(price: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: CURRENCY,
  }).format(price);
}
