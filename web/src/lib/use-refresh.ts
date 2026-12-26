import { useSWRConfig } from "swr";
import { ITEMS_URL } from "./api";
import { FAVORITES_URL } from "./favorites";
import { INSIGHTS_URL } from "./insights";
import { WEEKS_URL } from "./outfits";
import { TRY_ON_URL } from "./try-on";

/** Returns a function that reloads everything a wardrobe change can affect. */
export function useRefresh(): () => Promise<unknown> {
  const { mutate } = useSWRConfig();
  return () =>
    mutate(
      (key) =>
        typeof key === "string" &&
        (key === ITEMS_URL ||
          key === FAVORITES_URL ||
          key === TRY_ON_URL ||
          key.startsWith(INSIGHTS_URL) ||
          key.startsWith(WEEKS_URL)),
    );
}
