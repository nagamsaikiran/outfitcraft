"use client";

import Link from "next/link";
import { useState } from "react";
import { Field } from "@/components/field";
import { type Account, signOut } from "@/lib/account";
import { hasNotifications, turnOffNotifications } from "@/lib/reminder";

export function AccountSettings({ account }: { account: Account }) {
  const [error, setError] = useState<string>();

  async function leave() {
    try {
      // The next person on this device should not get these messages.
      if (await hasNotifications()) await turnOffNotifications();
      await signOut();
    } catch (error) {
      setError(error instanceof Error ? error.message : "Please try again.");
    }
  }

  return (
    <Field label="Account" value="">
      <p className="truncate">{account.email}</p>
      <div className="mt-3 flex items-center gap-5 text-sm">
        <button
          type="button"
          onClick={() => void leave()}
          className="rounded-md border border-line bg-tile px-4 py-2 font-medium"
        >
          Sign out
        </button>
        <Link href="/forgot-password" className="underline">
          Change password
        </Link>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-sm text-alert">
          {error}
        </p>
      )}
    </Field>
  );
}
