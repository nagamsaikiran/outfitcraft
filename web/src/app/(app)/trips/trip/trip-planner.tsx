"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { Choice } from "@/components/choice";
import { Field, Fields } from "@/components/field";
import { Gallery, GalleryItem } from "@/components/gallery";
import { ItemPhoto } from "@/components/item-photo";
import { WeatherSource } from "@/components/notes";
import { OutfitOnMe } from "@/components/outfit-on-me";
import { deleteRecord, fetchJson, sendJson } from "@/lib/api";
import { itemTitle, type Occasion, OCCASIONS } from "@/lib/items";
import { describeWeather, formatDay } from "@/lib/outfits";
import {
  shortName,
  type TripDay,
  type TripPlan,
  TRIPS_URL,
  tripTitle,
} from "@/lib/trips";

export function TripPlanner({ id }: { id: string }) {
  const router = useRouter();
  const { mutate: mutateAll } = useSWRConfig();
  const url = `${TRIPS_URL}/${id}`;
  const { data: trip, error, mutate } = useSWR<TripPlan>(url, fetchJson);
  const [packing, setPacking] = useState(false);
  const [failed, setFailed] = useState(false);

  if (error && !trip) return <p role="alert">{error.message}</p>;
  if (!trip) return <p className="text-muted">Planning your trip…</p>;

  async function save(changes: { packed?: string[]; day?: TripDay }) {
    const { packed = trip!.packed, day } = changes;
    const days = trip!.days.map((other) =>
      other.day === day?.day ? day : other,
    );
    const occasions = Object.fromEntries(
      days.map(({ day, occasion }) => [day, occasion]),
    );
    try {
      await mutate(sendJson<TripPlan>("PUT", url, { occasions, packed }), {
        optimisticData: { ...trip!, days, packed },
        revalidate: false,
      });
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }

  function togglePacked(thing: string) {
    const packed = trip!.packed;
    void save({
      packed: packed.includes(thing)
        ? packed.filter((other) => other !== thing)
        : [...packed, thing],
    });
  }

  async function remove() {
    try {
      await deleteRecord(url);
    } catch {
      setFailed(true);
      return;
    }
    await mutateAll(TRIPS_URL);
    router.push("/trips");
  }

  return (
    <>
      <Link href="/trips" className="text-sm text-muted underline">
        Back to trips
      </Link>
      <h1 className="mt-2 text-xl font-semibold tracking-tight sm:mt-4 sm:text-2xl">
        {tripTitle(trip.stops)}
      </h1>
      <p className="mt-1 text-sm text-muted sm:text-base">
        {formatDay(trip.stops[0].first_day, { month: "long", day: "numeric" })}{" "}
        to {formatDay(trip.last_day, { month: "long", day: "numeric" })}
        <Link href={`/trips/edit?id=${id}`} className="ml-3 underline">
          Change
        </Link>
      </p>
      {failed && (
        <p role="alert" className="mt-3 text-sm text-alert">
          That was not saved. Please try again.
        </p>
      )}

      <div className="mt-4 mb-4 flex gap-2 sm:mt-6 sm:mb-6">
        <Choice
          label="What to wear"
          selected={!packing}
          onSelect={() => setPacking(false)}
        />
        <Choice
          label="What to pack"
          selected={packing}
          onSelect={() => setPacking(true)}
        />
      </div>

      {packing ? (
        <div className="max-w-xl">
          <Fields>
            <PackingField
              title="Clothes"
              things={trip.clothes.map((item) => ({
                id: item.id,
                content: (
                  <>
                    <span className="w-10 shrink-0">
                      <ItemPhoto item={item} />
                    </span>
                    {itemTitle(item)}
                  </>
                ),
              }))}
              packed={trip.packed}
              onToggle={togglePacked}
            />
            {trip.packing.map(({ title, things }) => (
              <PackingField
                key={title}
                title={title}
                things={things.map((thing) => ({ id: thing, content: thing }))}
                packed={trip.packed}
                onToggle={togglePacked}
              />
            ))}
          </Fields>
        </div>
      ) : (
        <>
          <Gallery>
            {trip.days.map((day) => (
              <GalleryItem key={day.day}>
                <OutfitOnMe pieces={day.pieces} />
                <DaySummary
                  day={day}
                  onOccasion={(occasion) => save({ day: { ...day, occasion } })}
                />
              </GalleryItem>
            ))}
          </Gallery>
          {trip.days.some((day) => day.weather_is_estimate) && (
            <p className="mt-3 text-sm text-muted">
              A forecast reaches 16 days ahead, so later days show last year.
            </p>
          )}
          {trip.days.some((day) => day.weather) && <WeatherSource />}
        </>
      )}

      <button
        type="button"
        onClick={remove}
        className="mt-5 text-sm text-alert sm:mt-12"
      >
        Delete trip
      </button>
    </>
  );
}

type PackingFieldProps = {
  title: string;
  things: { id: string; content: React.ReactNode }[];
  packed: string[];
  onToggle: (id: string) => void;
};

function PackingField({ title, things, packed, onToggle }: PackingFieldProps) {
  const done = things.filter(({ id }) => packed.includes(id)).length;
  return (
    <Field label={title} value={`${done} of ${things.length} packed`}>
      <ul>
        {things.map(({ id, content }) => (
          <li key={id}>
            <Check checked={packed.includes(id)} onChange={() => onToggle(id)}>
              {content}
            </Check>
          </li>
        ))}
      </ul>
    </Field>
  );
}

function DaySummary({
  day,
  onOccasion,
}: {
  day: TripDay;
  onOccasion: (occasion: Occasion) => void;
}) {
  const [changing, setChanging] = useState(false);
  const date = formatDay(day.day, {
    weekday: "short",
    month: "short",
    day: "numeric",
  });

  return (
    <div className="mt-2 text-sm">
      <p className="font-medium">
        {date}, {shortName(day.place)}
      </p>
      {day.weather && (
        <p className="text-muted">
          {day.weather_is_estimate && "Last year: "}
          {describeWeather(day.weather, navigator.language)}
        </p>
      )}
      {changing ? (
        <div className="mt-2 flex flex-wrap gap-2">
          {OCCASIONS.map((occasion) => (
            <Choice
              key={occasion}
              label={occasion}
              selected={day.occasion === occasion}
              onSelect={() => {
                setChanging(false);
                onOccasion(occasion);
              }}
            />
          ))}
        </div>
      ) : (
        <button
          type="button"
          aria-label={`Change the occasion for ${date}`}
          onClick={() => setChanging(true)}
          className="text-muted underline first-letter:uppercase"
        >
          {day.occasion}
        </button>
      )}
    </div>
  );
}

function Check({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: () => void;
  children: React.ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-3 py-1.5">
      <input
        type="checkbox"
        checked={checked}
        onChange={onChange}
        className="size-4 shrink-0 accent-ink"
      />
      <span
        className={`flex items-center gap-3 ${checked ? "text-muted line-through" : ""}`}
      >
        {children}
      </span>
    </label>
  );
}
