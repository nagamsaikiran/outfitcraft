// Shows the outfit of the day, and opens it when tapped.

self.addEventListener("push", (event) => {
  const { title, body, image } = event.data.json();
  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      image: image || undefined,
      icon: "/icon-192.png",
      badge: "/badge.png",
      tag: "outfit-of-the-day",
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow("/outfits"));
});
