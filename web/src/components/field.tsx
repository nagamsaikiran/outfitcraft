"use client";

import { useIsPhone } from "@/lib/use-is-phone";

export function Fields({ children }: { children: React.ReactNode }) {
  return (
    <div className="divide-y divide-line border-y border-line sm:space-y-6 sm:divide-y-0 sm:border-0">
      {children}
    </div>
  );
}

type FieldProps = {
  label: string;
  /** What is chosen now, shown on a phone while the field is closed. */
  value: string;
  help?: string;
  children: React.ReactNode;
};

/** On a phone, one line that opens. Only one field is open at a time. */
export function Field({ label, value, help, children }: FieldProps) {
  const isPhone = useIsPhone();
  const helpText = help && <p className="mb-3 text-sm text-muted">{help}</p>;

  if (!isPhone) {
    return (
      <fieldset className="min-w-0">
        <legend className="mb-2 text-sm font-medium">{label}</legend>
        {helpText}
        {children}
      </fieldset>
    );
  }
  return (
    <details name="field" className="group">
      <summary className="flex cursor-pointer list-none items-center gap-3 py-3 text-sm [&::-webkit-details-marker]:hidden">
        <span className="font-medium">{label}</span>
        <span className="grow truncate text-right text-muted">
          <span className="inline-block first-letter:uppercase">{value}</span>
        </span>
        <svg
          viewBox="0 0 12 12"
          aria-hidden
          className="size-3 shrink-0 fill-none stroke-muted stroke-[1.5] transition-transform group-open:rotate-180"
        >
          <path d="m2 4 4 4 4-4" />
        </svg>
      </summary>
      <div className="pb-4">
        {helpText}
        {children}
      </div>
    </details>
  );
}
