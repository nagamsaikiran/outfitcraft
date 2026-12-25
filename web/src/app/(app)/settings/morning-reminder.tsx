"use client";

import { useState } from "react";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { fetchJson, sendJson } from "@/lib/api";
import {
  hasNotifications,
  notificationSupport,
  type Reminder,
  REMINDER_URL,
  turnOffNotifications,
  turnOnNotifications,
} from "@/lib/reminder";

const NOT_SUPPORTED = {
  "needs-home-screen":
    "On an iPhone, first tap Share, then Add to Home Screen. Open the app from there and come back to this setting.",
  no: "This browser cannot show notifications.",
};

export function MorningReminder() {
  const { data: reminder, mutate } = useSWR<Reminder>(REMINDER_URL, fetchJson);
  const { data: notifies = false, mutate: checkNotifications } = useSWR(
    "notifications-on-this-device",
    hasNotifications,
  );
  const [email, setEmail] = useState<string>();
  const [status, setStatus] = useState<string>();

  if (!reminder) return <p className="text-muted">Loading…</p>;

  async function run(action: () => Promise<unknown>, done?: string) {
    setStatus(undefined);
    try {
      await action();
      setStatus(done);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Please try again.");
    }
  }

  /** Every change also stores the time zone, so the time stays local. */
  function store(changes: Partial<Reminder>) {
    const settings = {
      ...reminder!,
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      fahrenheit: navigator.language.endsWith("-US"),
      ...changes,
    };
    return mutate(sendJson<Reminder>("PUT", REMINDER_URL, settings), {
      optimisticData: settings,
      revalidate: false,
    });
  }

  async function toggleNotifications() {
    const support = notificationSupport();
    if (support !== "yes") {
      setStatus(NOT_SUPPORTED[support]);
    } else if (!reminder!.push_key) {
      setStatus("Notifications are not set up yet. The README explains how.");
    } else if (notifies) {
      await run(turnOffNotifications);
    } else {
      await run(async () => {
        await turnOnNotifications(reminder!.push_key!);
        await store({});
      });
    }
    await checkNotifications();
  }

  async function saveEmail() {
    const address = (email ?? "").trim();
    if (address && !reminder!.can_email) {
      setStatus("Email is not set up yet. The README explains how.");
      return;
    }
    await run(
      () => store({ email: address }),
      address ? "You will get an email every morning." : "Email is off.",
    );
  }

  return (
    <div className="space-y-5">
      <label className="block text-sm text-muted">
        Time
        <input
          type="time"
          required
          value={reminder.send_at.slice(0, 5)}
          onChange={(event) =>
            event.target.value &&
            run(() => store({ send_at: event.target.value }))
          }
          className="mt-1 block rounded-md border border-line bg-tile px-3 py-2 text-base text-ink"
        />
      </label>

      <div>
        <p className="mb-2 text-sm text-muted">Notification on this device</p>
        <div className="flex gap-2">
          <Choice
            label="On"
            selected={notifies}
            onSelect={() => !notifies && toggleNotifications()}
          />
          <Choice
            label="Off"
            selected={!notifies}
            onSelect={() => notifies && toggleNotifications()}
          />
        </div>
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          void saveEmail();
        }}
      >
        <label htmlFor="reminder-email" className="text-sm text-muted">
          Email address (leave empty for no email)
        </label>
        <div className="mt-1 flex gap-2">
          <input
            id="reminder-email"
            type="email"
            maxLength={254}
            value={email ?? reminder.email}
            onChange={(event) => setEmail(event.target.value)}
            className="min-w-0 flex-1 rounded-md border border-line bg-tile px-3 py-2"
          />
          <button
            type="submit"
            className="rounded-md border border-line bg-tile px-4 py-2 text-sm font-medium"
          >
            Save
          </button>
        </div>
      </form>

      {(notifies || reminder.email) && (
        <button
          type="button"
          onClick={() =>
            run(() => sendJson("POST", `${REMINDER_URL}/test`), "Sent.")
          }
          className="text-sm underline"
        >
          Send me today&apos;s outfit now
        </button>
      )}
      {status && (
        <p role="status" className="text-sm text-muted">
          {status}
        </p>
      )}
    </div>
  );
}
