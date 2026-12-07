// Network first (fresh news), fall back to cache when offline.
const CACHE = "swipe-news-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then(r => {
      const copy = r.clone();
      caches.open(CACHE).then(c => c.put(e.request.url.split("?")[0], copy));
      return r;
    }).catch(() => caches.match(e.request.url.split("?")[0]))
  );
});
