"use client";

import { useState } from "react";
import useSWR from "swr";
import { ItemPhoto } from "@/components/item-photo";
import { fetchJson, finishLaundry, ITEMS_URL, setInLaundry } from "@/lib/api";
import { type Item, itemTitle } from "@/lib/items";
import { useRefresh } from "@/lib/use-refresh";

export default function LaundryPage() {
  const { data: items, error } = useSWR<Item[]>(ITEMS_URL, fetchJson);
  const refresh = useRefresh();
  const [failed, setFailed] = useState(false);

  async function run(change: () => Promise<unknown>) {
    try {
      await change();
      setFailed(false);
    } catch {
      setFailed(true);
    }
    await refresh();
  }

  if (error && !items) return <p role="alert">{error.message}</p>;
  if (!items) return <p className="text-muted">Loading…</p>;

  const dirty = items.filter((item) => item.in_laundry);

  return (
    <>
      <div className="flex min-h-10 items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Laundry
        </h1>
        {dirty.length > 0 && (
          <button
            type="button"
            onClick={() => run(finishLaundry)}
            className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
          >
            All clean
          </button>
        )}
      </div>
      <p className="mt-1 max-w-md text-sm sm:text-base text-muted">
        {dirty.length > 0
          ? "These are left out of your outfits until they are clean."
          : "Everything is clean. Clothes come here after you mark an outfit as worn."}
      </p>
      {failed && (
        <p role="alert" className="mt-3 text-sm text-alert">
          That was not saved. Please try again.
        </p>
      )}

      <ul className="mt-3 divide-y divide-line sm:mt-6 sm:grid sm:grid-cols-3 sm:gap-x-5 sm:gap-y-6 sm:divide-y-0 lg:grid-cols-4">
        {dirty.map((item) => (
          <li
            key={item.id}
            className="flex items-center gap-3 py-1.5 sm:block sm:py-0"
          >
            <div className="w-12 shrink-0 sm:w-full">
              <ItemPhoto item={item} />
            </div>
            <div className="flex grow items-baseline sm:mt-2 justify-between gap-2 text-sm">
              <p className="font-medium">{itemTitle(item)}</p>
              <button
                type="button"
                aria-label={`${itemTitle(item)} is clean`}
                onClick={() => run(() => setInLaundry(item.id, false))}
                className="p-2 text-muted underline sm:p-0"
              >
                Clean
              </button>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
