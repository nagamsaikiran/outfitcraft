"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import useSWR from "swr";
import { fetchJson } from "@/lib/api";
import { newStop, type TripPlan, TRIPS_URL } from "@/lib/trips";
import { TripForm, type TripDraft } from "../trip-form";

export default function EditTripPage() {
  return (
    <div className="max-w-xl">
      <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
        Change the trip
      </h1>
      <Suspense fallback={<p className="text-muted">Loading…</p>}>
        <TripFromAddress />
      </Suspense>
    </div>
  );
}

function TripFromAddress() {
  const id = useSearchParams().get("id") ?? "missing";
  const { data: trip, error } = useSWR<TripPlan>(
    `${TRIPS_URL}/${id}`,
    fetchJson,
  );
  const [changed, setChanged] = useState<TripDraft>();

  if (error && !trip) return <p role="alert">{error.message}</p>;
  if (!trip) return <p className="text-muted">Loading…</p>;
  return (
    <TripForm id={id} draft={changed ?? toDraft(trip)} onChange={setChanged} />
  );
}

function toDraft(trip: TripPlan): TripDraft {
  const { last_day, activities, has_laundry, for_weather } = trip;
  return {
    stops: trip.stops.map(({ place, latitude, longitude, first_day }) =>
      newStop({ name: place, latitude, longitude }, first_day),
    ),
    last_day,
    activities,
    has_laundry,
    for_weather,
  };
}
