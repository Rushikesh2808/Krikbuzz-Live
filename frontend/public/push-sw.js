// Push-only worker: intentionally no fetch interception or asset caching.
self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

self.addEventListener("push", event => {
    let message;
    try {
        message = event.data?.json();
    } catch {
        return;
    }
    if (!message || typeof message.body !== "string") return;
    event.waitUntil(self.registration.showNotification("WICKET! · Krikbuzz Live", {
        body: message.body,
        tag: message.tag,
        renotify: false,
        data: { url: "/" }
    }));
});

self.addEventListener("notificationclick", event => {
    event.notification.close();
    event.waitUntil((async () => {
        const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
        const existing = windows.find(client => new URL(client.url).origin === self.location.origin);
        if (existing) return existing.focus();
        return self.clients.openWindow("/");
    })());
});
