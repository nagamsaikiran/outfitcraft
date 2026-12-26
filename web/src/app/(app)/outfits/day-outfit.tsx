"use client";

import Link from "next/link";
import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { OutfitNotes } from "@/components/notes";
import { OutfitOnMe } from "@/components/outfit-on-me";
import { PhoneSheet } from "@/components/phone-sheet";
import { fetchJson, sendJson, updateItem } from "@/lib/api";
import {
  addFavorite,
  deleteFavorite,
  type Favorite,
  FAVORITES_URL,
  findFavorite,
  itemIds,
} from "@/lib/favorites";
import { type Fit, type Item, OCCASIONS } from "@/lib/items";
import {
  describeWeather,
  formatDay,
  type Outfit,
  WEEKS_URL,
  withoutJacket,
} from "@/lib/outfits";
import { useRefresh } from "@/lib/use-refresh";
import { AddJacket, OutfitPiece } from "./outfit-piece";

type DayOutfitProps = {
  outfit: Outfit;
  today: string;
};

export function DayOutfit({ outfit, today }: DayOutfitProps) {
  const { mutate } = useSWRConfig();
  const refresh = useRefresh();
  const { data: favorites = [] } = useSWR<Favorite[]>(FAVORITES_URL, fetchJson);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();

  const weekUrl = `${WEEKS_URL}${today}`;
  const dayUrl = `${weekUrl}/${outfit.day}`;
  // A favorite is the look. Its jacket for outside depends on the day.
  const look = withoutJacket(outfit.pieces);
  const hasJacket = outfit.pieces.some(({ slot }) => slot === "jacket");
  const favorite = findFavorite(favorites, look);
  const isToday = outfit.day === today;

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    try {
      await action();
      setFailure(undefined);
      await refresh();
    } catch (error) {
      setFailure(error instanceof Error ? error.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function change(
    method: "POST" | "PUT" | "DELETE",
    url: string,
    body?: unknown,
  ) {
    return run(() =>
      mutate(weekUrl, sendJson<Outfit[]>(method, url, body), {
        revalidate: false,
      }),
    );
  }

  function setAside(item: Item, fit: Fit) {
    return run(() => updateItem({ ...item, fit }));
  }

  return (
    <>
      <div className="mt-4 flex items-center justify-between gap-3 sm:mt-6">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          {formatDay(outfit.day, {
            weekday: "long",
            month: "long",
            day: "numeric",
          })}
        </h1>
        {!outfit.worn && (
          <select
            aria-label="Occasion"
            value={outfit.occasion}
            disabled={busy}
            onChange={(event) =>
              change("PUT", `${dayUrl}/occasion`, {
                occasion: event.target.value,
              })
            }
            className="rounded-md border border-line bg-tile py-2 pr-1 pl-2 capitalize"
          >
            {OCCASIONS.map((occasion) => (
              <option key={occasion}>{occasion}</option>
            ))}
          </select>
        )}
      </div>
      <WeatherLine
        outfit={outfit}
        busy={busy}
        onChange={(forWeather) =>
          change("PUT", `${dayUrl}/for-weather`, { for_weather: forWeather })
        }
      />

      {outfit.pieces.length === 0 ? (
        <NothingToWear missing={outfit.missing} />
      ) : (
        <div className="mt-3 grid gap-2 sm:mt-6 sm:gap-8 md:grid-cols-2 md:gap-12">
          <div>
            <OutfitOnMe pieces={outfit.pieces} fitsScreen />
            <div className="mt-3 flex items-center gap-2 sm:mt-5 sm:gap-3">
              {outfit.worn ? (
                <>
                  <p className="font-medium">You wore this.</p>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      change("PUT", `${weekUrl}/worn`, { worn: false })
                    }
                    className="text-sm underline"
                  >
                    Undo
                  </button>
                </>
              ) : (
                <>
                  {isToday && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        change("PUT", `${weekUrl}/worn`, { worn: true })
                      }
                      className="grow rounded-md bg-ink px-3 py-2.5 text-sm font-medium text-page"
                    >
                      Wore this
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => change("POST", `${dayUrl}/another`)}
                    className="grow rounded-md border border-line bg-tile px-3 py-2.5 text-sm font-medium"
                  >
                    Suggest another
                  </button>
                </>
              )}
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  run(() =>
                    favorite ? deleteFavorite(favorite.id) : addFavorite(look),
                  )
                }
                aria-label="Favorite"
                aria-pressed={favorite !== undefined}
                title={favorite ? "Remove from favorites" : "Add to favorites"}
                className="ml-auto p-2"
              >
                <Heart filled={favorite !== undefined} />
              </button>
            </div>
            {failure && (
              <p role="alert" className="mt-3 text-sm text-alert">
                {failure}
              </p>
            )}
          </div>

          <div className="flex gap-2 sm:block sm:space-y-7">
            {/* A new outfit closes the sheet, so that it can be seen. */}
            <PhoneSheet
              key={itemIds(outfit.pieces).join()}
              label="Change clothes"
            >
              <ul className="divide-y divide-line border-y border-line">
                {outfit.pieces.map((piece) => (
                  <OutfitPiece
                    key={piece.slot}
                    piece={piece}
                    optionsUrl={`${dayUrl}/options/${piece.slot}`}
                    worn={outfit.worn}
                    busy={busy}
                    onSwap={(itemId) =>
                      change("PUT", `${dayUrl}/swap`, { item_id: itemId })
                    }
                    onMisfit={(fit) => setAside(piece.item, fit)}
                    onTakeOff={
                      piece.slot === "jacket"
                        ? () => change("DELETE", `${dayUrl}/jacket`)
                        : undefined
                    }
                  />
                ))}
                {!hasJacket && !outfit.worn && (
                  <AddJacket
                    optionsUrl={`${dayUrl}/options/jacket`}
                    busy={busy}
                    onAdd={(itemId) =>
                      change("PUT", `${dayUrl}/swap`, { item_id: itemId })
                    }
                  />
                )}
              </ul>
            </PhoneSheet>
            <PhoneSheet label="Tips">
              <OutfitNotes outfit={outfit} />
            </PhoneSheet>
          </div>
        </div>
      )}
    </>
  );
}

