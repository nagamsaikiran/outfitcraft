"use client";

import { useState } from "react";

const INPUT = "mt-1 block w-full rounded-md border border-line bg-tile px-3";

type AccountFormProps = {
  button: string;
  onSubmit: (values: { email: string; password: string }) => Promise<unknown>;
  children: React.ReactNode;
};

export function AccountForm({ button, onSubmit, children }: AccountFormProps) {
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(form: HTMLFormElement) {
    const values = new FormData(form);
    setIsSending(true);
    setError(undefined);
    try {
      await onSubmit({
        email: String(values.get("email") ?? ""),
        password: String(values.get("password") ?? ""),
      });
    } catch (error) {
      setError(error instanceof Error ? error.message : "Please try again.");
      setIsSending(false);
    }
  }

  return (
    <form
      // A form sent before the page is ready must not put a password in the address.
      method="post"
      className="mt-6 space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        void submit(event.currentTarget);
      }}
    >
      {children}
      {error && (
        <p role="alert" className="text-sm text-alert">
          {error}
        </p>
      )}
      <button
        type="submit"
        disabled={isSending}
        className="w-full rounded-md bg-ink px-5 py-3 font-medium text-page disabled:opacity-60"
      >
        {button}
      </button>
    </form>
  );
}

export function EmailField({ value }: { value?: string }) {
  return (
    <label className="block text-sm">
      Email
      <input
        name="email"
        type="email"
        autoComplete="username"
        maxLength={254}
        required
        readOnly={value !== undefined}
        defaultValue={value}
        className={`${INPUT} py-2.5 text-base read-only:text-muted`}
      />
    </label>
  );
}

export function PasswordField({ isNew = false }: { isNew?: boolean }) {
  const [isShown, setIsShown] = useState(false);

  return (
    <div>
      <div className="flex justify-between text-sm">
        <label htmlFor="password">Password</label>
        <button
          type="button"
          onClick={() => setIsShown(!isShown)}
          className="text-muted underline"
        >
          {isShown ? "Hide" : "Show"}
        </button>
      </div>
      <input
        id="password"
        name="password"
        type={isShown ? "text" : "password"}
        autoComplete={isNew ? "new-password" : "current-password"}
        aria-describedby={isNew ? "password-help" : undefined}
        minLength={isNew ? 10 : undefined}
        maxLength={isNew ? 72 : 200}
        required
        className={`${INPUT} py-2.5 text-base`}
      />
      {isNew && (
        <p id="password-help" className="mt-1.5 text-sm text-muted">
          At least 10 characters. A few plain words work well.
        </p>
      )}
    </div>
  );
}
