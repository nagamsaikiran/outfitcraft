"use client";

import { useState } from "react";
import useSWR from "swr";
import { Field } from "@/components/field";
import { PhotoButton } from "@/components/photo-button";
import { fetchJson } from "@/lib/api";
import {
  deleteBodyPhoto,
  type FittingRoom,
  setBodyPhoto,
  TRY_ON_URL,
} from "@/lib/try-on";

/** The photo that outfits are tried on with. */
export function BodyPhoto() {
  const { data: room, mutate } = useSWR<FittingRoom>(TRY_ON_URL, fetchJson);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string>();

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem(undefined);
    try {
      await action();
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "Please try again.");
    }
    await mutate();
    setBusy(false);
  }

  return (
    <Field
      label="Photo for trying on"
      value={room?.photo_url ? "Added" : "None"}
      help="A photo of yourself, alone, facing the camera and from head to shoes. A new photo, or removing it, also deletes the pictures made with it."
    >
      <div className="flex items-center gap-4 text-sm">
        {room?.photo_url && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={room.photo_url}
            alt="You"
            className="h-28 rounded-lg bg-backdrop object-contain"
          />
        )}
        <PhotoButton
          label={
            busy
              ? "One moment…"
              : room?.photo_url
                ? "Replace"
                : "Choose a photo"
          }
          disabled={busy}
          onChoose={(file) => void run(() => setBodyPhoto(file))}
          className="rounded-md border border-line bg-tile px-4 py-2.5 font-medium"
        />
        {room?.photo_url && (
          <button
            type="button"
            disabled={busy}
            onClick={() => run(deleteBodyPhoto)}
            className="underline"
          >
            Remove
          </button>
        )}
      </div>
      {problem && (
        <p role="alert" className="mt-3 text-sm text-alert">
          {problem}
        </p>
      )}
    </Field>
  );
}
