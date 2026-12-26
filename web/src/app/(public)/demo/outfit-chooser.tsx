"use client";

import { useState } from "react";
import { Choice } from "@/components/choice";
import { ItemPhoto } from "@/components/item-photo";
import { OutfitNotes } from "@/components/notes";
import { OutfitBoard } from "@/components/outfit-board";
import { PhoneSheet } from "@/components/phone-sheet";
import { DEMO_WEATHERS, demoOutfits, type DemoWeather } from "@/lib/demo";
import { itemTitle, type Occasion, OCCASIONS } from "@/lib/items";
import { describeWeather } from "@/lib/outfits";

export function OutfitChooser() {
  const [weather, setWeather] = useState<DemoWeather>("cool");
  const [occasion, setOccasion] = useState<Occasion>("office");
  const [turn, setTurn] = useState(0);

  const outfits = demoOutfits(occasion, weather);
  const outfit = outfits[turn % outfits.length];

  return (
    <div className="mt-4 sm:mt-8">
      <div className="flex flex-wrap gap-x-10 gap-y-2 sm:gap-y-5">
        <Options
          title="Weather"
          options={DEMO_WEATHERS}
          chosen={weather}
          onChoose={setWeather}
        />
        <Options
          title="Occasion"
          options={OCCASIONS}
          chosen={occasion}
          onChoose={setOccasion}
        />
      </div>

      <div className="mt-4 grid gap-2 sm:mt-8 sm:gap-8 md:grid-cols-2 md:gap-12">
        <div>
          <OutfitBoard pieces={outfit.pieces} fitsScreen />
          {outfits.length > 1 ? (
            <button
              type="button"
              onClick={() => setTurn(turn + 1)}
              className="mt-3 w-full rounded-md bg-ink px-5 py-2.5 text-sm font-medium text-page sm:mt-5 sm:w-auto"
            >
              Suggest another
            </button>
          ) : (
            <p className="mt-5 text-sm text-muted">
              This is the only {occasion} outfit in these sample clothes.
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2 sm:block sm:space-y-7">
          {outfit.weather && (
            <p className="w-full text-sm text-muted sm:text-base">
              Feels like {describeWeather(outfit.weather, "en-US")}.
            </p>
          )}
          <PhoneSheet label="See the clothes">
            <ul className="divide-y divide-line border-y border-line">
              {outfit.pieces.map(({ slot, item, outside, carry }) => (
                <li key={slot} className="flex items-center gap-3 py-3 text-sm">
                  <div className="w-14 shrink-0">
                    <ItemPhoto item={item} />
                  </div>
                  <div>
                    <p className="font-medium">{itemTitle(item)}</p>
                    {outside && (
                      <p className="text-muted">
                        {carry ? "Carry it" : "For outside"}
                      </p>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </PhoneSheet>
          <PhoneSheet label="Tips">
            <OutfitNotes outfit={outfit} />
          </PhoneSheet>
        </div>
      </div>
    </div>
  );
}

type OptionsProps<T extends string> = {
  title: string;
  options: readonly T[];
  chosen: T;
  onChoose: (option: T) => void;
};

function Options<T extends string>({
  title,
  options,
  chosen,
  onChoose,
}: OptionsProps<T>) {
  return (
    <div role="group" aria-label={title}>
      <p className="mb-2 hidden text-sm text-muted sm:block">{title}</p>
      <div className="flex gap-2">
        {options.map((option) => (
          <Choice
            key={option}
            label={option}
            selected={option === chosen}
            onSelect={() => onChoose(option)}
          />
        ))}
      </div>
    </div>
  );
}
