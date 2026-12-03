// Offline support: everything is fetched fresh when online and served from cache when offline.
const CACHE = "gopl-v3";
const SHELL = ["./", "index.html", "css/style.css", "css/print.css", "js/app.js", "js/views.js", "js/actions.js", "js/pricing.js",
  "js/format.js", "js/search.js", "js/store.js", "js/quote.js", "js/icons.js", "js/terms.js", "assets/logo.jpg", "templates/quotation.docx"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  // Network first, cache as the offline fallback: nobody should keep making quotes with an outdated app.
  e.respondWith(fetch(e.request, { cache: "no-cache" })
    .then((r) => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); } return r; })
    .catch(() => caches.match(e.request)));
});
