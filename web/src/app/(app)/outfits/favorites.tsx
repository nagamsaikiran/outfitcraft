"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";
import { Gallery, GalleryItem } from "@/components/gallery";
import { OutfitBoard } from "@/components/outfit-board";
import { fetchJson, sendJson } from "@/lib/api";
import {
  deleteFavorite,
  type Favorite,
  FAVORITES_URL,
  itemIds,
} from "@/lib/favorites";
import { FIT_LABELS, type Item, itemTitle } from "@/lib/items";
import { LOOK_SLOTS, WEEKS_URL } from "@/lib/outfits";
import { useRefresh } from "@/lib/use-refresh";

type FavoritesProps = { today: string; tomorrow: string };

export function Favorites({ today, tomorrow }: FavoritesProps) {
  const router = useRouter();
  const refresh = useRefresh();
  const { data: favorites, error } = useSWR<Favorite[]>(
    FAVORITES_URL,
    fetchJson,
  );
  const [failure, setFailure] = useState<string>();

  if (error && !favorites) {
    return (
      <p role="alert" className="mt-8">
        {error.message}
      </p>
    );
  }
  if (!favorites) return <p className="mt-8 text-muted">Loading…</p>;

  async function run(action: () => Promise<unknown>, goTo?: string) {
    try {
      await action();
      setFailure(undefined);
      await refresh();
      if (goTo) router.push(goTo);
    } catch (error) {
      setFailure(error instanceof Error ? error.message : "Please try again.");
    }
  }

  function wear(favorite: Favorite, day: string, page: string) {
    return run(
      () =>
        sendJson("PUT", `${WEEKS_URL}${today}/${day}/look`, {
          item_ids: itemIds(favorite.pieces),
        }),
      page,
    );
  }

  return (
    <>
      <h1 className="mt-4 text-xl sm:mt-6 sm:text-2xl font-semibold tracking-tight">
        Favorites
      </h1>
      {favorites.length === 0 && (
        <p className="mt-2 max-w-md text-muted">
          Tap the heart under an outfit you like, and it is kept here.
        </p>
      )}
      {failure && (
        <p role="alert" className="mt-3 text-sm text-alert">
          {failure}
        </p>
      )}
      <div className="mt-4 sm:mt-6">
        <Gallery>
          {favorites.map((favorite) => (
            <GalleryItem key={favorite.id}>
              <OutfitBoard pieces={favorite.pieces} />
              <p className="mt-2 font-medium">
                {favorite.pieces
                  .filter(({ slot }) => LOOK_SLOTS.includes(slot))
                  .map(({ item }) => itemTitle(item))
                  .join(", ")}
              </p>
              {favorite.pieces
                .filter(({ item }) => obstacle(item))
                .map(({ item }) => (
                  <p key={item.id} className="text-alert">
                    {itemTitle(item)}: {obstacle(item)}
                  </p>
                ))}
              <p className="flex flex-wrap gap-x-4 text-muted">
                <button
                  type="button"
                  onClick={() => wear(favorite, today, "/outfits")}
                  className="py-2 underline"
                >
                  Wear today
                </button>
                <button
                  type="button"
                  onClick={() =>
                    wear(favorite, tomorrow, "/outfits?show=tomorrow")
                  }
                  className="py-2 underline"
                >
                  Tomorrow
                </button>
                <button
                  type="button"
                  onClick={() => run(() => deleteFavorite(favorite.id))}
                  className="py-2 underline"
                >
                  Remove
                </button>
              </p>
            </GalleryItem>
          ))}
        </Gallery>
      </div>
    </>
  );
}

/** Says what keeps an item from being worn right now, if anything. */
function obstacle(item: Item): string | undefined {
  if (item.fit !== "good") return FIT_LABELS[item.fit].toLowerCase();
  return item.in_laundry ? "in the laundry" : undefined;
}
