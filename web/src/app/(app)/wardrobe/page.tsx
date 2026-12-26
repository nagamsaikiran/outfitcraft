"use client";

import Link from "next/link";
import { useState } from "react";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { ItemPhoto } from "@/components/item-photo";
import { useIsPhone } from "@/lib/use-is-phone";
import { fetchJson, ITEMS_URL } from "@/lib/api";
import { FIT_LABELS, GROUPS, type Item, itemTitle } from "@/lib/items";

export default function WardrobePage() {
  const { data: items, error } = useSWR<Item[]>(ITEMS_URL, fetchJson);
  const isPhone = useIsPhone();
  const [shownLabel, setShownLabel] = useState("All");

  if (error && !items) {
    return (
      <p role="alert">Your wardrobe could not be loaded. {error.message}</p>
    );
  }
  if (!items) return <p className="text-muted">Loading your wardrobe…</p>;
  if (items.length === 0) return <EmptyWardrobe />;

  const shelves = [
    { label: "Needs a type", items: items.filter((i) => !i.category) },
    ...GROUPS.map(({ label, categories }) => ({
      label,
      items: categories.flatMap((c) => items.filter((i) => i.category === c)),
    })),
  ].filter((shelf) => shelf.items.length > 0);
  const choices = [
    { label: "All", items },
    { label: "To check", items: items.filter((i) => i.needs_check) },
    ...shelves,
    { label: "Set aside", items: items.filter((i) => i.fit !== "good") },
  ].filter((choice) => choice.items.length > 0);
  const shown =
    choices.find((choice) => choice.label === shownLabel) ?? choices[0];

  return (
    <>
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Wardrobe
        </h1>
        <div className="flex items-center gap-5 text-sm font-medium">
          <Link href="/wardrobe/insights" className="underline">
            Insights
          </Link>
          <Link
            href="/wardrobe/add"
            className="rounded-md bg-ink px-4 py-2 text-page"
          >
            Add clothes
          </Link>
        </div>
      </div>

      <div className="-mx-4 mt-3 flex gap-2 overflow-x-auto sm:mt-5 px-4 py-1 sm:mx-0 sm:flex-wrap sm:px-0">
        {choices.map(({ label }) => (
          <Choice
            key={label}
            label={label}
            selected={label === shown.label}
            onSelect={() => setShownLabel(label)}
          />
        ))}
      </div>

      {isPhone && shown.label === "All" ? (
        <Shelves shelves={shelves} onOpen={setShownLabel} />
      ) : (
        <ul className="mt-4 grid grid-cols-3 gap-x-3 gap-y-5 sm:mt-6 sm:gap-x-5 sm:gap-y-6 lg:grid-cols-4">
          {shown.items.map((item) => (
            <li key={item.id}>
              <ItemLink item={item} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

type ShelvesProps = {
  shelves: { label: string; items: Item[] }[];
  onOpen: (label: string) => void;
};

/** Rows to swipe, so that a large wardrobe does not make a long page. */
function Shelves({ shelves, onOpen }: ShelvesProps) {
  return shelves.map(({ label, items }) => (
    <section key={label} className="mt-3">
      <div className="flex justify-between text-sm">
        <h2 className="font-medium">
          {label} <span className="font-normal text-muted">{items.length}</span>
        </h2>
        {items.length > 3 && (
          <button
            type="button"
            aria-label={`See all ${label.toLowerCase()}`}
            onClick={() => onOpen(label)}
            className="text-muted underline"
          >
            See all
          </button>
        )}
      </div>
      <ul className="-mx-4 mt-1.5 flex gap-3 overflow-x-auto px-4 pb-1">
        {items.map((item) => (
          <li key={item.id} className="w-24 shrink-0">
            <ItemLink item={item} />
          </li>
        ))}
      </ul>
    </section>
  ));
}

function ItemLink({ item }: { item: Item }) {
  return (
    <Link
      href={`/wardrobe/item?id=${item.id}`}
      className="block text-xs sm:text-sm"
    >
      <ItemPhoto item={item} />
      <p className="mt-1.5 truncate font-medium sm:mt-2">{itemTitle(item)}</p>
      <p className="truncate text-muted first-letter:uppercase">
        {statusOf(item)}
      </p>
    </Link>
  );
}

function statusOf(item: Item): string {
  if (!item.category) return "Needs a type";
  if (item.needs_check) return "To check";
  if (item.fit !== "good") return FIT_LABELS[item.fit];
  if (item.in_laundry) return "In the laundry";
  return item.occasions.join(", ");
}

function EmptyWardrobe() {
  return (
    <div className="py-16">
      <h1 className="text-2xl font-semibold tracking-tight">
        Your wardrobe is empty
      </h1>
      <p className="mt-3 max-w-md text-muted">
        Add photos of your clothes, laid flat, on a hanger or worn. Each piece
        gets its own clean picture.
      </p>
      <Link
        href="/wardrobe/add"
        className="mt-6 inline-block rounded-md bg-ink px-4 py-2.5 text-sm font-medium text-page"
      >
        Add your first clothes
      </Link>
    </div>
  );
}
