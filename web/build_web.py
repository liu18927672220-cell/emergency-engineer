"""
بناء نسخة المتصفح (تشتغل على الموبايل والتابلت وأي كمبيوتر) من نفس كود Python للنسخة 2D.

الفكرة:
  - أداة pygbag تحوّل اللعبة لـ WebAssembly (بايثون نفسها تشتغل داخل المتصفح).
  - كل ملفات التشغيل (مفسّر بايثون، pygame، ...) تنحفظ ويه اللعبة بنفس الموقع،
    فما تحتاج أي سيرفر خارجي: تشتغل على أي شبكة، وبعد أول تحميل تشتغل حتى بدون إنترنت.
  - مكتبات العربي (arabic-reshaper و python-bidi 0.4.2 لأنها Python صافية) تنحط ويه اللعبة.

التشغيل (يحتاج إنترنت مرة وحدة وقت البناء):
    pip install pygbag==0.9.3
    python web/build_web.py
النتيجة بمجلد web/_site — ترفعها على GitHub Pages (فرع gh-pages).
تصميم وبرمجة: عبدالله خماس Nix
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(HERE, "_build")
APP = os.path.join(BUILD, "emergency_engineer")
CDN = os.path.join(BUILD, "cdn")
SITE = os.path.join(HERE, "_site")
PORT = 8765
ARCHIVES = "https://raw.githubusercontent.com/pygame-web/archives/main/"

# ملفات التشغيل اللي يحتاجها pygbag 0.9 (بايثون 3.12)
RUNTIME = ["pythons.js", "cpythonrc.py", "browserfs.min.js", "empty.html", "vtx.js", "favicon.png", "default.tmpl",
           "vt/xterm.js", "vt/xterm.css", "vt/xterm-addon-image.js",
           "cpython312/main.js", "cpython312/main.data", "cpython312/main.wasm"]
REPO_FILES = ["repo/index-090-cp312.json", "repo/repodata.json",
              "repo/cp312/pygame_static-1.0-cp312-cp312-wasm32_bi_emscripten.whl"]
PURE_LIBS = ["python-bidi==0.4.2", "six", "arabic-reshaper==3.1.0"]


def fetch(rel):
    dst = os.path.join(CDN, rel)
    if os.path.exists(dst):
        return
    url = ARCHIVES + (rel if rel.startswith("repo/") else "0.9/" + rel)
    print("تحميل", rel)
    data = urllib.request.urlopen(url, timeout=300).read()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)


def patch_runtime():
    # pythons.js: أي رابط لسيرفر pygame-web الخارجي يتحول لنسخة الموقع نفسه
    p = os.path.join(CDN, "pythons.js")
    s = open(p, encoding="utf-8").read()
    if "__EE_CDN" not in s:
        pre = r"""// Emergency Engineer: self-host everything (no external CDN) so it works on any network
