"use client";

import { useId, useRef, useState } from "react";
import { updateItem } from "@/lib/api";
import {
  CATEGORIES,
  COLORS,
  type Color,
  DETAILS,
  type Fit,
  FIT_LABELS,
  HAS_DETAILS,
  type Item,
  OCCASIONS,
  PATTERNS,
  WARMTHS,
} from "@/lib/items";
import { Choice } from "./choice";
import { Field, Fields } from "./field";

const PHOTO_LABELS = {
  redrawn: "Shop style",
  cutout: "Background removed",
  original: "Original",
};

type ItemFormProps = {
  item: Item;
  onChange: (item: Item) => void;
};

function toggled<T>(chosen: T[], option: T): T[] {
  return chosen.includes(option)
    ? chosen.filter((other) => other !== option)
    : [...chosen, option];
}

/** Edits an item. Every change is saved as it is made. */
export function ItemForm({ item, onChange }: ItemFormProps) {
  const [error, setError] = useState<string>();
  const [name, setName] = useState(item.name);
  const [price, setPrice] = useState(item.price?.toString() ?? "");
  const id = useId();
  const latestSave = useRef(0);

  async function save(changes: Partial<Item>) {
    const updated = { ...item, ...changes };
    const thisSave = ++latestSave.current;
    onChange(updated);
    try {
      const saved = await updateItem(updated);
      // A slow reply must not undo a change made after it was sent.
      if (thisSave === latestSave.current) onChange(saved);
      setError(undefined);
    } catch {
      onChange(item);
      setError("That change was not saved. Please try again.");
    }
  }

  function savePrice() {
    const amount = price.trim() === "" ? null : Number(price);
    if (amount !== item.price) void save({ price: amount });
  }

  return (
    <div className="space-y-4 sm:space-y-6">
      <Fields>
        <Field label="Type" value={item.category ?? "Choose"}>
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((category) => (
              <Choice
                key={category}
                label={category}
                selected={item.category === category}
                onSelect={() => save({ category })}
              />
            ))}
          </div>
        </Field>

        <Field label="Color" value={item.color}>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(COLORS) as Color[]).map((color) => (
              <button
                key={color}
                type="button"
                aria-label={color}
                aria-pressed={item.color === color}
                title={color}
                onClick={() => save({ color })}
                style={{ backgroundColor: COLORS[color] }}
                className={`size-9 rounded-full border border-line ${
                  item.color === color
                    ? "ring-2 ring-ink ring-offset-2 ring-offset-page"
                    : ""
                }`}
              />
            ))}
          </div>
        </Field>

        <Field label="Pattern" value={item.pattern}>
          <div className="flex flex-wrap gap-2">
            {PATTERNS.map((pattern) => (
              <Choice
                key={pattern}
                label={pattern}
                selected={item.pattern === pattern}
                onSelect={() => save({ pattern })}
              />
            ))}
          </div>
        </Field>

        {item.category && HAS_DETAILS.includes(item.category) && (
          <Field
            label="Details"
            value={item.details?.join(", ") || "None"}
            help="The shop picture keeps these and adds nothing else."
          >
            <div className="flex flex-wrap gap-2">
              {DETAILS.map((detail) => (
                <Choice
                  key={detail}
                  label={detail}
                  selected={item.details?.includes(detail) ?? false}
                  onSelect={() =>
                    save({ details: toggled(item.details ?? [], detail) })
                  }
                />
              ))}
            </div>
          </Field>
        )}

        <Field
          label="Wear it for"
          value={item.occasions.join(", ") || "Choose"}
        >
          <div className="flex flex-wrap gap-2">
            {OCCASIONS.map((occasion) => (
              <Choice
                key={occasion}
                label={occasion}
                selected={item.occasions.includes(occasion)}
                onSelect={() =>
                  save({ occasions: toggled(item.occasions, occasion) })
                }
              />
            ))}
          </div>
        </Field>

        <Field label="Warmth" value={item.warmth}>
          <div className="flex flex-wrap gap-2">
            {WARMTHS.map((warmth) => (
              <Choice
                key={warmth}
                label={warmth}
                selected={item.warmth === warmth}
                onSelect={() => save({ warmth })}
              />
            ))}
          </div>
        </Field>

        <Field label="Fit" value={FIT_LABELS[item.fit]}>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(FIT_LABELS) as Fit[]).map((fit) => (
              <Choice
                key={fit}
                label={FIT_LABELS[fit]}
                selected={item.fit === fit}
                onSelect={() => save({ fit })}
              />
            ))}
          </div>
        </Field>

        <Field label="Photo" value={PHOTO_LABELS[item.photo]}>
          <div className="flex flex-wrap gap-2">
            {item.has_redrawn && (
              <Choice
                label={PHOTO_LABELS.redrawn}
                selected={item.photo === "redrawn"}
                onSelect={() => save({ photo: "redrawn" })}
              />
            )}
            <Choice
              label={PHOTO_LABELS.cutout}
              selected={item.photo === "cutout"}
              onSelect={() => save({ photo: "cutout" })}
            />
            <Choice
              label={PHOTO_LABELS.original}
              selected={item.photo === "original"}
              onSelect={() => save({ photo: "original" })}
            />
          </div>
        </Field>
      </Fields>

      <div className="grid grid-cols-[1fr_7rem] gap-4">
        <div>
          <label htmlFor={`${id}-name`} className="text-sm font-medium">
            Name <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id={`${id}-name`}
            value={name}
            maxLength={80}
            onChange={(event) => setName(event.target.value)}
            onBlur={() =>
              name.trim() !== item.name && save({ name: name.trim() })
            }
            className="mt-2 block w-full rounded-md border border-line bg-tile px-3 py-2"
          />
        </div>

        <div>
          <label htmlFor={`${id}-price`} className="text-sm font-medium">
            Price <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id={`${id}-price`}
            type="number"
            inputMode="decimal"
            min={0}
            max={1_000_000}
            step="0.01"
            value={price}
            onChange={(event) => setPrice(event.target.value)}
            onBlur={savePrice}
            className="mt-2 block w-full rounded-md border border-line bg-tile px-3 py-2"
          />
        </div>
      </div>

      {error && (
        <p role="alert" className="text-sm text-alert">
          {error}
        </p>
      )}
    </div>
  );
}
