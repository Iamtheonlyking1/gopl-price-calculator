// Offline support: app files load from cache, price data is fetched fresh when online.
const CACHE = "gopl-v1";
const SHELL = ["./", "index.html", "css/style.css", "css/print.css", "js/app.js", "js/views.js", "js/actions.js", "js/pricing.js",
  "js/format.js", "js/search.js", "js/store.js", "js/quote.js", "js/icons.js", "js/terms.js", "assets/logo.jpg", "templates/quotation.docx"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const data = url.pathname.includes("/data/");
  e.respondWith(data
    ? fetch(e.request).catch(() => caches.match(e.request))
    : caches.match(e.request).then((hit) => {
        const net = fetch(e.request).then((r) => { caches.open(CACHE).then((c) => c.put(e.request, r.clone())); return r; }).catch(() => hit);
        return hit || net;
      }));
});
