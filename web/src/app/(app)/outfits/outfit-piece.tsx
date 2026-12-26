"use client";

import { useState } from "react";
import useSWR from "swr";
import { ItemPhoto } from "@/components/item-photo";
import { fetchJson } from "@/lib/api";
import { type Fit, FIT_LABELS, itemTitle } from "@/lib/items";
import type { Piece, SwapOption } from "@/lib/outfits";

type OutfitPieceProps = {
  piece: Piece;
  optionsUrl: string;
  worn: boolean;
  busy: boolean;
  onSwap: (itemId: string) => void;
  onMisfit: (fit: Fit) => void;
  /** Only for pieces an outfit can do without. */
  onTakeOff?: () => void;
};

export function OutfitPiece({
  piece,
  optionsUrl,
  worn,
  busy,
  onSwap,
  onMisfit,
  onTakeOff,
}: OutfitPieceProps) {
  const [open, setOpen] = useState(false);

  const setAside = piece.item.fit !== "good";

  return (
    <li className="py-3">
      <div className="flex items-center gap-3 text-sm">
        <div className="w-14 shrink-0">
          <ItemPhoto item={piece.item} />
        </div>
        <div className="grow">
          <p className="font-medium">{itemTitle(piece.item)}</p>
          {piece.outside && (
            <p className="text-muted">
              {piece.carry ? "Carry it" : "For outside"}
            </p>
          )}
          {piece.wash_first && <p className="text-alert">Wash first</p>}
        </div>
        {setAside ? (
          <p className="text-muted">{FIT_LABELS[piece.item.fit]}, set aside</p>
        ) : (
          <button
            type="button"
            disabled={busy}
            aria-label={`Change ${piece.slot}`}
            aria-expanded={open}
            onClick={() => setOpen(!open)}
            className="p-2 text-muted underline"
          >
            {open ? "Close" : worn ? "Doesn't fit?" : "Change"}
          </button>
        )}
      </div>
      {open && !setAside && (
        <>
          {!worn && (
            <SwapOptions
              url={optionsUrl}
              onChoose={(itemId) => {
                setOpen(false);
                onSwap(itemId);
              }}
            />
          )}
          {!worn && onTakeOff && (
            <button
              type="button"
              onClick={onTakeOff}
              className="mt-3 text-sm underline"
            >
              Leave it out
            </button>
          )}
          <p className="mt-3 flex flex-wrap gap-x-4 text-sm text-muted">
            {!worn && "Doesn't fit?"}
            {(["tight", "loose"] as const).map((fit) => (
              <button
                key={fit}
                type="button"
                onClick={() => {
                  setOpen(false);
                  onMisfit(fit);
                }}
                className="underline"
              >
                {FIT_LABELS[fit]}
              </button>
            ))}
          </p>
        </>
      )}
    </li>
  );
}

type AddJacketProps = {
  optionsUrl: string;
  busy: boolean;
  onAdd: (itemId: string) => void;
};

/** Offers a jacket as part of the look, such as a blazer. */
export function AddJacket({ optionsUrl, busy, onAdd }: AddJacketProps) {
  const [open, setOpen] = useState(false);
  return (
    <li className="py-3 text-sm">
      <button
        type="button"
        disabled={busy}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="py-2 underline"
      >
        {open ? "Close" : "Add a jacket to the look"}
      </button>
      {open && <SwapOptions url={optionsUrl} onChoose={onAdd} />}
    </li>
  );
}

function SwapOptions({
  url,
  onChoose,
}: {
  url: string;
  onChoose: (itemId: string) => void;
}) {
  const { data: options, error } = useSWR<SwapOption[]>(url, fetchJson, {
    revalidateOnMount: true,
  });

  if (error) return <p className="mt-3 text-sm text-alert">{error.message}</p>;
  if (!options) return <p className="mt-3 text-sm text-muted">Loading…</p>;
  if (options.length === 0) {
    return (
      <p className="mt-3 text-sm text-muted">Nothing else is clean for this.</p>
    );
  }

  return (
    <ul className="mt-3 flex gap-3 overflow-x-auto pb-2">
      {options.map(({ item, wash_first }) => (
        <li key={item.id} className="w-24 shrink-0">
          <button
            type="button"
            aria-label={`Wear ${itemTitle(item)}`}
            onClick={() => onChoose(item.id)}
            className="block w-full"
          >
            <ItemPhoto item={item} />
            {wash_first && (
              <span className="mt-1 block text-xs text-alert">Wash first</span>
            )}
          </button>
        </li>
      ))}
    </ul>
  );
}
