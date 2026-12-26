"use client";

import { useState } from "react";
import { PlacePicker } from "@/components/place-picker";
import { newStop, shortName, type StopDraft } from "@/lib/trips";

type StopFieldsProps = {
  stops: StopDraft[];
  onChange: (stops: StopDraft[]) => void;
};

/** The places of a trip, in order, each with the day of arrival. */
export function StopFields({ stops, onChange }: StopFieldsProps) {
  function change(key: string, changes: Partial<StopDraft>) {
    onChange(
      stops.map((stop) => (stop.key === key ? { ...stop, ...changes } : stop)),
    );
  }

  return (
    <>
      <ol className="space-y-3">
        {stops.map((stop, number) => (
          <StopField
            key={stop.key}
            stop={stop}
            label={number === 0 ? "Going to" : "Then to"}
            earliest={stops[number - 1]?.first_day}
            onChange={(changes) => change(stop.key, changes)}
            onRemove={
              stops.length > 1
                ? () => onChange(stops.filter(({ key }) => key !== stop.key))
                : undefined
            }
          />
        ))}
      </ol>
      <button
        type="button"
        onClick={() => onChange([...stops, newStop()])}
        className="mt-3 text-sm underline"
      >
        Add another stop
      </button>
      {stops.length > 1 && (
        <p className="mt-1 text-sm text-muted">
          Coming back to a place on the way? Add it again.
        </p>
      )}
    </>
  );
}

type StopFieldProps = {
  stop: StopDraft;
  label: string;
  earliest?: string;
  onChange: (changes: Partial<StopDraft>) => void;
  onRemove?: () => void;
};

function StopField({
  stop,
  label,
  earliest,
  onChange,
  onRemove,
}: StopFieldProps) {
  const [searching, setSearching] = useState(false);
  const { place } = stop;

  return (
    <li className="rounded-md border border-line p-3">
      <div className="flex items-end gap-3">
        <div className="min-w-0 grow text-sm">
          <p className="text-muted">{label}</p>
          <button
            type="button"
            aria-expanded={searching || !place}
            onClick={() => setSearching(!searching)}
            className="mt-1 block w-full truncate py-2 text-left text-base font-medium first-letter:uppercase"
          >
            {place ? shortName(place.name) : "Choose a place"}
          </button>
        </div>
        <DayField
          label="Arriving"
          value={stop.first_day}
          min={earliest}
          onChange={(first_day) => onChange({ first_day })}
        />
        {onRemove && (
          <button
            type="button"
            aria-label={`Remove ${place ? shortName(place.name) : "this stop"}`}
            onClick={onRemove}
            className="-mr-1 px-1 py-2 text-xl leading-none text-muted"
          >
            ×
          </button>
        )}
      </div>
      {(searching || !place) && (
        <div className="mt-3">
          <PlacePicker
            place={place?.name ?? null}
            onChoose={(place) => {
              setSearching(false);
              onChange({ place });
            }}
          />
        </div>
      )}
    </li>
  );
}

type DayFieldProps = {
  label: string;
  value: string;
  min?: string;
  onChange: (value: string) => void;
};

export function DayField({ label, value, min, onChange }: DayFieldProps) {
  return (
    <label className="text-sm text-muted">
      {label}
      <input
        type="date"
        value={value}
        min={min}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 block w-full min-w-0 rounded-md border border-line bg-tile px-2 py-2 text-base text-ink"
      />
    </label>
  );
}
