import Link from "next/link";
import { WeatherSource } from "@/components/notes";
import { OutfitBoard } from "@/components/outfit-board";
import { PhoneSheet } from "@/components/phone-sheet";
import { itemTitle } from "@/lib/items";
import {
  describeWeather,
  formatDay,
  type Outfit,
  washingByDay,
  withoutJacket,
} from "@/lib/outfits";

export function WeekOverview({ week }: { week: Outfit[] }) {
  const washing = washingByDay(week);

  return (
    <>
      <h1 className="sr-only text-2xl font-semibold tracking-tight sm:not-sr-only sm:mt-6">
        Your next seven days
      </h1>

      {washing.length > 0 && (
        <div className="mt-3 flex sm:mt-5">
          <PhoneSheet label={`Laundry to do before ${weekday(washing[0].day)}`}>
            <section>
              <h2 className="hidden text-sm font-medium sm:block">
                Laundry to do
              </h2>
              <ul className="space-y-1.5 text-muted sm:mt-2">
                {washing.map(({ day, items }) => (
                  <li key={day}>
                    Before {weekday(day)}: {items.map(itemTitle).join(", ")}
                  </li>
                ))}
              </ul>
            </section>
          </PhoneSheet>
        </div>
      )}

      <ul className="mt-2 divide-y divide-line sm:mt-8 sm:grid sm:grid-cols-3 sm:gap-x-5 sm:gap-y-8 sm:divide-y-0 lg:grid-cols-4">
        {week.map((outfit) => (
          <li key={outfit.day}>
            <Link
              href={`/outfits?show=${outfit.day}`}
              className="flex items-center gap-4 py-1 sm:block sm:py-0"
            >
              <div className="w-12 shrink-0 sm:w-full">
                <OutfitBoard pieces={withoutJacket(outfit.pieces)} />
              </div>
              <DaySummary outfit={outfit} />
            </Link>
          </li>
        ))}
      </ul>

      {week.some((outfit) => outfit.weather) && (
        <div className="mt-4">
          <WeatherSource />
        </div>
      )}
    </>
  );
}

function DaySummary({ outfit }: { outfit: Outfit }) {
  return (
    <div className="text-sm sm:mt-2">
      <p className="font-medium">
        {formatDay(outfit.day, {
          weekday: "short",
          month: "short",
          day: "numeric",
        })}
      </p>
      <p className="text-muted first-letter:uppercase">{summaryOf(outfit)}</p>
      {outfit.weather && (
        <p className="text-muted">
          {describeWeather(outfit.weather, navigator.language)}
          {outfit.pieces.some(({ outside }) => outside) && ", take a jacket"}
        </p>
      )}
    </div>
  );
}

function weekday(day: string): string {
  return formatDay(day, { weekday: "long" });
}

function summaryOf(outfit: Outfit): string {
  if (outfit.pieces.length === 0) return "No complete outfit";
  return outfit.worn ? `${outfit.occasion}, worn` : outfit.occasion;
}