type WeatherLineProps = {
  outfit: Outfit;
  busy: boolean;
  onChange: (forWeather: boolean) => void;
};

function WeatherLine({ outfit, busy, onChange }: WeatherLineProps) {
  const forWeather = outfit.for_weather;
  if (!outfit.place) {
    return (
      <p className="mt-1 text-sm text-muted sm:text-base">
        <Link href="/settings" className="underline">
          Set your location
        </Link>{" "}
        to dress for the weather.
      </p>
    );
  }
  if (!outfit.weather) {
    return (
      <p className="mt-1 text-sm text-muted sm:text-base">
        No forecast for {outfit.place} right now, so this assumes a mild day.
      </p>
    );
  }
  return (
    <p className="mt-1 text-sm text-muted sm:text-base">
      Feels like {describeWeather(outfit.weather, navigator.language)} in{" "}
      {outfit.place.split(",")[0]}.{" "}
      {!outfit.worn && (
        <button
          type="button"
          disabled={busy}
          onClick={() => onChange(!forWeather)}
          className="underline"
        >
          {forWeather ? "Dress for looks" : "Dress for the weather"}
        </button>
      )}
    </p>
  );
}

function Heart({ filled }: { filled: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden
      className={`size-6 stroke-ink stroke-[1.5] ${filled ? "fill-ink" : "fill-none"}`}
    >
      <path d="M12 20S4 15 4 9.2A4.2 4.2 0 0 1 12 7.4a4.2 4.2 0 0 1 8 1.8C20 15 12 20 12 20Z" />
    </svg>
  );
}

function NothingToWear({ missing }: { missing: string[] }) {
  return (
    <div className="mt-10">
      <p className="font-medium">There is no complete outfit for this day.</p>
      <p className="mt-2 max-w-md text-muted">
        You need a clean {missing.join(" and a clean ")}. Add clothes with a
        type, or mark your laundry as done.
      </p>
      <div className="mt-5 flex gap-5 text-sm font-medium">
        <Link href="/wardrobe/add" className="underline">
          Add clothes
        </Link>
        <Link href="/laundry" className="underline">
          Open laundry
        </Link>
      </div>
    </div>
  );
}
