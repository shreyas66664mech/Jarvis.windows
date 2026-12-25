/* JARVIS offline helper: always tries the internet first (so updates arrive at once);
   only when offline it uses the last saved copy. Only this site's own files are saved —
   never Gemini, Google or any other website's answers. */
const CACHE = "jarvis-shell-v1";
self.addEventListener("install", e => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== CACHE && k.startsWith("jarvis-shell-")) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || u.origin !== location.origin || u.pathname.includes("/models/") || u.pathname.endsWith(".apk")) return;   // models have their own cache
  e.respondWith((async () => {
    try {
      const res = await fetch(r);
      if (res.ok && res.type === "basic") { const c = await caches.open(CACHE); c.put(r, res.clone()); }
      return res;
    } catch (err) {
      const hit = await caches.match(r, {ignoreSearch: r.mode === "navigate"});
      if (hit) return hit;
      if (r.mode === "navigate") { const home = await caches.match("./", {ignoreSearch: true}) || await caches.match("index.html", {ignoreSearch: true}); if (home) return home; }
      throw err;
    }
  })());
});
