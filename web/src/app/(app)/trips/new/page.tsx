"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { mutate } from "swr";
import { Choice } from "@/components/choice";
import { Field, Fields } from "@/components/field";
import { LocationPicker } from "@/app/(app)/settings/location-picker";
import { fetchJson } from "@/lib/api";
import { dayFromToday } from "@/lib/outfits";
import type { Place } from "@/lib/preferences";
import {
  ACTIVITIES,
  type Activity,
  addTrip,
  readTrip,
  TRIPS_URL,
} from "@/lib/trips";

export default function NewTripPage() {
  const router = useRouter();
  const [place, setPlace] = useState<Place>();
  const [firstDay, setFirstDay] = useState("");
  const [lastDay, setLastDay] = useState("");
  const [activities, setActivities] = useState<Activity[]>([]);
  const [hasLaundry, setHasLaundry] = useState(false);
  const [failure, setFailure] = useState<string>();

  function toggle(activity: Activity) {
    setActivities((current) =>
      current.includes(activity)
        ? current.filter((other) => other !== activity)
        : [...current, activity],
    );
  }

  async function plan() {
    if (!place) {
      setFailure("Search for the place you are going to, and choose it.");
      return;
    }
    try {
      const trip = await addTrip({
        place: place.name,
        latitude: place.latitude,
        longitude: place.longitude,
        first_day: firstDay,
        last_day: lastDay,
        activities,
        has_laundry: hasLaundry,
      });
      void mutate(TRIPS_URL);
      router.push(`/trips/trip?id=${trip.id}`);
    } catch {
      setFailure("The trip was not saved. Trips can be up to 30 days long.");
    }
  }

  return (
    <div className="max-w-xl">
      <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
        Plan a trip
      </h1>

      <SentenceReader
        onRead={(answers, found) => {
          if (found) setPlace(found);
          if (answers.first_day) setFirstDay(answers.first_day);
          if (answers.last_day) setLastDay(answers.last_day);
          if (answers.activities.length > 0) setActivities(answers.activities);
        }}
      />

      <form
        id="trip"
        className="mt-5 sm:mt-9"
        onSubmit={(event) => {
          event.preventDefault();
          void plan();
        }}
      >
        <div className="grid grid-cols-2 gap-4 sm:flex">
          <DayField label="First day" value={firstDay} onChange={setFirstDay} />
          <DayField
            label="Last day"
            value={lastDay}
            min={firstDay}
            onChange={setLastDay}
          />
        </div>
      </form>

      <div className="mt-5 space-y-5 sm:mt-9 sm:space-y-9">
        <Fields>
          <Field label="Where" value={place?.name ?? "Choose"}>
            <LocationPicker place={place?.name ?? null} onChoose={setPlace} />
          </Field>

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

          <Field label="Laundry there" value={hasLaundry ? "Yes" : "No"}>
            <div className="flex gap-2">
              <Choice
                label="Yes"
                selected={hasLaundry}
                onSelect={() => setHasLaundry(true)}
              />
              <Choice
                label="No"
                selected={!hasLaundry}
                onSelect={() => setHasLaundry(false)}
              />
            </div>
          </Field>
        </Fields>

        <div>
          <button
            type="submit"
            form="trip"
            className="w-full rounded-md bg-ink px-5 py-2.5 sm:w-auto text-sm font-medium text-page"
          >
            Plan this trip
          </button>
          {failure && (
            <p role="alert" className="mt-3 text-sm text-alert">
              {failure}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

type SentenceReaderProps = {
  onRead: (
    answers: Awaited<ReturnType<typeof readTrip>>,
    place: Place | undefined,
  ) => void;
};

/** Fills in the questions below it from one sentence. */
function SentenceReader({ onRead }: SentenceReaderProps) {
  const [text, setText] = useState("");
  const [status, setStatus] = useState<string>();

  async function read() {
    setStatus("Reading…");
    try {
      const answers = await readTrip(text, dayFromToday(0));
      const places = answers.city
        ? await fetchJson<Place[]>(
            `/api/places?name=${encodeURIComponent(answers.city)}`,
          )
        : [];
      onRead(answers, places[0]);
      setStatus("Check the answers below, and change what is wrong.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Please try again.");
    }
  }

  return (
    <form
      className="mt-3 sm:mt-6"
      onSubmit={(event) => {
        event.preventDefault();
        void read();
      }}
    >
      <label htmlFor="sentence" className="font-medium">
        Describe it, or answer the questions below
      </label>
      <textarea
        id="sentence"
        rows={2}
        value={text}
        minLength={3}
        maxLength={500}
        required
        placeholder="Miami, Jan 10 to 14, beach and one dinner party"
        onChange={(event) => setText(event.target.value)}
        className="mt-2 block w-full rounded-md border border-line bg-tile px-3 py-2"
      />
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <button
          type="submit"
          className="rounded-md border border-line bg-tile px-4 py-2 text-sm font-medium"
        >
          Fill in the answers
        </button>
        {status && (
          <p role="status" className="text-sm text-muted">
            {status}
          </p>
        )}
      </div>
    </form>
  );
}

function DayField({
  label,
  value,
  min,
  onChange,
}: {
  label: string;
  value: string;
  min?: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="text-sm text-muted">
      {label}
      <input
        type="date"
        required
        value={value}
        min={min}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 block w-full min-w-0 rounded-md border border-line bg-tile px-3 py-2 text-base text-ink"
      />
    </label>
  );
}
