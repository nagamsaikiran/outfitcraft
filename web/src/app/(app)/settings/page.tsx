"use client";

import { useState } from "react";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { Field, Fields } from "@/components/field";
import { PlacePicker } from "@/components/place-picker";
import { type Account, ACCOUNT_URL } from "@/lib/account";
import { fetchJson, sendJson } from "@/lib/api";
import { type Preferences, PREFERENCES_URL } from "@/lib/preferences";
import { type Reminder, REMINDER_URL } from "@/lib/reminder";
import { useRefresh } from "@/lib/use-refresh";
import { AccountSettings } from "./account";

import { BodyPhoto } from "./body-photo";
import { MorningReminder } from "./morning-reminder";
import { People } from "./people";

// The API counts weekdays from Monday, which is 0.
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const REPEAT_CHOICES = [
  { days: 7, label: "1 week" },
  { days: 14, label: "2 weeks" },
  { days: 30, label: "1 month" },
];

export default function SettingsPage() {
  const {
    data: preferences,
    error,
    mutate,
  } = useSWR<Preferences>(PREFERENCES_URL, fetchJson);
  const { data: reminder } = useSWR<Reminder>(REMINDER_URL, fetchJson);
  const { data: account } = useSWR<Account>(ACCOUNT_URL, fetchJson);
  const refresh = useRefresh();
  const [failed, setFailed] = useState(false);

  if (error && !preferences) return <p role="alert">{error.message}</p>;
  if (!preferences) return <p className="text-muted">Loading…</p>;

  async function save(changes: Partial<Preferences>) {
    const updated = { ...preferences!, ...changes };
    try {
      await mutate(sendJson<Preferences>("PUT", PREFERENCES_URL, updated), {
        optimisticData: updated,
        revalidate: false,
      });
      setFailed(false);
      void refresh();
    } catch {
      setFailed(true);
    }
  }

  function toggleOfficeDay(day: number) {
    const days = preferences!.office_days;
    void save({
      office_days: days.includes(day)
        ? days.filter((other) => other !== day)
        : [...days, day].sort(),
    });
  }

  return (
    <div className="max-w-xl">
      <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
        Settings
      </h1>
      {failed && (
        <p role="alert" className="mt-3 text-sm text-alert">
          That change was not saved. Please try again.
        </p>
      )}

      <div className="mt-4 sm:mt-8">
        <Fields>
          <Field
            label="Location"
            value={preferences.place ?? "Not set"}
            help="Used only for the weather forecast."
          >
            <PlacePicker
              place={preferences.place}
              onChoose={({ name, latitude, longitude }) =>
                save({ place: name, latitude, longitude })
              }
            />
          </Field>

          <Field
            label="Morning outfit"
            value={reminder?.send_at.slice(0, 5) ?? ""}
            help="Get the outfit of the day at the time you choose."
          >
            <MorningReminder />
          </Field>

          <Field
            label="Office days"
            value={
              preferences.office_days.map((day) => WEEKDAYS[day]).join(", ") ||
              "None"
            }
            help="Office clothes are suggested on these days."
          >
            <div className="flex flex-wrap gap-2">
              {WEEKDAYS.map((label, day) => (
                <Choice
                  key={label}
                  label={label}
                  selected={preferences.office_days.includes(day)}
                  onSelect={() => toggleOfficeDay(day)}
                />
              ))}
            </div>
          </Field>

          <Field
            label="Repeat an outfit after"
            value={
              REPEAT_CHOICES.find(
                ({ days }) => days === preferences.repeat_after_days,
              )?.label ?? `${preferences.repeat_after_days} days`
            }
            help="The same dress, or the same top and bottom together, is not suggested before then. Each piece can still return in other outfits."
          >
            <div className="flex flex-wrap gap-2">
              {REPEAT_CHOICES.map(({ days, label }) => (
                <Choice
                  key={days}
                  label={label}
                  selected={preferences.repeat_after_days === days}
                  onSelect={() => save({ repeat_after_days: days })}
                />
              ))}
            </div>
          </Field>

          <Field
            label="Choose outfits by"
            value={preferences.for_weather ? "Weather" : "Looks"}
            help="Looks ignores the weather and picks what goes best together. You can still change it for a single day."
          >
            <div className="flex gap-2">
              <Choice
                label="Weather"
                selected={preferences.for_weather}
                onSelect={() => save({ for_weather: true })}
              />
              <Choice
                label="Looks"
                selected={!preferences.for_weather}
                onSelect={() => save({ for_weather: false })}
              />
            </div>
          </Field>

          <Field
            label="Shirt sleeves"
            value={preferences.folds_sleeves ? "Folded" : "Down"}
            help="How you like to wear casual shirts when it is warm enough."
          >
            <div className="flex gap-2">
              <Choice
                label="Folded"
                selected={preferences.folds_sleeves}
                onSelect={() => save({ folds_sleeves: true })}
              />
              <Choice
                label="Down"
                selected={!preferences.folds_sleeves}
                onSelect={() => save({ folds_sleeves: false })}
              />
            </div>
          </Field>

          <BodyPhoto />

          {account?.is_owner && <People ownEmail={account.email} />}
          {account?.email && <AccountSettings account={account} />}
        </Fields>
      </div>
    </div>
  );
}
