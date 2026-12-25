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
};

export function OutfitPiece({
  piece,
  optionsUrl,
  worn,
  busy,
  onSwap,
  onMisfit,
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
          {piece.carry && <p className="text-muted">Carry it</p>}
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
