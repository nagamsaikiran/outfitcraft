import { deleteDevice, fetchJson, sendJson } from "./api";

export const REMINDER_URL = "/api/reminder";

export type Reminder = {
  send_at: string;
  timezone: string;
  fahrenheit: boolean;
  /** Empty when no email is wanted. */
  email: string;
  can_email: boolean;
  /** Null when notifications are not set up on the server. */
  push_key: string | null;
};

type NotificationSupport = "yes" | "needs-home-screen" | "no";

function notificationSupport(): NotificationSupport {
  if ("serviceWorker" in navigator && "PushManager" in window) return "yes";
  // iPhones and iPads only offer notifications to sites on the Home Screen.
  return /iPhone|iPad/.test(navigator.userAgent) ? "needs-home-screen" : "no";
}

async function currentSubscription(): Promise<PushSubscription | null> {
  const registration = await navigator.serviceWorker.getRegistration();
  return (await registration?.pushManager.getSubscription()) ?? null;
}

/** Whether this device shows the morning message. */
export async function hasNotifications(): Promise<boolean> {
  if (notificationSupport() !== "yes") return false;
  const subscription = await currentSubscription();
  if (!subscription) return false;
  // A browser may only be waiting to hear that photos are ready.
  const endpoint = encodeURIComponent(subscription.endpoint);
  return fetchJson(`${REMINDER_URL}/devices?endpoint=${endpoint}`);
}

const NOT_SUPPORTED = {
  "needs-home-screen":
    "On an iPhone, first tap Share, then Add to Home Screen. Open the app from there and come back to this setting.",
  no: "This browser cannot show notifications.",
};

export async function turnOnNotifications(
  pushKey: string | null,
  getsOutfits = true,
): Promise<void> {
  const support = notificationSupport();
  if (support !== "yes") throw new Error(NOT_SUPPORTED[support]);
  if (!pushKey) {
    throw new Error(
      "Notifications are not set up yet. The README explains how.",
    );
  }
  // Asked first, because iPhones only allow the question right after a tap.
  if ((await Notification.requestPermission()) !== "granted") {
    throw new Error(
      "Notifications are blocked. Allow them for this site in your browser or phone settings.",
    );
  }
  await navigator.serviceWorker.register("/service-worker.js");
  const registration = await navigator.serviceWorker.ready;
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: pushKey,
  });
  try {
    await sendJson("PUT", `${REMINDER_URL}/devices`, {
      ...subscription.toJSON(),
      gets_outfits: getsOutfits,
    });
  } catch (error) {
    await subscription.unsubscribe();
    throw error;
  }
}

export async function turnOffNotifications(): Promise<void> {
  const subscription = await currentSubscription();
  if (!subscription) return;
  await deleteDevice(subscription.endpoint);
  await subscription.unsubscribe();
}
