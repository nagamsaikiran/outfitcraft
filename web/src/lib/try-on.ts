import { deleteRecord, sendJson, sendPhoto } from "./api";
import { itemIds } from "./favorites";
import type { BoardPiece } from "./outfits";
import { shrinkPhoto } from "./shrink-photo";

export const TRY_ON_URL = "/api/try-on";

/** A saved picture of an outfit on the person, or one that is on its way. */
export type Look = {
  id: string;
  item_ids: string[];
  picture_url: string | null;
  /** The same picture, without the room around the person. */
  cutout_url: string | null;
  /** Null when no new picture is on its way. */
  ready_at: string | null;
  failure: string;
};

export type FittingRoom = {
  photo_url: string | null;
  is_paused: boolean;
  looks: Look[];
};

export function findLook(
  looks: Look[],
  pieces: BoardPiece[],
): Look | undefined {
  const wanted = itemIds(pieces).toSorted().join();
  return looks.find((look) => look.item_ids.join() === wanted);
}

/** Asks for a picture. One that was made before comes back as it is. */
export function tryOn(pieces: BoardPiece[]): Promise<Look> {
  return sendJson("POST", TRY_ON_URL, { item_ids: itemIds(pieces) });
}

export function redoLook(id: string): Promise<Look> {
  return sendJson("POST", `${TRY_ON_URL}/${id}/redo`);
}

export async function setBodyPhoto(file: File): Promise<void> {
  await sendPhoto(`${TRY_ON_URL}/photo`, await shrinkPhoto(file), "PUT");
}

export function deleteBodyPhoto(): Promise<void> {
  return deleteRecord(`${TRY_ON_URL}/photo`);
}
