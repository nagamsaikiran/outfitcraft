import type { BoardPiece, Slot } from "@/lib/outfits";
import { ItemPicture } from "./item-photo";

/** Where a piece lies on the board: left, top and width, in percent. */
type Place = [left: number, top: number, width: number];

// The top lies above the trousers, as worn. Everything else goes beside them.
const WITH_LAYERS: Record<Slot, Place> = {
  bottom: [-2, 38, 72],
  top: [1, 2, 58],
  dress: [-14, 8, 84],
  jacket: [47, 1, 54],
  sweater: [54, 39, 44],
  shoes: [60, 71, 36],
  accessory: [48, 76, 18],
};

const WITHOUT_LAYERS: Record<Slot, Place> = {
  ...WITH_LAYERS,
  bottom: [1, 38, 74],
  top: [4, 1, 68],
  dress: [-8, 6, 92],
  shoes: [58, 68, 38],
  accessory: [70, 40, 24],
};

type OutfitBoardProps = {
  pieces: BoardPiece[];
  /** On a phone, leaves room for the buttons around it. */
  fitsScreen?: boolean;
};

/** Shows a whole outfit laid out as one picture. */
export function OutfitBoard({ pieces, fitsScreen }: OutfitBoardProps) {
  const hasLayers = pieces.some(
    ({ slot }) => slot === "jacket" || slot === "sweater",
  );
  const places = hasLayers ? WITH_LAYERS : WITHOUT_LAYERS;
  const order = Object.keys(places);
  const laidOut = pieces.toSorted(
    (one, other) => order.indexOf(one.slot) - order.indexOf(other.slot),
  );

  return (
    <div className="overflow-hidden rounded-lg bg-backdrop">
      <div
        className={`relative mx-auto aspect-4/5 ${
          fitsScreen
            ? "h-[clamp(13rem,calc(100svh-21rem),calc(125vw-2.5rem))] sm:h-auto"
            : ""
        }`}
      >
        {laidOut.map(({ slot, item }) => {
          const [left, top, width] = places[slot];
          return (
            <div
              key={slot}
              className="absolute aspect-square"
              style={{ left: `${left}%`, top: `${top}%`, width: `${width}%` }}
            >
              <ItemPicture item={item} />
            </div>
          );
        })}
      </div>
    </div>
  );
}
