// يحفظ اللعبة بالجهاز بعد أول تحميل، فتشتغل بعدين حتى بدون إنترنت أو على شبكة ضعيفة
const CACHE = "ee-1795865617";
const FILES = [
 "./",
 "cdn/browserfs.min.js",
 "cdn/cpython312/main.data",
 "cdn/cpython312/main.js",
 "cdn/cpython312/main.wasm",
 "cdn/cpythonrc.py",
 "cdn/empty.html",
 "cdn/favicon.png",
 "cdn/pythonrc.py",
 "cdn/pythons.js",
 "cdn/repo/cp312/pygame_static-1.0-cp312-cp312-wasm32_bi_emscripten.whl",
 "cdn/repo/index-090-cp312.json",
 "cdn/repo/repodata.json",
 "cdn/vt/xterm-addon-image.js",
 "cdn/vt/xterm.css",
 "cdn/vt/xterm.js",
 "cdn/vtx.js",
 "emergency_engineer.apk",
 "favicon.png",
 "icon-192.png",
 "icon-512.png",
 "index.html",
 "manifest.json"
];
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
