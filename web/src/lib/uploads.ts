import { deleteRecord, sendJson, sendPhoto } from "./api";
import { shrinkPhoto } from "./shrink-photo";

export const UPLOADS_URL = "/api/uploads";
export const MOST_PHOTOS = 100;
const SENT_AT_ONCE = 3;

export const PARTS = ["top", "one piece", "bottom", "shoes"] as const;
export type Part = (typeof PARTS)[number];

export type Wishes = {
  parts: Part[];
  tell_by_email: boolean;
  tell_by_phone: boolean;
};

/** How far the server is with the photos that were added last. */
export type Progress = {
  photos: number;
  photos_read: number;
  items: string[];
  pictures: number;
  pictures_made: number;
  /** Null when there is nothing left to do. */
  ready_at: string | null;
  is_paused: boolean;
  failed: { id: string; reason: string }[];
  can_email: boolean;
  push_key: string | null;
};

export type NotSent = { name: string; reason: string };

/** Sends photos to the server, which works through them on its own. */
export async function sendPhotos(
  files: File[],
  wishes: Wishes,
  onSent: () => void,
): Promise<NotSent[]> {
  const batch = await sendJson<{ id: string }>("POST", UPLOADS_URL, wishes);
  const url = `${UPLOADS_URL}/${batch.id}`;
  const notSent: NotSent[] = [];
  const waiting = [...files];

  async function sendNext(): Promise<void> {
    for (let file = waiting.shift(); file; file = waiting.shift()) {
      try {
        await sendPhoto(`${url}/photos`, await shrinkPhoto(file));
      } catch (error) {
        notSent.push({ name: file.name, reason: reasonFor(error) });
      }
      onSent();
    }
  }
  await Promise.all(Array.from({ length: SENT_AT_ONCE }, sendNext));
  await sendJson("POST", `${url}/complete`);
  return notSent;
}

function reasonFor(error: unknown): string {
  // Browsers throw a DOMException when a file cannot be read as a picture.
  if (error instanceof DOMException) return "This is not a readable photo.";
  return error instanceof Error ? error.message : "It could not be sent.";
}

export function retryPhoto(id: string): Promise<void> {
  return sendJson("POST", `${UPLOADS_URL}/${id}/retry`);
}

export function removePhoto(id: string): Promise<void> {
  return deleteRecord(`${UPLOADS_URL}/${id}`);
}

/** Such as "9:40 PM", with the day if that is not today. */
export function readyTime(readyAt: Date, now: Date): string {
  const isToday = readyAt.toDateString() === now.toDateString();
  return readyAt.toLocaleString([], {
    weekday: isToday ? undefined : "long",
    hour: "numeric",
    minute: "2-digit",
  });
}
