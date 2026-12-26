import { itemTitle } from "@/lib/items";
import { type BoardPiece, type Slot, withoutJacket } from "@/lib/outfits";
import { ItemPhoto, ItemPicture } from "./item-photo";

/** The space for a piece: left, top, width and height, in percent. */
type Space = [left: number, top: number, width: number, height: number];
type Layout = Partial<Record<Slot, Space>>;

// Drawn in this order. The API lays out the picture for emails in the same way,
// in api/app/board.py.
const SEPARATES: Layout = {
  top: [4, 8, 47, 83],
  bottom: [57, 12, 38, 58],
  accessory: [79, 13, 17, 17],
  shoes: [57, 60, 35, 31],
};

const WITH_LAYERS: Layout = {
  jacket: [-3, 6, 41, 74],
  sweater: [6, 11, 41, 72],
  top: [17, 17, 41, 74],
  bottom: [62, 12, 36, 58],
  accessory: [81, 13, 16, 16],
  shoes: [62, 61, 34, 30],
};

const WITH_DRESS: Layout = {
  jacket: [50, 7, 45, 70],
  sweater: [44, 12, 42, 64],
  dress: [3, 7, 52, 85],
  accessory: [60, 38, 17, 17],
  shoes: [59, 60, 35, 31],
};

/** Where a piece lies in its space if it is smaller. */
const LYING: Record<Slot, string> = {
  jacket: "object-right-top",
  sweater: "object-right-top",
  top: "object-right-top",
  dress: "object-top",
  bottom: "object-left-top",
  accessory: "object-center",
  shoes: "object-left-bottom",
};

export type OutfitBoardProps = {
  pieces: BoardPiece[];
  /** On a phone, leaves room for the buttons around it. */
  fitsScreen?: boolean;
};

/** Shows a whole outfit folded and laid out as one picture. */
export function OutfitBoard(props: OutfitBoardProps) {
  return (
    <OutfitFrame {...props}>
      <FoldedOutfit {...props} />
    </OutfitFrame>
  );
}

/** The box around pictures of an outfit, with the jacket for outside below. */
export function OutfitFrame({
  pieces,
  fitsScreen,
  children,
}: OutfitBoardProps & { children: React.ReactNode }) {
  const jacket = pieces.find(({ outside }) => outside)?.item;
  return (
    <div>
      <div className="relative grid overflow-hidden rounded-lg bg-backdrop *:[grid-area:1/1]">
        {children}
      </div>
      {jacket && (
        <div
          className={`mt-2 items-center gap-3 text-sm ${fitsScreen ? "hidden sm:flex" : "flex"}`}
        >
          <div className="w-12 shrink-0">
            <ItemPhoto item={jacket} />
          </div>
          <p className="text-muted">
            For outside: <span className="text-ink">{itemTitle(jacket)}</span>
          </p>
        </div>
      )}
    </div>
  );
}

export function FoldedOutfit({ pieces, fitsScreen }: OutfitBoardProps) {
  const look = withoutJacket(pieces);
  if (!fitsScreen) {
    return (
      <div className="aspect-square">
        <Look pieces={look} />
      </div>
    );
  }

  const jacket = pieces.find(({ outside }) => outside)?.item;
  return (
    <div className="relative">
      <div
        className={
          // The jacket goes beside the clothes, so they leave room for it.
          jacket
            ? "mr-auto ml-1 aspect-square h-[clamp(13rem,calc(100svh-24.25rem),calc(100vw-7rem))] sm:mx-0 sm:h-auto sm:w-full"
            : "mx-auto aspect-square h-[clamp(13rem,calc(100svh-24.25rem),calc(100vw-2rem))] sm:h-auto sm:w-full"
        }
      >
        <Look pieces={look} />
      </div>
      {jacket && (
        <div className="absolute top-2 right-2 w-18 rounded-md bg-tile p-1 text-center text-xs sm:hidden">
          <div className="aspect-square">
            <ItemPicture item={jacket} />
          </div>
          For outside
        </div>
      )}
    </div>
  );
}

function Look({ pieces }: { pieces: BoardPiece[] }) {
  const layout = layoutFor(pieces.map(({ slot }) => slot));
  const order = Object.keys(layout);
  const laidOut = pieces.toSorted(
    (one, other) => order.indexOf(one.slot) - order.indexOf(other.slot),
  );

  return (
    <div className="relative size-full">
      {laidOut.map(({ slot, item }) => {
        const space = layout[slot];
        if (!space) return null;
        const [left, top, width, height] = space;
        return (
          // Photos are private and already sized, so they skip Next's image
          // service.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={slot}
            src={item.folded_url}
            alt={itemTitle(item)}
            loading="lazy"
            className={`absolute object-contain drop-shadow-[0_4px_7px_rgb(40_34_24/0.3)] ${LYING[slot]}`}
            style={{
              left: `${left}%`,
              top: `${top}%`,
              width: `${width}%`,
              height: `${height}%`,
            }}
          />
        );
      })}
    </div>
  );
}

function layoutFor(slots: Slot[]): Layout {
  if (slots.includes("dress")) return WITH_DRESS;
  const hasLayers = slots.includes("jacket") || slots.includes("sweater");
  return hasLayers ? WITH_LAYERS : SEPARATES;
}
