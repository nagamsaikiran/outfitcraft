"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { Field, Fields } from "@/components/field";
import { fetchJson } from "@/lib/api";
import { turnOnNotifications } from "@/lib/reminder";
import {
  MOST_PHOTOS,
  type NotSent,
  type Part,
  PARTS,
  type Progress,
  sendPhotos,
  UPLOADS_URL,
} from "@/lib/uploads";
import { useRefresh } from "@/lib/use-refresh";
import { UploadProgress } from "./upload-progress";

const PART_LABELS: Record<Part, string> = {
  top: "Tops",
  "one piece": "Dresses",
  bottom: "Bottoms",
  shoes: "Shoes",
};

export default function AddClothesPage() {
  const refresh = useRefresh();
  const picker = useRef<HTMLInputElement>(null);
  const { data: progress, mutate } = useSWR<Progress>(UPLOADS_URL, fetchJson, {
    refreshInterval: (current) => (current?.ready_at ? 5000 : 0),
    onSuccess: () => void refresh(),
  });
  const [parts, setParts] = useState<Part[]>([...PARTS]);
  const [byEmail, setByEmail] = useState(false);
  const [byPhone, setByPhone] = useState(false);
  const [sending, setSending] = useState<{ sent: number; total: number }>();
  const [notSent, setNotSent] = useState<NotSent[]>([]);
  const [problem, setProblem] = useState<string>();
  const everything = parts.length === PARTS.length;

  useEffect(() => {
    if (!sending) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [sending]);

  async function add(files: File[]) {
    if (files.length === 0) return;
    if (files.length > MOST_PHOTOS) {
      setProblem(`Choose up to ${MOST_PHOTOS} photos at once.`);
      return;
    }
    setProblem(undefined);
    setSending({ sent: 0, total: files.length });
    try {
      const wishes = { parts, tell_by_email: byEmail, tell_by_phone: byPhone };
      setNotSent(
        await sendPhotos(files, wishes, () =>
          setSending((now) => now && { ...now, sent: now.sent + 1 }),
        ),
      );
    } catch (error) {
      setProblem(messageOf(error));
    }
    setSending(undefined);
    await mutate();
  }

  async function togglePhone() {
    setProblem(undefined);
    if (byPhone) {
      setByPhone(false);
      return;
    }
    try {
      await turnOnNotifications(progress?.push_key ?? null, false);
      setByPhone(true);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  function toggleEmail() {
    setProblem(
      progress?.can_email
        ? undefined
        : "Email is not set up yet. The README explains how.",
    );
    if (progress?.can_email) setByEmail(!byEmail);
  }

  /** Tapping one kind picks only that one. More taps add others. */
  function choosePart(part: Part) {
    if (everything) setParts([part]);
    else if (!parts.includes(part)) setParts([...parts, part]);
    else if (parts.length > 1) setParts(parts.filter((p) => p !== part));
  }

  const tellMe = [byEmail && "email", byPhone && "notification"].filter(
    Boolean,
  );

  return (
    <div className="max-w-2xl">
      <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
        Add clothes
      </h1>
      <p className="mt-2 text-muted">
        Choose up to {MOST_PHOTOS} photos. Clothes can lie flat, hang or be
        worn, and one photo can show a whole outfit.
      </p>

      <input
        ref={picker}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        hidden
        aria-label="Photos"
        onChange={(event) => {
          void add([...(event.target.files ?? [])]);
          event.target.value = "";
        }}
      />

      <div className="mt-4 sm:mt-6">
        <Fields>
          <Field
            label="Add from each photo"
            value={
              everything
                ? "Everything"
                : parts.map((part) => PART_LABELS[part]).join(", ")
            }
          >
            <div className="flex flex-wrap gap-2">
              <Choice
                label="Everything"
                selected={everything}
                onSelect={() => setParts([...PARTS])}
              />
              {PARTS.map((part) => (
                <Choice
                  key={part}
                  label={PART_LABELS[part]}
                  selected={!everything && parts.includes(part)}
                  onSelect={() => choosePart(part)}
                />
              ))}
            </div>
          </Field>
          <Field
            label="Tell me when all are ready"
            value={tellMe.join(", ") || "No"}
          >
            <div className="flex flex-wrap gap-2">
              <Choice
                label="By email"
                selected={byEmail}
                onSelect={toggleEmail}
              />
              <Choice
                label="By notification"
                selected={byPhone}
                onSelect={togglePhone}
              />
            </div>
          </Field>
        </Fields>
      </div>

      <div className="mt-4 flex items-center gap-4 sm:mt-6">
        <button
          type="button"
          disabled={sending !== undefined}
          onClick={() => picker.current?.click()}
          className="rounded-md bg-ink px-4 py-2.5 text-sm font-medium text-page disabled:opacity-50"
        >
          Choose photos
        </button>
        <Link href="/wardrobe" className="text-sm underline">
          Back to wardrobe
        </Link>
      </div>

      {problem && (
        <p role="alert" className="mt-4 text-sm text-alert">
          {problem}
        </p>
      )}
      {sending && (
        <p role="status" className="mt-5">
          Sending {sending.sent} of {sending.total}. Keep this page open until
          all are sent.
        </p>
      )}
      {notSent.length > 0 && (
        <ul role="alert" className="mt-4 space-y-1 text-sm text-alert">
          {notSent.map(({ name, reason }) => (
            <li key={name}>
              {name}: {reason}
            </li>
          ))}
        </ul>
      )}
      {progress && progress.photos > 0 && !sending && (
        <UploadProgress progress={progress} onChange={() => void mutate()} />
      )}
    </div>
  );
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Please try again.";
}
