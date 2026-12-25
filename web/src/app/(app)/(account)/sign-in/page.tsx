"use client";

import Link from "next/link";
import {
  AccountForm,
  EmailField,
  PasswordField,
} from "@/components/account-form";
import { openPage } from "@/lib/account";
import { sendJson, SIGN_IN_URL } from "@/lib/api";

export default function SignInPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
      <AccountForm
        button="Sign in"
        onSubmit={async (values) => {
          await sendJson("POST", SIGN_IN_URL, values);
          openPage("/outfits");
        }}
      >
        <EmailField />
        <PasswordField />
      </AccountForm>
      <p className="mt-5 text-sm">
        <Link href="/forgot-password" className="underline">
          Forgot your password?
        </Link>
      </p>
      <p className="mt-8 border-t border-line pt-5 text-sm text-muted">
        Accounts are by invitation. The{" "}
        {/* The demo has its own document, so the link loads a new one. */}
        <a href="/demo" className="underline">
          demo
        </a>{" "}
        works without one.
      </p>
    </>
  );
}
