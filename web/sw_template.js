// يحفظ اللعبة بالجهاز بعد أول تحميل، فتشتغل بعدين حتى بدون إنترنت أو على شبكة ضعيفة
const CACHE = "ee-__VERSION__";
const FILES = __FILES__;
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(FILES.map(f => c.add(f).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  const url = e.request.url.split("#")[0];
  e.respondWith(caches.open(CACHE).then(c => c.match(url, {ignoreSearch: true}).then(hit => hit || fetch(e.request).then(r => {
    if (r.ok && new URL(url).origin === location.origin) c.put(url, r.clone());
    return r;
  }))));
});
