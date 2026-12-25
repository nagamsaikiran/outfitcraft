"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ItemForm } from "@/components/item-form";
import { ItemPhoto } from "@/components/item-photo";
import { addItem, redrawItem } from "@/lib/api";
import { type Item, itemTitle } from "@/lib/items";
import { shrinkPhoto } from "@/lib/shrink-photo";
import { useRefresh } from "@/lib/use-refresh";

type Upload = {
  id: string;
  fileName: string;
  item?: Item;
  /** True when the details were read from the photo. */
  filledIn?: boolean;
  error?: string;
  pictureStatus?: string;
};

export default function AddClothesPage() {
  const refresh = useRefresh();
  const picker = useRef<HTMLInputElement>(null);
  const [shownId, setShownId] = useState<string>();
  const [uploads, setUploads] = useState<Upload[]>([]);

  function change(id: string, changes: Partial<Upload>) {
    setUploads((current) =>
      current.map((u) => (u.id === id ? { ...u, ...changes } : u)),
    );
  }

  async function add(files: File[]) {
    const added = files.map((file) => ({
      id: crypto.randomUUID(),
      fileName: file.name,
      file,
    }));
    setUploads((current) => [
      ...current,
      ...added.map(({ id, fileName }) => ({ id, fileName })),
    ]);

    // One at a time, so a large batch does not overload the server.
    for (const { id, file } of added) {
      try {
        const item = await addItem(await shrinkPhoto(file));
        change(id, { item, filledIn: item.category !== null });
        if (item.category) await makeShopPicture(id, item.id);
      } catch (error) {
        change(id, { error: messageFor(error) });
      }
    }
    void refresh();
  }

  async function makeShopPicture(id: string, itemId: string) {
    change(id, { pictureStatus: "Making a shop-style picture…" });
    try {
      const { photo, photo_url, has_redrawn } = await redrawItem(itemId);
      setUploads((current) =>
        current.map((u) =>
          u.id === id && u.item
            ? {
                ...u,
                item: { ...u.item, photo, photo_url, has_redrawn },
                pictureStatus: undefined,
              }
            : u,
        ),
      );
      void refresh();
    } catch (error) {
      change(id, { pictureStatus: messageFor(error) });
    }
  }

  // One item at a time, so that a large batch does not make a long page.
  const shown = uploads.find((u) => u.id === shownId) ?? uploads[0];

  return (
    <>
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Add clothes
        </h1>
        {uploads.some((u) => u.item) && (
          <Link
            href="/wardrobe"
            onClick={() => setUploads([])}
            className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
          >
            Done
          </Link>
        )}
      </div>
      {!shown && (
        <p className="mt-2 max-w-md text-muted">
          One item per photo, laid flat or on a hanger. You can choose several
          photos at once.
        </p>
      )}

      <input
        ref={picker}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        hidden
        aria-label="Photos"
        onChange={(event) => {
          void add([...(event.target.files ?? [])]);
          event.target.value = "";
        }}
      />

      {uploads.length > 1 && (
        <ul className="-mx-4 mt-3 flex gap-2 overflow-x-auto px-4 py-1 sm:mx-0 sm:px-0">
          {uploads.map((upload) => (
            <li key={upload.id} className="size-14 shrink-0">
              <button
                type="button"
                aria-label={
                  upload.item ? itemTitle(upload.item) : upload.fileName
                }
                aria-pressed={upload === shown}
                onClick={() => setShownId(upload.id)}
                className={`block size-full overflow-hidden rounded-lg bg-backdrop ${
                  upload === shown ? "ring-2 ring-ink" : ""
                }`}
              >
                {upload.item ? (
                  <ItemPhoto item={upload.item} />
                ) : upload.error ? (
                  "!"
                ) : (
                  "…"
                )}
              </button>
            </li>
          ))}
        </ul>
      )}

      {shown && (
        <div key={shown.id} className="mt-4 sm:mt-8">
          {shown.item ? (
            <UploadedItem
              upload={shown}
              item={shown.item}
              onChange={(item) => {
                change(shown.id, { item });
                void refresh();
              }}
              onTyped={() => makeShopPicture(shown.id, shown.item!.id)}
            />
          ) : shown.error ? (
            <p role="alert" className="text-alert">
              {shown.fileName}: {shown.error}
            </p>
          ) : (
            <p className="text-muted">
              Reading {shown.fileName}… This can take a minute.
            </p>
          )}
        </div>
      )}

      <button
        type="button"
        onClick={() => picker.current?.click()}
        className={`mt-5 rounded-md px-4 py-2.5 text-sm font-medium ${
          shown ? "border border-line bg-tile" : "bg-ink text-page"
        }`}
      >
        {shown ? "Add more photos" : "Choose photos"}
      </button>
    </>
  );
}

type UploadedItemProps = {
  upload: Upload;
  item: Item;
  onChange: (item: Item) => void;
  onTyped: () => void;
};

function UploadedItem({ upload, item, onChange, onTyped }: UploadedItemProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-[280px_1fr] sm:gap-10">
      <div className="flex items-center gap-4 sm:block">
        <div className="w-32 shrink-0 sm:w-full">
          <ItemPhoto item={item} />
        </div>
        <div className="space-y-2 text-sm text-muted sm:mt-3">
          <p>
            {upload.filledIn
              ? "Filled in from your photo. Change anything that is wrong."
              : "Choose a type to use this in outfits."}
          </p>
          {upload.pictureStatus && <p role="status">{upload.pictureStatus}</p>}
        </div>
      </div>
      <ItemForm item={item} onChange={onChange} onTyped={onTyped} />
    </div>
  );
}

function messageFor(error: unknown): string {
  // Browsers throw a DOMException when a file cannot be read as a picture.
  if (error instanceof DOMException)
    return "This file is not a readable photo.";
  return error instanceof Error ? error.message : "Upload failed.";
}
