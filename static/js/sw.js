const cacheName = "ripetizioni-static-v4";
const assets = [
  "/offline/", "/static/vendor/bootstrap.css", "/static/css/input.css", "/static/vendor/alpine.js",
  "/static/vendor/calendar.js", "/static/vendor/calendar-it.js", "/static/vendor/chart.js",
  "/static/js/workspace.js", "/static/js/register.js", "/static/manifest.webmanifest",
  "/static/icons/app-192.png", "/static/icons/app-512.png",
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(cacheName).then(cache => cache.addAll(assets)));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys
    .filter(key => key.startsWith("ripetizioni-static-") && key !== cacheName)
    .map(key => caches.delete(key)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/offline/")));
  } else if (assets.includes(url.pathname) && url.pathname.startsWith("/static/")) {
    event.respondWith(fetch(request).catch(() => caches.match(url.pathname)));
  }
});