window.__EE_CDN = (function () {
    const sc = (document.currentScript && document.currentScript.src) ? document.currentScript : Array.from(document.scripts).find(x => x.src && x.src.includes('pythons.js'));
    return sc ? new URL('.', sc.src).href : '';
})();
window.__ee_url = function (u) {
    if (typeof u === 'string' && window.__EE_CDN) {
        if (u.startsWith('https://pygame-web.github.io/archives/repo/')) return window.__EE_CDN + 'repo/' + u.slice(43);
        if (u.startsWith('https://pygame-web.github.io/archives/0.9/')) return window.__EE_CDN + u.slice(42);
        if (u.startsWith('https://pygame-web.github.io/cdn/0.9/')) return window.__EE_CDN + u.slice(37);
    }
    return u;
};
(function () { const f = window.fetch.bind(window); window.fetch = (u, o) => f(window.__ee_url(u), o); })();
"""
        old = '    console.log("Begin.cross_file.fetch", url, flags || FETCH_FLAGS )'
        assert old in s, "pythons.js تغيّر، راجع الباتش"
        s = pre + s.replace(old, "    url = window.__ee_url(url)\n" + old, 1)
        open(p, "w", encoding="utf-8").write(s)
    shutil.copy(os.path.join(CDN, "cpythonrc.py"), os.path.join(CDN, "pythonrc.py"))


def make_app():
    shutil.rmtree(APP, ignore_errors=True)
    os.makedirs(os.path.join(APP, "assets"))
    ign = shutil.ignore_patterns("__pycache__")
    shutil.copytree(os.path.join(REPO, "game"), os.path.join(APP, "game"), ignore=ign)
    shutil.copytree(os.path.join(REPO, "assets", "fonts"), os.path.join(APP, "assets", "fonts"))
    shutil.copy(os.path.join(HERE, "main.py"), os.path.join(APP, "main.py"))
    wheels = os.path.join(BUILD, "wheels")
    os.makedirs(wheels, exist_ok=True)
    subprocess.check_call([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "-d", wheels] + PURE_LIBS)
    for w in os.listdir(wheels):
        if w.endswith(".whl"):
            with zipfile.ZipFile(os.path.join(wheels, w)) as z:
                for n in z.namelist():
                    if ".dist-info/" not in n:
                        z.extract(n, APP)


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def pygbag_build():
    handler = lambda *a, **k: _Quiet(*a, directory=BUILD, **k)  # noqa: E731
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        subprocess.check_call([sys.executable, "-m", "pygbag", "--build", "--ume_block", "0",
                               "--title", "Emergency Engineer", "--cdn", "http://127.0.0.1:%d/cdn/" % PORT, APP])
    finally:
        srv.shutdown()


def make_site():
    web = os.path.join(APP, "build", "web")
    shutil.rmtree(SITE, ignore_errors=True)
    os.makedirs(SITE)
    shutil.copy(os.path.join(web, "emergency_engineer.apk"), SITE)
    shutil.copytree(CDN, os.path.join(SITE, "cdn"), ignore=shutil.ignore_patterns("default.tmpl"))
    h = open(os.path.join(web, "index.html"), encoding="utf-8").read()
    base = "http://127.0.0.1:%d/cdn/" % PORT
    h = h.replace('cdn : "%s",' % base, 'cdn : new URL("cdn/", location.href).href,')
    h = h.replace(base + "/", "cdn/").replace(base, "cdn/")
    h = h.replace('<html lang="en-us">', '<html lang="ar">', 1)
    h = h.replace("background-color:powderblue;", "background-color:#0e141c;")
    h = h.replace('platform.document.body.style.background = "#7f7f7f"', 'platform.document.body.style.background = "#0e141c"')
    h = h.replace("<title>Emergency Engineer</title>", open(os.path.join(HERE, "head.html"), encoding="utf-8").read(), 1)
    h = h.replace("<body>", "<body>\n" + open(os.path.join(HERE, "body.html"), encoding="utf-8").read(), 1)
    assert "127.0.0.1" not in h
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(h)
    for f in ("icon-192.png", "icon-512.png", "manifest.json"):
        shutil.copy(os.path.join(HERE, f), SITE)
    shutil.copy(os.path.join(HERE, "icon-192.png"), os.path.join(SITE, "favicon.png"))
    open(os.path.join(SITE, ".nojekyll"), "w").close()
    # Service Worker: يحفظ كل الملفات بالجهاز بعد أول تحميل (تشتغل بدون إنترنت)
    files = ["./"]
    for root, _, fs in os.walk(SITE):
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), SITE).replace(os.sep, "/")
            if rel not in ("sw.js", ".nojekyll"):
                files.append(rel)
    ver = str(int(os.path.getmtime(os.path.join(SITE, "emergency_engineer.apk"))))
    sw = open(os.path.join(HERE, "sw_template.js"), encoding="utf-8").read()
    sw = sw.replace("__VERSION__", ver).replace("__FILES__", json.dumps(sorted(files), indent=1))
    open(os.path.join(SITE, "sw.js"), "w", encoding="utf-8").write(sw)


if __name__ == "__main__":
    os.makedirs(CDN, exist_ok=True)
    for rel in RUNTIME + REPO_FILES:
        fetch(rel)
    patch_runtime()
    make_app()
    pygbag_build()
    make_site()
    print("تم. الموقع جاهز بمجلد:", SITE)
