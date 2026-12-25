import { useSyncExternalStore } from "react";

const KEY = "analytics";

export type AnalyticsChoice = "allowed" | "refused" | "not asked";

const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

function read(): AnalyticsChoice {
  const choice = localStorage.getItem(KEY);
  return choice === "allowed" || choice === "refused" ? choice : "not asked";
}

/** Undefined until the browser has read the visitor's choice. */
export function useAnalyticsChoice(): AnalyticsChoice | undefined {
  return useSyncExternalStore(subscribe, read, () => undefined);
}

export function chooseAnalytics(choice: "allowed" | "refused") {
  const stops = read() === "allowed" && choice === "refused";
  localStorage.setItem(KEY, choice);
  // Scripts that already run can only be stopped by loading the page again.
  if (stops) location.reload();
  else listeners.forEach((listener) => listener());
}
