import { deleteDevice, sendJson } from "./api";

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

export type NotificationSupport = "yes" | "needs-home-screen" | "no";

export function notificationSupport(): NotificationSupport {
  if ("serviceWorker" in navigator && "PushManager" in window) return "yes";
  // iPhones and iPads only offer notifications to sites on the Home Screen.
  return /iPhone|iPad/.test(navigator.userAgent) ? "needs-home-screen" : "no";
}

async function currentSubscription(): Promise<PushSubscription | null> {
  const registration = await navigator.serviceWorker.getRegistration();
  return (await registration?.pushManager.getSubscription()) ?? null;
}

export async function hasNotifications(): Promise<boolean> {
  return (
    notificationSupport() === "yes" && (await currentSubscription()) !== null
  );
}

export async function turnOnNotifications(pushKey: string): Promise<void> {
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
    await sendJson("PUT", `${REMINDER_URL}/devices`, subscription);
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
