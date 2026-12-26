"use client";

import Link from "next/link";
import useSWR from "swr";
import { fetchJson } from "@/lib/api";
import { formatDay } from "@/lib/outfits";
import { TRIPS_URL, type TripSummary, tripTitle } from "@/lib/trips";

export default function TripsPage() {
  const { data: trips, error } = useSWR<TripSummary[]>(TRIPS_URL, fetchJson);

  if (error && !trips) return <p role="alert">{error.message}</p>;
  if (!trips) return <p className="text-muted">Loading…</p>;

  return (
    <>
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Trips
        </h1>
        <Link
          href="/trips/new"
          className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
        >
          Plan a trip
        </Link>
      </div>
      {trips.length === 0 && (
        <p className="mt-3 max-w-md text-muted">
          Say where you are going and when. You get an outfit for each day and a
          packing list.
        </p>
      )}
      <ul className="mt-6 divide-y divide-line border-y border-line empty:hidden">
        {trips.map((trip) => (
          <li key={trip.id}>
            <Link href={`/trips/trip?id=${trip.id}`} className="block py-4">
              <p className="font-medium">{tripTitle(trip.stops)}</p>
              <p className="text-sm text-muted">
                {formatDay(trip.stops[0].first_day, {
                  month: "short",
                  day: "numeric",
                })}{" "}
                to{" "}
                {formatDay(trip.last_day, { month: "short", day: "numeric" })}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
