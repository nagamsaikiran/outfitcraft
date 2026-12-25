"use client";

import { useState } from "react";
import { fetchJson } from "@/lib/api";
import type { Place } from "@/lib/preferences";

type LocationPickerProps = {
  place: string | null;
  onChoose: (place: Place) => void;
};

export function LocationPicker({ place, onChoose }: LocationPickerProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Place[]>();
  const [message, setMessage] = useState<string>();

  async function search() {
    setMessage(undefined);
    try {
      const found = await fetchJson<Place[]>(
        `/api/places?name=${encodeURIComponent(query.trim())}`,
      );
      setResults(found);
      if (found.length === 0) setMessage("No place with that name was found.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Search failed.");
    }
  }

  function choose(chosen: Place) {
    setQuery("");
    setResults(undefined);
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
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void search();
        }}
      >
        <input
          aria-label="City or postal code"
          placeholder="City or postal code"
          value={query}
          minLength={2}
          maxLength={100}
          required
          onChange={(event) => setQuery(event.target.value)}
          className="min-w-0 flex-1 rounded-md border border-line bg-tile px-3 py-2"
        />
        <button
          type="submit"
          className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
        >
          Search
        </button>
      </form>
      <button
        type="button"
        onClick={useCurrentLocation}
        className="mt-3 text-sm underline"
      >
        Use my current location
      </button>
      {message && (
        <p role="status" className="mt-3 text-sm text-muted">
          {message}
        </p>
      )}
      {results && results.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-md border border-line bg-tile">
          {results.map((result) => (
            <li key={`${result.latitude},${result.longitude}`}>
              <button
                type="button"
                onClick={() => choose(result)}
                className="w-full px-3 py-2.5 text-left text-sm"
              >
                {result.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
