"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useSWRConfig } from "swr";
import { Choice } from "@/components/choice";
import { Field, Fields } from "@/components/field";
import {
  ACTIVITIES,
  type Activity,
  findProblem,
  saveTrip,
  type StopDraft,
  type TripDetails,
  TRIPS_URL,
} from "@/lib/trips";
import { DayField, StopFields } from "./stop-fields";

export type TripDraft = Omit<TripDetails, "stops"> & { stops: StopDraft[] };

type TripFormProps = {
  /** Set when an existing trip is changed. */
  id?: string;
  draft: TripDraft;
  onChange: (draft: TripDraft) => void;
};

export function TripForm({ id, draft, onChange }: TripFormProps) {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const [failure, setFailure] = useState<string>();
  const { stops, activities } = draft;

  function change(changes: Partial<TripDraft>) {
    onChange({ ...draft, ...changes });
  }

  function toggle(activity: Activity) {
    change({
      activities: activities.includes(activity)
        ? activities.filter((other) => other !== activity)
        : [...activities, activity],
    });
  }

  async function save() {
    const problem = findProblem(stops, draft.last_day);
    setFailure(problem);
    if (problem) return;
    const details = {
      ...draft,
      stops: stops.map(({ place, first_day }) => ({
        place: place!.name,
        latitude: place!.latitude,
        longitude: place!.longitude,
        first_day,
      })),
    };
    try {
      const trip = await saveTrip(details, id);
      await mutate(TRIPS_URL);
      if (id) await mutate(`${TRIPS_URL}/${id}`, undefined);
      router.push(`/trips/trip?id=${trip.id}`);
    } catch {
      setFailure("The trip was not saved. Please try again.");
    }
  }

  return (
    <form
      noValidate
      className="mt-5 space-y-5 sm:mt-9 sm:space-y-9"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <div>
        <StopFields stops={stops} onChange={(stops) => change({ stops })} />
        <div className="mt-4 max-w-48">
          <DayField
            label="Back home"
            value={draft.last_day}
            min={stops.at(-1)?.first_day}
            onChange={(last_day) => change({ last_day })}
          />
        </div>
      </div>

      <Fields>
        <Field label="Activities" value={activities.join(", ") || "None"}>
          <div className="flex flex-wrap gap-2">
            {ACTIVITIES.map((activity) => (
              <Choice
                key={activity}
                label={activity}
                selected={activities.includes(activity)}
                onSelect={() => toggle(activity)}
              />
            ))}
          </div>
        </Field>

        <Field
          label="Choose outfits by"
          value={draft.for_weather ? "Weather" : "Looks"}
          help="Each day uses the weather of the place you are in. Looks ignores it."
        >
          <div className="flex gap-2">
            <Choice
              label="Weather"
              selected={draft.for_weather}
              onSelect={() => change({ for_weather: true })}
            />
            <Choice
              label="Looks"
              selected={!draft.for_weather}
              onSelect={() => change({ for_weather: false })}
            />
          </div>
        </Field>

        <Field
          label="Laundry on the way"
          value={draft.has_laundry ? "Yes" : "No"}
        >
          <div className="flex gap-2">
            <Choice
              label="Yes"
              selected={draft.has_laundry}
              onSelect={() => change({ has_laundry: true })}
            />
            <Choice
              label="No"
              selected={!draft.has_laundry}
              onSelect={() => change({ has_laundry: false })}
            />
          </div>
        </Field>
      </Fields>

      <div>
        <button
          type="submit"
          className="w-full rounded-md bg-ink px-5 py-2.5 text-sm font-medium text-page sm:w-auto"
        >
          {id ? "Save changes" : "Plan this trip"}
        </button>
        {failure && (
          <p role="alert" className="mt-3 text-sm text-alert">
            {failure}
          </p>
        )}
      </div>
    </form>
  );
}
