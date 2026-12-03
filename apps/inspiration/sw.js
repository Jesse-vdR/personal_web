// Network-first SW. Pre-caches the app shell on install (best-effort —
// individual file failures don't abort install). Serves from cache only
// when the network fails. Bump CACHE on intentional cache flush.

const CACHE = "inspiration-app-v3";

const SHELL = [
  "./",
  "./index.html",
  "./app.js",
  "./style.css",
  "./manifest.json",
  "./icon-192.png",
  "./icon-512.png",
  // Shared design-system shell (served same-origin via nginx alias).
  "/shell/shell.css",
  "/shell/shell.js",
  "/shell/fonts/Geist-Variable.woff2",
  "/shell/fonts/GeistMono-Variable.woff2",
];

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE).then((c) =>
      Promise.allSettled(SHELL.map((url) => c.add(url))),
    ),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))),
    ).then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname === "/sw.js") return;

  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok) {
          const clone = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, clone));
        }
        return res;
      })
      .catch(() =>
        caches.match(e.request).then((r) =>
          r || (e.request.mode === "navigate" ? caches.match("./") : null),
        ),
      ),
  );
});
