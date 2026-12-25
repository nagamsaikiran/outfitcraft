import type { Metadata } from "next";
import { Gallery, GalleryItem } from "@/components/gallery";
import { ItemPhoto } from "@/components/item-photo";
import { OutfitBoard } from "@/components/outfit-board";
import { DEMO_ITEMS, DEMO_WEEK } from "@/lib/demo";
import { itemTitle } from "@/lib/items";
import { describeWeather, formatDay, washingByDay } from "@/lib/outfits";
import { OutfitChooser } from "./outfit-chooser";

export const metadata: Metadata = {
  title: "Demo",
  description:
    "Pick the weather and the occasion, and see full outfits from a sample wardrobe. No account needed.",
  alternates: { canonical: "/demo" },
};

export default function DemoPage() {
  return (
    <div className="space-y-12 pt-5 sm:space-y-16 sm:pt-10">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
          Try it with sample clothes
        </h1>
        <p className="mt-3 hidden max-w-lg text-muted sm:block">
          In the app, the weather comes from the forecast and the clothes are
          your own. The outfits here follow the same rules.
        </p>
        <OutfitChooser />
      </div>
      <SampleWeek />
      <SampleWardrobe />
    </div>
  );
}

function SampleWeek() {
  const washing = washingByDay(DEMO_WEEK);

  return (
    <section>
      <h2 className="text-xl font-semibold tracking-tight">A planned week</h2>
      <p className="mt-2 max-w-lg text-muted">
        Three office days, no outfit twice, and the washing it needs.
      </p>
      <div className="mt-6">
        <Gallery>
          {DEMO_WEEK.map((outfit) => (
            <GalleryItem key={outfit.day}>
              <OutfitBoard pieces={outfit.pieces} />
              <p className="mt-2 font-medium">{weekday(outfit.day)}</p>
              <p className="text-muted first-letter:uppercase">
                {outfit.occasion}
              </p>
              {outfit.weather && (
                <p className="text-muted">
                  {describeWeather(outfit.weather, "en-US")}
                </p>
              )}
            </GalleryItem>
          ))}
        </Gallery>
      </div>
      <h3 className="mt-8 text-sm font-medium">Laundry to do</h3>
      <ul className="mt-2 space-y-1.5 text-muted">
        {washing.map(({ day, items }) => (
          <li key={day}>
            Before {weekday(day)}: {items.map(itemTitle).join(", ")}
          </li>
        ))}
      </ul>
    </section>
  );
}

function SampleWardrobe() {
  return (
    <section>
      <h2 className="text-xl font-semibold tracking-tight">The wardrobe</h2>
      <ul className="-mx-4 mt-6 flex gap-3 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-3 sm:gap-x-5 sm:gap-y-6 sm:px-0 lg:grid-cols-5">
        {DEMO_ITEMS.map((item) => (
          <li key={item.id} className="w-28 shrink-0 text-sm sm:w-auto">
            <ItemPhoto item={item} />
            <p className="mt-2 font-medium">{itemTitle(item)}</p>
            <p className="text-muted first-letter:uppercase">
              {item.occasions.join(", ")}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function weekday(day: string): string {
  return formatDay(day, { weekday: "long" });
}
