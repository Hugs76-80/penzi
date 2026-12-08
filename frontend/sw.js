"use strict";

const CACHE = "penzi-shell-v1";
const SHELL = ["/", "/css/style.css", "/js/app.js", "/manifest.json", "/assets/icon-192.png"];

// Only the app's own screens and files are cached. Messages (/api) never are.
const isShellRequest = (url) =>
  url.pathname === "/" ||
  url.pathname === "/manifest.json" ||
  /^\/(css|js|assets)\//.test(url.pathname);

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
  );
  self.clients.claim();
});

// Network first, so a new version shows up straight away; the saved copy is
// only used when the network fails.
self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || !isShellRequest(url)) {
    return;
  }
  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(() => caches.match(request))
  );
});
