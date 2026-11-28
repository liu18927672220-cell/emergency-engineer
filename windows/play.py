"""
مشغّل نسخة الكمبيوتر الجاهزة (برنامج exe ما يحتاج Python ولا إنترنت).

  EmergencyEngineer3D.exe : النسخة 3D. إذا كارت الشاشة ما يدعمها، تشتغل النسخة 2D تلقائياً.
  EmergencyEngineer2D.exe : النسخة 2D الخفيفة (تشتغل على أي حاسبة).

خيارات: --window (نافذة)  --low (جودة منخفضة)  --2d  --selftest <مجلد> (فحص تلقائي)
تصميم وبرمجة: عبدالله خماس Nix
"""
import os
import subprocess
import sys
import traceback

FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not FROZEN:
    sys.path.insert(0, HERE)
EXE = os.path.basename(sys.executable).lower() if FROZEN else ""
TITLE = "مهندس الطوارئ — عبدالله خماس Nix"
FILES = os.path.join(HERE, "EmergencyEngineer_files")     # التقارير والنتائج والسجلات


def _setup_logs():
    """البرنامج بدون شاشة سوداء (console)، فنخلي الرسائل تنكتب بملف log.txt جنب البرنامج."""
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


def _write_error(tb):
    try:
        os.makedirs(FILES, exist_ok=True)
        import datetime
        with open(os.path.join(FILES, "error_log.txt"), "a", encoding="utf-8") as f:
            f.write("==== %s  %s\n%s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), " ".join(sys.argv), tb))
    except OSError:
        pass


def _close_splash():
    """شاشة "جاري التشغيل" تطلع لحد ما تنفتح نافذة اللعبة."""
    if "_PYI_SPLASH_IPC" not in os.environ:
        return
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass


def want_2d():
    return "--2d" in sys.argv or "2d" in EXE


def run_2d():
    from game.app import App
    app = App()
    _close_splash()
    app.run()


def run_3d():
    from game3d.app3d import App3D
    app = App3D(fullscreen="--window" not in sys.argv)
    gsg = app.u.win.getGsg()
    glsl = (gsg.getDriverShaderVersionMajor(), gsg.getDriverShaderVersionMinor())
    if not gsg.getSupportsGlsl() or glsl < (1, 40):        # شيدرات اللعبة تحتاج GLSL 1.40 (OpenGL 3.1)
        raise RuntimeError("old graphics card: GLSL %d.%d, OpenGL %s" % (glsl + (gsg.getDriverVersion(),)))
    _close_splash()
    app.run()


# --------------------------------------------------------------------- فحص تلقائي (يستخدمه GitHub)
def selftest_2d(out, log):
    import pygame
    import game.app as A
    try:
        app = A.App()
    except pygame.error as e:            # حاسبة بدون شاشة: نكمل الفحص بدون نافذة
        log.write("no display (%s), using dummy video\n" % e)
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.quit()
        app = A.App()

    def run(sec, events=()):
        for i in range(int(sec * 60)):
            app.step(1 / 60, list(events) if i == 0 else [])
            pygame.display.flip()
            pygame.event.pump()

    def key(ch):
        return pygame.event.Event(pygame.KEYDOWN, key=ord(ch), unicode=ch, mod=0, scancode=0)

    def shot(name):
        pygame.image.save(app.screen, os.path.join(out, name))

    run(1)
    shot("2d_menu.png")
    app.start_shift(full=True)
    for ci in range(len(app.queue)):
        sc = app.scene
        assert isinstance(sc, A.CaseScene), type(sc)
        run(0.5)
        for k in "1234":
            run(0.2, [key(k)])
        run(0.2, [key("5")])
        right = next(i for i, o in enumerate(sc.diag) if o["ok"])
        run(0.2, [key(str(right + 1))])
        fix = next(i for i, o in enumerate(sc.fixo) if o["ok"])
        run(0.2, [key(str(fix + 1))])
        run(0.5)
        if ci == 0:
            shot("2d_case.png")
        sc.next_case()
    run(0.5)
    shot("2d_report.png")
    ok = isinstance(app.scene, A.ReportScene) and all(r["ok"] for r in app.results)
    log.write("cases=%d all_ok=%s score=%d\n" % (len(app.results), ok, app.total_score()))
    assert ok, "2D cases failed"


def selftest_3d(out, log):
    """يفتح الـ 3D، يصوّر القائمة، يدخل حالة ويصوّر الغرفة. يمشي حسب الفريمات المرسومة مو حسب الوقت،
    لأن الرسم البرمجي (بدون كارت شاشة) أبطأ بهواية وأول فريم ياخذ ثواني."""
    import time
    from panda3d.core import Filename, GraphicsOutput, Texture
    from ursina import application, Vec3
    from game3d.app3d import App3D, CaseScene3D
    from game.cases import CASES
    app = App3D(fullscreen=False)
    gsg = app.u.win.getGsg()
    log.write("window ok: %s | OpenGL %s | GLSL %d.%d\n" % (gsg.getDriverRenderer(), gsg.getDriverVersion(),
              gsg.getDriverShaderVersionMajor(), gsg.getDriverShaderVersionMinor()))
    # نسخة من كل فريم بالذاكرة (تصوير الشاشة يطلع أسود على حاسبة ما بيها شاشة حقيقية)
    frame = Texture()
    app.u.win.addRenderTexture(frame, GraphicsOutput.RTMCopyRam)
    t0 = time.time()
    st = {"step": 0, "frames": 0, "since": t0, "pics": {}}

    def shot(name):
        frame.write(Filename.fromOsSpecific(os.path.join(out, name)))
        data = bytes(frame.getRamImageAs("RGB"))
        step = max(3, (len(data) // 3 // 20000) * 3)
        pix = data[::step] + data[1::step] + data[2::step]      # عينة من الأحمر والأخضر والأزرق
        st["pics"][name] = pix
        log.write("%s: %dx%d average brightness %.1f (%.0f s from start)\n"
                  % (name, frame.getXSize(), frame.getYSize(), sum(pix) / len(pix), time.time() - t0))
        return sum(pix) / len(pix)

    def go():       # حالة انقطاع الكهرباء، والكاميرا يم الشباك
        c = [c for c in CASES if c["id"] == "power"][0]
        app.queue, app.qi = [c], 0
        app.go(CaseScene3D(app, c, 0, 1))
        app.pos, app.yaw, app.pitch = Vec3(3.6, 1.65, 0.6), 90, 0

    def finish(text):
        log.write(text + "\n")
        log.close()
        application.quit()

    def tick(task):
        st["frames"] += 1
        now = time.time()
        waited = now - st["since"]
        if now - t0 > 240:
            finish("RESULT FAIL: timeout at step %d (%d frames)" % (st["step"], st["frames"]))
            return task.done
        if not frame.hasRamImage() or st["frames"] < 10 or waited < 3:
            return task.cont
        if st["step"] == 0:
            menu = shot("3d_menu.png")
            go()
            st.update(step=1, frames=0, since=now)
            if menu <= 8:
                finish("RESULT FAIL: menu frame looks empty")
                return task.done
            return task.cont
        room = shot("3d_room.png")
        a, b = st["pics"]["3d_menu.png"], st["pics"]["3d_room.png"]
        diff = sum(abs(x - y) for x, y in zip(a, b)) / max(1, min(len(a), len(b)))
        log.write("menu vs room difference %.1f | %.1f frames per second\n" % (diff, st["frames"] / waited))
        if room > 8 and diff > 5:       # الصورة مو سودة، وتغيرت من القائمة للغرفة: الغرفة انرسمت فعلاً
            finish("3d ok\nRESULT PASS")
        else:
            finish("RESULT FAIL: room frame looks empty or unchanged")
        return task.done

    app.u.taskMgr.add(tick, "selftest")
    app.run()


def selftest(out):
    _close_splash()
    os.makedirs(out, exist_ok=True)
    mode = "2d" if want_2d() else "3d"
    log = open(os.path.join(out, "selftest_%s.txt" % mode), "w", encoding="utf-8", buffering=1)
    log.write("mode=%s frozen=%s exe=%s\n" % (mode, FROZEN, EXE))
    try:
        if mode == "2d":
            selftest_2d(out, log)
            log.write("RESULT PASS\n")
        else:
            selftest_3d(out, log)
    except SystemExit:
        raise
    except BaseException:
        log.write("RESULT FAIL\n" + traceback.format_exc())
        log.close()
        sys.exit(1)


def main():
    _setup_logs()
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        selftest(sys.argv[i + 1] if i + 1 < len(sys.argv) else os.path.join(HERE, "selftest"))
        return
    if want_2d():
        try:
            run_2d()
        except SystemExit:
            raise
        except Exception:
            _write_error(traceback.format_exc())
            _close_splash()
            _message("صار خطأ وانسدّت اللعبة. التفاصيل بملف EmergencyEngineer_files\\error_log.txt جنب البرنامج.")
        return
    try:
        run_3d()
    except SystemExit:
        raise
    except Exception:
        # غالباً كارت الشاشة قديم وما يدعم الـ 3D: نشغّل النسخة 2D بدالها
        _write_error(traceback.format_exc())
        _close_splash()
        if FROZEN:      # نفس البرنامج بس بالنسخة 2D (عملية جديدة ونظيفة ومستقلة)
            env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            subprocess.Popen([sys.executable, "--2d"], cwd=HERE, env=env)
        else:
            run_2d()


if __name__ == "__main__":
    main()
