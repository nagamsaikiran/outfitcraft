import { sendJson } from "./api";

export const ACCOUNT_URL = "/api/account";
export const PEOPLE_URL = `${ACCOUNT_URL}/people`;

export type Account = {
  /** Empty when the app runs for a single local user. */
  email: string;
  is_owner: boolean;
};

export type Person = { email: string; has_joined: boolean };

/** Loads a new page, so nothing of the last person stays in memory. */
export function openPage(path: string): void {
  window.location.replace(path);
}

export async function signOut(): Promise<void> {
  await sendJson("POST", `${ACCOUNT_URL}/sign-out`);
  openPage("/sign-in");
}
