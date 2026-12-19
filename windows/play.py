"""
مشغّل نسخة الكمبيوتر الجاهزة (CalibrationWorkshop.exe): ما يحتاج Python ولا إنترنت.

خيارات: --selftest <مجلد>  يلعب كل الأجهزة تلقائياً ويكتب النتيجة (للفحص على GitHub Actions)
تصميم وبرمجة: عبدالله خماس Nix
"""
import os
import sys
import traceback

FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not FROZEN:
    sys.path.insert(0, HERE)
TITLE = "ورشة المعايرة — عبدالله خماس Nix"
FILES = os.path.join(HERE, "CalibrationWorkshop_files")


def _setup_logs():
    """البرنامج بدون شاشة سوداء، فالرسائل تنكتب بملف log.txt جنب البرنامج."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        os.makedirs(FILES, exist_ok=True)
        f = open(os.path.join(FILES, "log.txt"), "w", encoding="utf-8", buffering=1)
    except OSError:
        f = open(os.devnull, "w")
    sys.stdout = sys.stdout or f
    sys.stderr = sys.stderr or f


def _message(text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, TITLE, 0x40)
    except Exception:
        print(text)


def selftest(out_dir):
    """يلعب كل الأجهزة بالحل الصحيح، ويحفظ صور، ويكتب RESULT PASS إذا كلشي مضبوط."""
    import pygame
    from game import app as A
    from game.cases import CASES
    os.makedirs(out_dir, exist_ok=True)
    lines = []
    app = A.App()

    def frames(n=3):
        for _ in range(n):
            app.step(1 / 60, pygame.event.get())
            pygame.display.flip()

    frames(10)
    pygame.image.save(app.screen, os.path.join(out_dir, "menu.png"))
    app.start_day(full=True)
    for c in CASES:
        sc = app.scene
        for k in range(len(c["inspect"])):
            sc.inspect(k)
        sc.to_measure()
        for k, p in enumerate(c["points"]):
            sc.judge(k, "in" if A.point_ok(c, p, A.true_reading(c, p, sc.st)) else "out")
        if sc.phase == "calibrate":
            g, o = c.get("err", (0.0, 0.0))
            sc.st["zero"], sc.st["span"] = -o, -g
            frames()
            sc.save_cal()
        elif sc.phase == "repair":
            sc.choose_repair(next(i for i, o in enumerate(sc.repair) if o["ok"]))
        sc.choose_verdict(next(i for i, (cd, _) in enumerate(sc.verdicts) if cd == c.get("verdict", "green")))
        frames()
        ok = sc.phase == "done_ok" and not sc.mistakes
        lines.append("%s: %s" % (c["id"], "ok" if ok else "FAIL " + sc.phase))
        if c["id"] == "nibp":
            pygame.image.save(app.screen, os.path.join(out_dir, "case_nibp.png"))
        app.next_case()
    frames()
    pygame.image.save(app.screen, os.path.join(out_dir, "report.png"))
    passed = isinstance(app.scene, A.ReportScene) and all(l.endswith("ok") for l in lines)
    lines.append("RESULT " + ("PASS" if passed else "FAIL"))
    with open(os.path.join(out_dir, "selftest.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    pygame.quit()
    return 0 if passed else 1


def main():
    _setup_logs()
    try:
        if "--selftest" in sys.argv:
            i = sys.argv.index("--selftest")
            out = sys.argv[i + 1] if i + 1 < len(sys.argv) else os.path.join(FILES, "selftest")
            sys.exit(selftest(out))
        from game.app import App
        App().run()
    except SystemExit:
        raise
    except Exception:
        tb = traceback.format_exc()
        try:
            os.makedirs(FILES, exist_ok=True)
            with open(os.path.join(FILES, "error_log.txt"), "a", encoding="utf-8") as f:
                f.write(tb + "\n")
        except OSError:
            pass
        _message("صار خطأ وانحفظ بملف CalibrationWorkshop_files/error_log.txt جنب البرنامج.\n\n" + tb[-600:])
        sys.exit(1)


if __name__ == "__main__":
    main()
