"use client";

import { useState } from "react";
import { dayFromToday } from "@/lib/outfits";
import { draftFrom, newStop, readTrip } from "@/lib/trips";
import { TripForm, type TripDraft } from "../trip-form";

export default function NewTripPage() {
  const [draft, setDraft] = useState<TripDraft>(() => ({
    stops: [newStop()],
    last_day: "",
    activities: [],
    has_laundry: false,
    for_weather: true,
  }));

  return (
    <div className="max-w-xl">
      <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
        Plan a trip
      </h1>
      <SentenceReader
        onRead={(answers) => setDraft((draft) => ({ ...draft, ...answers }))}
      />
      <TripForm draft={draft} onChange={setDraft} />
    </div>
  );
}

type SentenceReaderProps = {
  onRead: (answers: Partial<TripDraft>) => void;
};

/** Fills in the questions below it from one sentence. */
function SentenceReader({ onRead }: SentenceReaderProps) {
  const [text, setText] = useState("");
  const [status, setStatus] = useState<string>();

  async function read() {
    setStatus("Reading…");
    try {
      onRead(await draftFrom(await readTrip(text, dayFromToday(0))));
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
        placeholder="Los Angeles on Jan 10, Utah on Jan 13 for hiking, home on Jan 17"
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
