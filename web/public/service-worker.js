// Shows messages, such as the outfit of the day, and opens their page when tapped.

self.addEventListener("push", (event) => {
  const { title, body, image, address, tag } = event.data.json();
  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      image: image || undefined,
      icon: "/icon-192.png",
      badge: "/badge.png",
      tag,
      data: { address },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data.address));
});
