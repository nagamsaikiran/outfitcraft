import { expect, test } from "vitest";
import { DEMO_WEEK } from "./demo";
import { findFavorite } from "./favorites";

test("recognizes a favorite by its clothes, in any order", () => {
  const [monday, tuesday] = DEMO_WEEK;
  const favorites = [{ id: "1", pieces: monday.pieces.toReversed() }];

  expect(findFavorite(favorites, monday.pieces)?.id).toBe("1");
  expect(findFavorite(favorites, tuesday.pieces)).toBeUndefined();
  expect(findFavorite(favorites, monday.pieces.slice(1))).toBeUndefined();
});
