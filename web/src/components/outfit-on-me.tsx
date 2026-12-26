"use client";

import { useRef, useState } from "react";
import useSWR from "swr";
import { fetchJson } from "@/lib/api";
import { itemIds } from "@/lib/favorites";
import { withoutJacket } from "@/lib/outfits";
import {
  findLook,
  type FittingRoom,
  type Look,
  redoLook,
  setBodyPhoto,
  TRY_ON_URL,
  tryOn,
} from "@/lib/try-on";
import { readyTime } from "@/lib/uploads";
import {
  FoldedOutfit,
  type OutfitBoardProps,
  OutfitFrame,
} from "./outfit-board";
import { OutfitCard } from "./outfit-card";
import { PhotoButton } from "./photo-button";
import { Slides } from "./slides";

const SLIDES = ["Folded together", "Each piece and you"];

/** An outfit folded together, piece by piece, or on a photo of its owner. */
export function OutfitOnMe(props: OutfitBoardProps) {
  const [slide, setSlide] = useState(0);
  const key = itemIds(withoutJacket(props.pieces)).join();
  // Another outfit shows its clothes first, in the same way as the one before.
  return <Views key={key} {...props} slide={slide} onSlide={setSlide} />;
}

type ViewsProps = OutfitBoardProps & {
  slide: number;
  onSlide: (slide: number) => void;
};

function Views({ pieces, fitsScreen, slide, onSlide }: ViewsProps) {
  const worn = withoutJacket(pieces);
  const [isOnMe, setIsOnMe] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string>();
  const { data: room, mutate } = useSWR<FittingRoom>(TRY_ON_URL, fetchJson, {
    refreshInterval: (now) =>
      findLook(now?.looks ?? [], worn)?.ready_at ? 4000 : 0,
  });
  const look = findLook(room?.looks ?? [], worn);

  async function run(action: () => Promise<unknown>) {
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

  async function show() {
    const now = room ?? (await mutate());
    // The card has room for the picture, but not for asking for a photo.
    if (slide === 0 || !now?.photo_url) setIsOnMe(true);
    if (now?.photo_url && !findLook(now.looks, worn)) {
      await run(() => tryOn(worn));
    }
  }

  function addPhoto(file: File) {
    void run(async () => {
      await setBodyPhoto(file);
      await tryOn(worn);
    });
  }

  return (
    <OutfitFrame pieces={pieces} fitsScreen={fitsScreen}>
      <Slides
        names={SLIDES}
        start={slide}
        onShow={onSlide}
        canSwipe={fitsScreen ?? false}
      >
        <FoldedOutfit pieces={pieces} fitsScreen={fitsScreen} />
        <OutfitCard pieces={pieces} fitsScreen={fitsScreen}>
          {look?.cutout_url ? (
            <button
              type="button"
              aria-label="See the whole picture"
              onClick={() => setIsOnMe(true)}
              className="size-full"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={look.cutout_url}
                alt="You, wearing these clothes"
                className="size-full object-contain drop-shadow-[0_4px_7px_rgb(40_34_24/0.3)]"
              />
            </button>
          ) : problem || look?.failure ? (
            <div className="text-center text-xs">
              <p role="alert" className="text-alert">
                {problem ?? look?.failure}
              </p>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  run(() => (look ? redoLook(look.id) : tryOn(worn)))
                }
                className="mt-2 underline"
              >
                Try again
              </button>
            </div>
          ) : look || busy ? (
            <p role="status" className="text-center text-xs">
              {statusOf(look, room?.is_paused ?? false)}
            </p>
          ) : (
            <button
              type="button"
              onClick={show}
              className="rounded-md border border-line bg-tile px-3 py-2 text-xs font-medium"
            >
              See it on me
            </button>
          )}
        </OutfitCard>
      </Slides>
      {isOnMe && (
        // The picture is this wide, so only its sides are ever cut off.
        <div className="aspect-9/7" />
      )}
      {isOnMe && (
        <div className="absolute inset-0 flex items-center justify-center overflow-hidden rounded-lg bg-backdrop">
          {look?.picture_url && <Picture url={look.picture_url} />}
          {!look?.picture_url && (
            <div className="max-w-72 px-5 pb-8 text-center text-sm">
              {problem ? (
                <p role="alert" className="text-alert">
                  {problem}
                </p>
              ) : room && !room.photo_url && !busy ? (
                <p>
                  Add a photo of yourself, alone, facing the camera and from
                  head to shoes. Only you can see it here. Cloudflare&apos;s AI
                  uses it to make the picture.
                </p>
              ) : (
                <p role="status">{statusOf(look, room?.is_paused ?? false)}</p>
              )}
              {room && !room.photo_url && (
                <PhotoButton
                  label={busy ? "Sending…" : "Choose a photo"}
                  disabled={busy}
                  onChoose={addPhoto}
                  className="mt-4 rounded-md bg-ink px-4 py-2.5 font-medium text-page disabled:opacity-50"
                />
              )}
            </div>
          )}
        </div>
      )}
      <div className="pointer-events-none absolute inset-x-2 bottom-2 flex items-end justify-between gap-2 text-xs font-medium *:pointer-events-auto">
        {(isOnMe || slide === 0) && (
          <button
            type="button"
            onClick={() => (isOnMe ? setIsOnMe(false) : show())}
            className="rounded-md border border-line bg-tile px-3 py-2"
          >
            {isOnMe ? "Clothes" : "On me"}
          </button>
        )}
        {isOnMe && look && (look.picture_url || look.failure) && (
          <button
            type="button"
            disabled={busy || look.ready_at !== null}
            onClick={() => run(() => redoLook(look.id))}
            className="rounded-md border border-line bg-tile px-3 py-2"
          >
            {look.ready_at
              ? `New one around ${readyTime(new Date(look.ready_at), new Date())}`
              : "Redo"}
          </button>
        )}
      </div>
    </OutfitFrame>
  );
}

/** Opens as large as the screen allows when tapped. */
function Picture({ url }: { url: string }) {
  const large = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        type="button"
        aria-label="Enlarge"
        onClick={() => large.current?.showModal()}
        className="size-full cursor-zoom-in"
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={url}
          alt="You in this outfit"
          className="size-full object-cover"
        />
      </button>
      <dialog
        ref={large}
        aria-label="You in this outfit"
        onClick={() => large.current?.close()}
        className="m-auto bg-transparent backdrop:bg-ink/80"
      >
        <button type="button" aria-label="Close" className="block">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={url}
            alt=""
            className="max-h-[92dvh] max-w-[94vw] rounded-lg"
          />
        </button>
      </dialog>
    </>
  );
}

function statusOf(look: Look | undefined, isPaused: boolean): string {
  if (look?.failure) return `${look.failure} Tap Redo to try again.`;
  if (!look?.ready_at) return "One moment…";
  const time = readyTime(new Date(look.ready_at), new Date());
  return isPaused
    ? `Today's free pictures are used up. This one follows ${time}.`
    : `Making your picture. It is ready around ${time}, and is kept for next time.`;
}
