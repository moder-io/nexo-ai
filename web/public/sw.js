self.addEventListener("install", (e) =>
  e.waitUntil(caches.open("nexo-1").then((c) => c.addAll(["/", "/logo.svg"]))),
);
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (
    u.origin !== location.origin ||
    e.request.method !== "GET" ||
    !(u.pathname === "/" || u.pathname.startsWith("/assets/"))
  )
    return;
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        if (r.ok) {
          let copy = r.clone();
          e.waitUntil(
            caches.open("nexo-1").then((c) => c.put(e.request, copy)),
          );
        }
        return r;
      })
      .catch(() => caches.match(e.request)),
  );
});
