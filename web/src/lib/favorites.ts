import { deleteRecord, sendJson } from "./api";
import type { BoardPiece } from "./outfits";

export const FAVORITES_URL = "/api/favorites";

export type Favorite = { id: string; pieces: BoardPiece[] };

export function itemIds(pieces: BoardPiece[]): string[] {
  return pieces.map(({ item }) => item.id);
}

/** Finds the favorite with exactly these clothes. */
export function findFavorite(
  favorites: Favorite[],
  pieces: BoardPiece[],
): Favorite | undefined {
  const wanted = new Set(itemIds(pieces));
  return favorites.find(
    (favorite) =>
      favorite.pieces.length === wanted.size &&
      favorite.pieces.every(({ item }) => wanted.has(item.id)),
  );
}

export function addFavorite(pieces: BoardPiece[]): Promise<Favorite> {
  return sendJson("POST", FAVORITES_URL, { item_ids: itemIds(pieces) });
}

export function deleteFavorite(id: string): Promise<void> {
  return deleteRecord(`${FAVORITES_URL}/${id}`);
}
