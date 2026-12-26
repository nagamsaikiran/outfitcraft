import { outfitTitle, withoutJacket } from "@/lib/outfits";
import { ItemPicture } from "./item-photo";
import type { OutfitBoardProps } from "./outfit-board";

type OutfitCardProps = OutfitBoardProps & {
  /** What stands beside the clothes: the person wearing them. */
  children: React.ReactNode;
};

/** Every piece of an outfit on its own, beside the person wearing them. */
export function OutfitCard({ pieces, fitsScreen, children }: OutfitCardProps) {
  const look = withoutJacket(pieces);
  // Where the jacket for outside is shown below the card, it is not repeated.
  const jacket = fitsScreen ? pieces.filter(({ outside }) => outside) : [];
  const shown = [...look, ...jacket];

  return (
    <div className="relative size-full">
      <div className="absolute inset-0 grid grid-cols-[2fr_1fr] gap-2 p-3 pb-2 sm:grid-cols-[3fr_2fr] sm:p-5 sm:pb-3">
        <div className="flex min-h-0 flex-col pb-5">
          <ul
            className={`grid min-h-0 grow auto-rows-[minmax(0,1fr)] gap-1 sm:grid-cols-2 sm:gap-3 ${
              // The card is wide on a phone, and square elsewhere.
              shown.length > 4 ? "grid-cols-3" : "grid-cols-2"
            }`}
          >
            {shown.map(({ slot, item, outside }) => (
              <li
                key={slot}
                className={`flex min-h-0 flex-col text-center ${outside ? "sm:hidden" : ""}`}
              >
                <div className="min-h-0 grow scale-110">
                  <ItemPicture item={item} />
                </div>
                {outside && (
                  <span className="text-xs text-muted">For outside</span>
                )}
              </li>
            ))}
          </ul>
          {/* Elsewhere, the text below the card says what it is. */}
          {fitsScreen && (
            <p className="mt-1 text-sm leading-snug font-semibold sm:text-lg">
              {outfitTitle(pieces)}
            </p>
          )}
        </div>
        <div className="flex min-h-0 items-center justify-center">
          {children}
        </div>
      </div>
    </div>
  );
}
