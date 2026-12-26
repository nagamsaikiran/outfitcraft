import type { Item } from "./items";

export const ITEMS_URL = "/api/items";
export const SIGN_IN_URL = "/api/account/sign-in";

async function request(url: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(url, init);
  if (response.status === 401 && url !== SIGN_IN_URL) {
    window.location.replace("/sign-in");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : "Something went wrong. Please try again.",
    );
  }
  return response;
}

export async function fetchJson<T>(url: string): Promise<T> {
  return (await request(url)).json();
}

export async function sendPhoto(
  url: string,
  photo: Blob,
  method: "POST" | "PUT" = "POST",
): Promise<void> {
  const body = new FormData();
  body.append("photo", photo, "photo.jpg");
  await request(url, { method, body });
}

/** Sends a change and returns the updated record. */
export async function sendJson<T>(
  method: "POST" | "PUT" | "DELETE",
  url: string,
  body?: unknown,
): Promise<T> {
  const response = await request(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  // Some changes have nothing to return.
  return response.status === 204 ? (undefined as T) : response.json();
}

export function updateItem(item: Item): Promise<Item> {
  return sendJson("PUT", `${ITEMS_URL}/${item.id}`, item);
}

export function redrawItem(id: string): Promise<Item> {
  return sendJson("POST", `${ITEMS_URL}/${id}/redraw`);
}

export function setInLaundry(id: string, inLaundry: boolean): Promise<Item> {
  return sendJson("PUT", `${ITEMS_URL}/${id}/laundry`, {
    in_laundry: inLaundry,
  });
}

export async function finishLaundry(): Promise<void> {
  await request("/api/laundry/done", { method: "POST" });
}

export async function deleteRecord(url: string): Promise<void> {
  await request(url, { method: "DELETE" });
}

export function deleteItem(id: string): Promise<void> {
  return deleteRecord(`${ITEMS_URL}/${id}`);
}

export function deleteDevice(endpoint: string): Promise<void> {
  return deleteRecord(
    `/api/reminder/devices?endpoint=${encodeURIComponent(endpoint)}`,
  );
}
