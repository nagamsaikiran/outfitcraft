import { useSyncExternalStore } from "react";

// The width where Tailwind's "sm" begins.
const PHONE = "(max-width: 639.98px)";

function subscribe(onChange: () => void) {
  const query = window.matchMedia(PHONE);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

/** For layouts that differ in more than style. Prefer CSS otherwise. */
export function useIsPhone(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(PHONE).matches,
    () => false,
  );
}
