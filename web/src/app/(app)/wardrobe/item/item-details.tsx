"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";
import { ItemForm } from "@/components/item-form";
import { ItemPhoto } from "@/components/item-photo";
import {
  deleteItem,
  fetchJson,
  ITEMS_URL,
  redrawItem,
  setInLaundry,
  updateItem,
} from "@/lib/api";
import { type Item, itemTitle } from "@/lib/items";
import { useRefresh } from "@/lib/use-refresh";

const PROBLEMS = {
  screenshot:
    "This looks like a screenshot. The photo itself would give a better shop picture.",
  small:
    "The clothing is small in this photo. A photo from closer by would give a better shop picture.",
};

export function ItemDetails({ id }: { id: string }) {
  const router = useRouter();
  const refresh = useRefresh();
  const {
    data: item,
    error,
    mutate,
  } = useSWR<Item>(`${ITEMS_URL}/${id}`, fetchJson, {
    // A new shop picture appears by itself.
    refreshInterval: (current) => (current?.picture_due ? 5000 : 0),
  });
  const { data: items = [] } = useSWR<Item[]>(ITEMS_URL, fetchJson);
  const [confirming, setConfirming] = useState(false);
  const [failure, setFailure] = useState<string>();

  if (error && !item) return <p role="alert">{error.message}</p>;
  if (!item) return <p className="text-muted">Loading…</p>;

  async function remove() {
    try {
      await deleteItem(id);
    } catch {
      setFailure("The item was not deleted. Please try again.");
      return;
    }
    await refresh();
    router.push("/wardrobe");
  }

  async function redraw() {
    try {
      await mutate(redrawItem(id), { revalidate: false });
      setFailure(undefined);
    } catch (error) {
      setFailure(error instanceof Error ? error.message : "Please try again.");
    }
    void refresh();
  }

  const next = items.find((other) => other.needs_check && other.id !== id);

  async function confirmDetails() {
    try {
      await mutate(updateItem(item!), { revalidate: false });
    } catch {
      setFailure("That was not saved. Please try again.");
      return;
    }
    void refresh();
    if (next) router.replace(`/wardrobe/item?id=${next.id}`);
  }

  async function toggleLaundry(inLaundry: boolean) {
    try {
      await mutate(setInLaundry(id, inLaundry), { revalidate: false });
      setFailure(undefined);
    } catch {
      setFailure("The laundry status was not saved. Please try again.");
    }
    void refresh();
  }

  return (
    <>
      <Link href="/wardrobe" className="text-sm text-muted underline">
        Back to wardrobe
      </Link>
      <h1 className="mt-2 text-xl font-semibold tracking-tight sm:mt-4 sm:text-2xl">
        {itemTitle(item)}
      </h1>
      <div className="mt-3 grid gap-4 sm:mt-6 sm:grid-cols-2 sm:gap-12">
        <div>
          <div className="flex items-center gap-4 sm:block">
            <div className="w-32 shrink-0 sm:w-full">
              <ItemPhoto item={item} />
            </div>
            <div className="flex grow flex-col gap-2 text-sm font-medium sm:mt-4 sm:flex-row">
              <button
                type="button"
                onClick={() => toggleLaundry(!item.in_laundry)}
                className="rounded-md border border-line bg-tile px-3 py-2.5"
              >
                {item.in_laundry ? "Mark as clean" : "Put in the laundry"}
              </button>
              <button
                type="button"
                disabled={item.picture_due}
                onClick={redraw}
                className="rounded-md border border-line bg-tile px-3 py-2.5"
              >
                {item.picture_due
                  ? "Making the picture…"
                  : item.has_redrawn
                    ? "Redo the shop picture"
                    : "Make a shop picture"}
              </button>
            </div>
          </div>
          {item.photo_problem && (
            <p className="mt-3 text-sm text-muted">
              {PROBLEMS[item.photo_problem]}
            </p>
          )}
          {failure && (
            <p role="alert" className="mt-3 text-sm text-alert">
              {failure}
            </p>
          )}
        </div>
        <div>
          {item.needs_check && (
            <div className="mb-3 flex items-center justify-between gap-4 text-sm">
              <p className="text-muted">Some of this may be wrong.</p>
              <button
                type="button"
                onClick={confirmDetails}
                className="shrink-0 rounded-md bg-ink px-4 py-2 font-medium text-page"
              >
                {next ? "Looks right, next" : "Looks right"}
              </button>
            </div>
          )}
          <ItemForm
            key={id}
            item={item}
            onChange={(changed) => {
              void mutate(changed, { revalidate: false });
              void refresh();
            }}
          />
          <div className="mt-4 flex items-center gap-5 text-sm sm:mt-10 sm:border-t sm:border-line sm:pt-6">
            {confirming ? (
              <>
                <button
                  type="button"
                  onClick={remove}
                  className="font-medium text-alert underline"
                >
                  Delete for good
                </button>
                <button type="button" onClick={() => setConfirming(false)}>
                  Keep it
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setConfirming(true)}
                className="text-alert"
              >
                Delete item
              </button>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
