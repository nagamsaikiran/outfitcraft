"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";
import useSWR from "swr";
import {
  AccountForm,
  EmailField,
  PasswordField,
} from "@/components/account-form";
import { ACCOUNT_URL, openPage } from "@/lib/account";
import { sendJson } from "@/lib/api";
import { SITE_NAME } from "@/lib/site";

type EmailLink = { email: string; purpose: "invitation" | "reset" };

function onAddressChange(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

/** Opened from a link in an email, which carries a key after the "#". */
export default function ChoosePasswordPage() {
  const key = useSyncExternalStore(
    onAddressChange,
    () => window.location.hash.slice(1),
    () => null,
  );
  const { data: link, error } = useSWR(
    key === null ? null : ["email-link", key],
    () => sendJson<EmailLink>("POST", `${ACCOUNT_URL}/link`, { key }),
    { revalidateOnFocus: false, shouldRetryOnError: false },
  );

  if (error) {
    return (
      <>
        <h1 className="text-2xl font-semibold tracking-tight">
          This link does not work
        </h1>
        <p role="alert" className="mt-3 text-muted">
          {error.message}
        </p>
        <p className="mt-3 text-muted">
          If you have an account,{" "}
          <Link href="/forgot-password" className="underline">
            get a new link
          </Link>
          . If you were invited, ask for a new invitation.
        </p>
      </>
    );
  }
  if (!link) return <p className="text-muted">Loading…</p>;

  const isInvited = link.purpose === "invitation";
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">
        {isInvited ? `Join ${SITE_NAME}` : "Choose a new password"}
      </h1>
      <p className="mt-3 text-muted">
        {isInvited
          ? "Only you will see your clothes and outfits."
          : "Your other devices will be signed out."}
      </p>
      <AccountForm
        button={isInvited ? "Create account" : "Save password"}
        onSubmit={async ({ password }) => {
          await sendJson("POST", `${ACCOUNT_URL}/password`, { key, password });
          openPage("/outfits");
        }}
      >
        <EmailField value={link.email} />
        <PasswordField isNew />
      </AccountForm>
    </>
  );
}
