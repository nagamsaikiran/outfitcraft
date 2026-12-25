"use client";

import { useState } from "react";
import { useIsPhone } from "@/lib/use-is-phone";

type PhoneSheetProps = { label: string; children: React.ReactNode };

/** On a phone, a button that slides its content up. Elsewhere, the content. */
export function PhoneSheet({ label, children }: PhoneSheetProps) {
  const isPhone = useIsPhone();
  const [open, setOpen] = useState(false);

  if (!isPhone) return children;

  return (
    <>
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        className="grow rounded-md border border-line bg-tile px-3 py-2.5 text-sm font-medium"
      >
        {label}
      </button>
      {open && (
        <dialog
          ref={showModal}
          aria-label={label}
          onClose={() => setOpen(false)}
          // Only a tap beside the sheet lands on the dialog itself.
          onClick={(event) =>
            event.target === event.currentTarget && setOpen(false)
          }
          className="sheet mt-auto mb-0 max-h-[85dvh] w-full max-w-none overflow-y-auto overscroll-contain rounded-t-2xl bg-page text-ink backdrop:bg-ink/40"
        >
          <div className="px-4 pb-[calc(1.5rem+env(safe-area-inset-bottom))]">
            <div className="sticky top-0 flex items-center justify-between bg-page py-3">
              <p className="font-semibold">{label}</p>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="-mr-2 p-2 text-sm underline"
              >
                Close
              </button>
            </div>
            {children}
          </div>
        </dialog>
      )}
    </>
  );
}

function showModal(dialog: HTMLDialogElement | null) {
  if (dialog && !dialog.open) dialog.showModal();
}
