import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { type Item, itemTitle } from "@/lib/items";
import { ItemForm } from "./item-form";

const shirt: Item = {
  id: "1",
  name: "",
  category: "shirt",
  color: "navy",
  pattern: "plain",
  details: [],
  occasions: ["casual"],
  warmth: "light",
  photo: "cutout",
  fit: "good",
  has_redrawn: false,
  picture_due: false,
  needs_check: false,
  photo_problem: null,
  photo_url: "/api/items/1/photos/cutout",
  folded_url: "/api/items/1/folded",
  in_laundry: false,
  price: null,
};

function EditableShirt() {
  const [item, setItem] = useState(shirt);
  return <ItemForm item={item} onChange={setItem} />;
}

function isSelected(name: string) {
  return (
    screen.getByRole("button", { name }).getAttribute("aria-pressed") === "true"
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("saves an added occasion and keeps the existing one", async () => {
  const fetch = vi.fn(async (_url: string, init: RequestInit) =>
    Response.json(JSON.parse(init.body as string)),
  );
  vi.stubGlobal("fetch", fetch);
  render(<EditableShirt />);

  fireEvent.click(screen.getByRole("button", { name: "office" }));

  await vi.waitFor(() => expect(isSelected("office")).toBe(true));
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe("/api/items/1");
  expect(JSON.parse(init.body as string).occasions).toEqual([
    "casual",
    "office",
  ]);
});

test("goes back to the saved value when saving fails", async () => {
  vi.stubGlobal("fetch", async () => new Response(null, { status: 500 }));
  render(<EditableShirt />);

  fireEvent.click(screen.getByRole("button", { name: "jacket" }));

  expect((await screen.findByRole("alert")).textContent).toMatch(/not saved/);
  expect(isSelected("shirt")).toBe(true);
  expect(isSelected("jacket")).toBe(false);
});

test("the title follows a corrected color and pattern", () => {
  expect(itemTitle(shirt)).toBe("Navy shirt");
  expect(itemTitle({ ...shirt, color: "black", pattern: "checked" })).toBe(
    "Black checked shirt",
  );
});
