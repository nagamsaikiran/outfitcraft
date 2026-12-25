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
} from "@/lib/api";
import { type Item, itemTitle } from "@/lib/items";
import { useRefresh } from "@/lib/use-refresh";

export function ItemDetails({ id }: { id: string }) {
  const router = useRouter();
  const refresh = useRefresh();
  const {
    data: item,
    error,
    mutate,
  } = useSWR<Item>(`${ITEMS_URL}/${id}`, fetchJson);
  const [confirming, setConfirming] = useState(false);
  const [redrawing, setRedrawing] = useState(false);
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
    setRedrawing(true);
    try {
      await mutate(redrawItem(id), { revalidate: false });
      setFailure(undefined);
    } catch (error) {
      setFailure(error instanceof Error ? error.message : "Please try again.");
    }
    setRedrawing(false);
    void refresh();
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
                disabled={redrawing}
                onClick={redraw}
                className="rounded-md border border-line bg-tile px-3 py-2.5"
              >
                {redrawing
                  ? "Making the picture…"
                  : item.has_redrawn
                    ? "Redo the shop picture"
                    : "Make a shop picture"}
              </button>
            </div>
          </div>
          {failure && (
            <p role="alert" className="mt-3 text-sm text-alert">
              {failure}
            </p>
          )}
        </div>
        <div>
          <ItemForm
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
