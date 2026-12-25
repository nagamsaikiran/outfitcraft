import { expect, test } from "vitest";
import type { Item } from "./items";
import {
  dayFromToday,
  describeWeather,
  type Outfit,
  washingByDay,
} from "./outfits";

test("tomorrow is the next local day, across a year end", () => {
  const lateEvening = new Date(2026, 11, 31, 23, 30);

  expect(dayFromToday(0, lateEvening)).toBe("2026-12-31");
  expect(dayFromToday(1, lateEvening)).toBe("2027-01-01");
});

test("weather uses the unit people know", () => {
  const weather = { low: 0, high: 10, rain: 3, snow: 0 };

  expect(describeWeather(weather, "en-US")).toBe("32 to 50 °F, rain");
  expect(describeWeather(weather, "en-IN")).toBe("0 to 10 °C, rain");
});

test("each piece is washed once, before the first day that needs it", () => {
  const day = (day: string, washFirst: string[], clean: string[] = []) =>
    ({
      day,
      pieces: [
        ...washFirst.map((id) => ({ item: { id } as Item, wash_first: true })),
        ...clean.map((id) => ({ item: { id } as Item, wash_first: false })),
      ],
    }) as Outfit;

  const washing = washingByDay([
    day("2026-12-28", [], ["shirt"]),
    day("2026-12-29", ["shirt"], ["jeans"]),
    day("2026-12-30", ["shirt", "jeans"]),
  ]);

  expect(
    washing.map(({ day, items }) => [day, items.map((i) => i.id)]),
  ).toEqual([
    ["2026-12-29", ["shirt"]],
    ["2026-12-30", ["jeans"]],
  ]);
});
