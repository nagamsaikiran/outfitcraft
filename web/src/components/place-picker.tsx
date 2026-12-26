"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { fetchJson } from "@/lib/api";
import type { Place } from "@/lib/preferences";

const TYPING_PAUSE_MS = 250;

type PlacePickerProps = {
  place: string | null;
  onChoose: (place: Place) => void;
};

/** Suggests places while someone types, even if it is not spelled right. */
export function PlacePicker({ place, onChoose }: PlacePickerProps) {
  const [text, setText] = useState("");
  const [message, setMessage] = useState<string>();
  const typed = text.trim();
  const query = useAfterPause(typed);
  const { data: places, error } = useSWR<Place[]>(
    query.length > 1 && typed
      ? `/api/places?name=${encodeURIComponent(query)}`
      : null,
    fetchJson,
    { keepPreviousData: true, revalidateOnFocus: false },
  );
  const shown = typed.length > 1 ? places : undefined;

  function choose(chosen: Place) {
    setText("");
    setMessage(undefined);
    onChoose(chosen);
  }

  function useCurrentLocation() {
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        choose({
          name: "your current location",
          latitude: coords.latitude,
          longitude: coords.longitude,
        }),
      () =>
        setMessage("Your browser did not share a location. Search instead."),
    );
  }

  return (
    <div>
      {place && <p className="mb-3 first-letter:uppercase">{place}</p>}
      <input
        type="search"
        aria-label="Search for a place"
        placeholder="Start typing a city, state or park"
        autoComplete="off"
        autoCorrect="off"
        value={text}
        maxLength={100}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          if (shown?.[0] && query === typed) choose(shown[0]);
        }}
        className="block w-full rounded-md border border-line bg-tile px-3 py-2"
      />
      {shown && shown.length > 0 && (
        <ul
          aria-label="Suggestions"
          className="mt-2 divide-y divide-line rounded-md border border-line bg-tile"
        >
          {shown.map((found) => (
            <li key={`${found.latitude},${found.longitude}`}>
              <button
                type="button"
                onClick={() => choose(found)}
                className="w-full px-3 py-2.5 text-left text-sm"
              >
                {found.name}
              </button>
            </li>
          ))}
        </ul>
      )}
      {!typed && (
        <button
          type="button"
          onClick={useCurrentLocation}
          className="mt-3 text-sm underline"
        >
          Use my current location
        </button>
      )}
      <p role="status" className="mt-3 text-sm text-muted empty:hidden">
        {message ??
          (typed && error
            ? error.message
            : shown?.length === 0 && query === typed
              ? "No place like that was found."
              : undefined)}
      </p>
    </div>
  );
}

function useAfterPause(value: string): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [value]);
  return settled;
}
