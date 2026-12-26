import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { SWRConfig } from "swr";
import { afterEach, expect, test, vi } from "vitest";
import type { Item } from "@/lib/items";
import type { BoardPiece } from "@/lib/outfits";
import type { FittingRoom } from "@/lib/try-on";
import { OutfitOnMe } from "./outfit-on-me";

const pieces = [
  { slot: "top", item: { id: "b", color: "red", pattern: "plain" } as Item },
  {
    slot: "bottom",
    item: { id: "a", color: "gray", pattern: "plain" } as Item,
  },
] as BoardPiece[];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function open(room: Partial<FittingRoom>) {
  const fetch = vi.fn(async (_url: string, init?: RequestInit) =>
    Response.json(
      init?.method === "POST"
        ? {}
        : { photo_url: null, is_paused: false, looks: [], ...room },
    ),
  );
  vi.stubGlobal("fetch", fetch);
  render(
    <SWRConfig value={{ provider: () => new Map() }}>
      <OutfitOnMe pieces={pieces} />
    </SWRConfig>,
  );
  await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
  await new Promise((resolve) => setTimeout(resolve));
  fireEvent.click(screen.getByRole("button", { name: "On me" }));
  const asked = () =>
    fetch.mock.calls.filter(([, init]) => init?.method === "POST");
  return { asked };
}

test("a saved picture is shown without asking for a new one", async () => {
  const look = {
    id: "1",
    item_ids: ["a", "b"],
    picture_url: "/me.webp",
    cutout_url: "/me-alone.webp",
    ready_at: null,
    failure: "",
  };
  const { asked } = await open({ photo_url: "/photo", looks: [look] });

  const picture = await screen.findByAltText("You in this outfit");
  expect(picture.getAttribute("src")).toBe("/me.webp");
  expect(asked()).toEqual([]);
});

test("a new outfit is asked for once", async () => {
  const { asked } = await open({ photo_url: "/photo" });

  await vi.waitFor(() => expect(asked()).toHaveLength(1));
  expect(JSON.parse(asked()[0][1]!.body as string)).toEqual({
    item_ids: ["b", "a"],
  });
});

test("nothing is asked for without a photo of the person", async () => {
  const { asked } = await open({});

  expect(await screen.findByText("Choose a photo")).toBeTruthy();
  expect(asked()).toEqual([]);
});
