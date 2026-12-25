"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountForm, EmailField } from "@/components/account-form";
import { ACCOUNT_URL } from "@/lib/account";
import { sendJson } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState<string>();

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">
        {sentTo ? "Check your email" : "Choose a new password"}
      </h1>
      {sentTo ? (
        <p role="status" className="mt-3 text-muted">
          If {sentTo} has an account, a link to choose a new password is on its
          way.
        </p>
      ) : (
        <>
          <p className="mt-3 text-muted">We will email you a link.</p>
          <AccountForm
            button="Email me a link"
            onSubmit={async ({ email }) => {
              await sendJson("POST", `${ACCOUNT_URL}/forgot-password`, {
                email,
              });
              setSentTo(email);
            }}
          >
            <EmailField />
          </AccountForm>
        </>
      )}
      <p className="mt-5 text-sm">
        <Link href="/sign-in" className="underline">
          Back to sign in
        </Link>
      </p>
    </>
  );
}
