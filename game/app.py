"""
محرك اللعبة: الشاشات (القائمة، الحالة، التقرير، الموسوعة، التعليمات).
"""
import os
import sys
import json
import math
import random
import datetime
import pygame

from . import text as T
from . import ui
from .ui import Button, Monitor, panel
from .cases import CASES, LEVEL_NAMES
from .signals import r_peak_phase, ecg
from .sound import Sound

W, H = 1280, 720
AUTHOR = "عبدالله خماس Nix"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# برنامج الويندوز الجاهز (exe): النتائج والتقارير تنحفظ بمجلد جنب البرنامج
DATA_ROOT = (os.path.join(os.path.dirname(sys.executable), "EmergencyEngineer_files")
             if getattr(sys, "frozen", False) else ROOT)
SAVE_DIR = os.path.join(DATA_ROOT, "saves")
REPORT_DIR = os.path.join(DATA_ROOT, "reports")

# معدل النبض لصوت "بيب" القلب في كل حالة (None = بدون صوت نبض)
BEAT_HR = {"mains50": 78, "leadoff": 82, "wander": 96, "reversal": 70, "spo2": 88, "leakage": 84,
           "dust": 80, "nibp": 76, "sync": 165}

PEN_TOOL, PEN_DIAG, PEN_FIX = 2.0, 12.0, 16.0


# =====================================================================
class Scene:
    def __init__(self, app):
        self.app = app
        self.buttons = []

    def handle(self, ev):
        for b in list(self.buttons):
            if b.handle(ev):
                self.app.sound.play("click")
                return True
        return False

    def update(self, dt):
        mouse = self.app.mouse()
        for b in self.buttons:
            b.update(dt, mouse)

    def draw_buttons(self, surf):
        for b in self.buttons:
            b.draw(surf)


# =====================================================================
class MenuScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0
        cx = W // 2
        bw, bh = 420, 54
        y = 330
        items = [
            ("مناوبة كاملة (%d حالة)" % len(CASES), lambda: app.start_shift(full=True), "primary"),
            ("مناوبة سريعة (5 حالات عشوائية)", lambda: app.start_shift(full=False), "normal"),
            ("موسوعة الأجهزة", lambda: app.go(LibraryScene(app)), "normal"),
            ("طريقة اللعب", lambda: app.go(HelpScene(app)), "normal"),
            ("خروج", app.quit, "danger"),
        ]
        if app.web:          # بالمتصفح ماكو "خروج"، المستخدم يسد الصفحة
            items.pop()
        for label, act, style in items:
            self.buttons.append(Button((cx - bw // 2, y, bw, bh), label, act, style=style, size=20))
            y += bh + 12

    def update(self, dt):
        super().update(dt)
        self.t += dt

    def draw(self, s):
        s.fill(ui.BG)
        # خط تخطيط قلب متحرك بالخلفية
        pts = []
        for x in range(0, W, 3):
            tt = self.t - (W - x) / 260.0
            pts.append((x, 250 - 55 * ecg(tt, 72)))
        pygame.draw.lines(s, (25, 90, 60), False, pts, 2)
        T.draw(s, "مهندس الطوارئ", (W // 2, 70), 64, ui.TXT, True, "center")
        T.draw(s, "Emergency Engineer", (W // 2, 178), 22, ui.ACCENT, True, "center")
        T.draw(s, "قسم هندسة تقنيات الأجهزة الطبية — جامعة دجلة — بغداد", (W // 2, 24), 17, ui.DIM, False, "center")
        T.draw(s, "لعبة محاكاة لتشخيص وإصلاح أعطال الأجهزة الطبية قبل ما يتضرر المريض", (W // 2, 285), 20, ui.DIM, False, "center")
        self.draw_buttons(s)
        best = self.app.best_score()
        if best:
            T.draw(s, "أعلى نتيجة: %d" % best, (W - 30, H - 40), 18, ui.WARN, True, "right")
        T.draw(s, "تصميم وبرمجة: " + AUTHOR, (W // 2, H - 44), 20, ui.WARN, True, "center")
        T.draw(s, "Python + Pygame", (30, H - 40), 16, ui.DIM, False, "left")


# =====================================================================
class TextScene(Scene):
    """شاشة نص قابلة للتمرير (للتعليمات والموسوعة)."""
    title = ""

    def __init__(self, app):
        super().__init__(app)
        self.scroll = 0
        self.buttons.append(Button((40, H - 70, 220, 48), "رجوع للقائمة", lambda: app.go(MenuScene(app)), style="primary"))
        self.content = self.build()

    def build(self):
        return pygame.Surface((10, 10))

    def handle(self, ev):
        if ev.type == pygame.MOUSEWHEEL:
            self.scroll -= ev.y * 40
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_DOWN, pygame.K_PAGEDOWN):
            self.scroll += 60 if ev.key == pygame.K_DOWN else 400
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_UP, pygame.K_PAGEUP):
            self.scroll -= 60 if ev.key == pygame.K_UP else 400
        self.scroll = max(0, min(self.scroll, max(0, self.content.get_height() - (H - 190))))
        return super().handle(ev)

    def draw(self, s):
        s.fill(ui.BG)
        T.draw(s, self.title, (W - 40, 25), 34, ui.TXT, True, "right")
        view = pygame.Rect(40, 90, W - 80, H - 190)
        panel(s, view.inflate(10, 10))
        s.set_clip(view)
        s.blit(self.content, (view.x, view.y - self.scroll))
        s.set_clip(None)
        if self.content.get_height() > view.height:
            T.draw(s, "اسحب بإصبعك لفوق وجوه للمزيد" if self.app.web else "مرّر بعجلة الماوس أو الأسهم للمزيد",
                   (W - 40, H - 62), 16, ui.DIM, False, "right")
        self.draw_buttons(s)


def _compose(blocks, width):
    """بناء سطح طويل من فقرات: (نص، حجم، لون، عريض، مسافة بعدها)."""
    hs = [T.block_height(t, sz, width - 40, b) + gap for t, sz, c, b, gap in blocks]
    surf = pygame.Surface((width, sum(hs) + 20), pygame.SRCALPHA)
    y = 10
    for (t, sz, c, b, gap), h in zip(blocks, hs):
        T.draw_block(surf, t, (20, y, width - 40, h), sz, c, b)
        y += h
    return surf


class HelpScene(TextScene):
    title = "طريقة اللعب"

    def build(self):
        B = []
        add = lambda t, sz=19, c=ui.TXT, b=False, gap=10: B.append((t, sz, c, b, gap))
        add("أنت مهندس الأجهزة الطبية المناوب بالمستشفى.", 22, ui.ACCENT, True)
        add("كل حالة هي عطل حقيقي ممكن يصير بالمستشفى: جهاز تخطيط قلب، جهاز أوكسجين، جهاز تنفس، أو مضخة تسريب. "
            "الإشارات على الشاشة حيّة ومحاكاة رياضياً، وتتغير من تصلّح العطل.", gap=20)
        add("مراحل كل حالة:", 21, ui.WARN, True)
        add("1. الفحص: استخدم أدوات الفحص حتى تجمع أدلة. كل أداة تاخذ وقت من استقرار المريض (−2).")
        add("2. التشخيص: اختار سبب العطل. التشخيص الغلط ينقص استقرار المريض (−12) وينسجل بتقرير الأخطاء.")
        add("3. الإصلاح: اختار الإجراء الصحيح. الإصلاح الغلط ينقص (−16).")
        add("4. المعلومة الهندسية: بعد كل حالة تتعلم معلومة حقيقية عن الجهاز.", gap=20)
        add("شريط استقرار المريض ينزل مع الوقت. إذا وصل صفر تفشل الحالة وتطلع لك الإجابة الصحيحة حتى تتعلم.", gap=20)
        add("النقاط:", 21, ui.WARN, True)
        add("كل حالة ناجحة = 500 + (5 × نسبة الاستقرار المتبقية) − (100 × عدد الأخطاء). الحالة الفاشلة = 0.", gap=20)
        if self.app.web:
            add("على الموبايل والتابلت:", 21, ui.WARN, True)
            add("اضغط الأزرار بإصبعك، واسحب لفوق وجوه حتى تمرر الصفحات الطويلة. زر «القائمة» فوق يرجعك للقائمة، "
                "وزر «الصوت» يكتم الصوت أو يرجعه. خلي الموبايل بالعرض.", gap=12)
        add("الكيبورد:", 21, ui.WARN, True)
        add("الأرقام 1 - 5 لاختيار الأزرار، P إيقاف مؤقت، M كتم الصوت، F11 ملء الشاشة، Esc رجوع للقائمة.", gap=20)
        add("نصيحة المهندس: دائماً افحص المريض قبل ما تصدّق الشاشة!", 21, ui.OK, True)
        return _compose(B, W - 80)


class LibraryScene(TextScene):
    title = "موسوعة الأجهزة: المعلومات الهندسية"

    def build(self):
        B = []
        for i, c in enumerate(CASES, 1):
            B.append(("%d. %s" % (i, c["device"]), 17, ui.DIM, False, 2))
            B.append((c["fact"][0], 22, ui.ACCENT, True, 4))
            B.append((c["fact"][1], 18, ui.TXT, False, 26))
        return _compose(B, W - 80)


# =====================================================================
class CaseScene(Scene):
    def __init__(self, app, case, index, total):
        super().__init__(app)
        self.case = case
        self.index, self.total = index, total
        self.st = {"fixed": False, "stab": 100.0, "t_case": 0.0}
        self.t = random.uniform(0, 10)       # زمن الإشارة
        self.phase = "investigate"
        self.log = []                         # (نص، لون)
        self.mistakes = []
        self.tools_used = set()
        self.paused = False
        self.alarm_timer = 0.5
        self.done_timer = 0.0
        self.score = 0
        self.prev_beat = 0.0
        self.monitor = Monitor((20, 58, 750, 384), case["channels"])
        self.diag = case["diagnosis"][:]
        self.fixo = case["fix"][:]
        random.shuffle(self.diag)
        random.shuffle(self.fixo)
        self.add_log("وصلت للحالة. ابدأ بالفحص: اختار أداة من الأدوات.", ui.DIM)
        self.build_buttons()

    # ------------------------------------------------------------- منطق
    def add_log(self, msg, color=ui.TXT):
        self.log.insert(0, (msg, color))

    def build_buttons(self):
        self.buttons = []
        x, w = 640, 620
        if self.phase == "investigate":
            y = 482
            for k, (name, clue) in enumerate(self.case["tools"]):
                used = k in self.tools_used
                b = Button((x, y, w, 40), name + ("  ✓" if used else ""), lambda k=k: self.use_tool(k),
                           key=k + 1, enabled=not used, size=17)
                self.buttons.append(b)
                y += 45
            self.buttons.append(Button((x, y, w, 42), "عرفت السبب! انتقل للتشخيص", self.to_diagnose,
                                       key=5, style="primary", size=18))
        elif self.phase in ("diagnose", "fix"):
            opts = self.diag if self.phase == "diagnose" else self.fixo
            y = 486
            for k, o in enumerate(opts):
                b = Button((x, y, w, 52), o["text"], lambda k=k: self.choose(k), key=k + 1, size=16,
                           enabled=not o.get("_tried"))
                self.buttons.append(b)
                y += 57
        elif self.phase in ("done_ok", "done_fail"):
            last = self.index + 1 >= self.total
            self.buttons.append(Button((806, 290, 438, 54), "شوف التقرير النهائي" if last else "الحالة التالية  (Enter)",
                                       self.next_case, key=None, style="primary" if self.phase == "done_ok" else "normal", size=20))

    def use_tool(self, k):
        if k in self.tools_used:
            return
        self.tools_used.add(k)
        name, clue = self.case["tools"][k]
        self.st["stab"] -= PEN_TOOL
        self.add_log("● " + name + ": " + clue, ui.ACCENT)
        self.build_buttons()

    def to_diagnose(self):
        if not self.tools_used:
            self.add_log("تلميح: المهندس الشاطر يفحص قبل ما يشخّص. بس إذا واثق، اختار.", ui.WARN)
        self.phase = "diagnose"
        self.build_buttons()

    def choose(self, k):
        opts = self.diag if self.phase == "diagnose" else self.fixo
        o = opts[k]
        if o["ok"]:
            self.app.sound.play("ok")
            if self.phase == "diagnose":
                self.add_log("✓ تشخيص صحيح: " + o["text"], ui.OK)
                self.phase = "fix"
            else:
                self.add_log("✓ تم الإصلاح: " + o["text"], ui.OK)
                self.finish(True)
            self.build_buttons()
            return
        # اختيار خاطئ
        self.app.sound.play("bad")
        o["_tried"] = True
        pen = PEN_DIAG if self.phase == "diagnose" else PEN_FIX
        self.st["stab"] -= pen
        correct = next(x["text"] for x in opts if x["ok"])
        self.mistakes.append({"phase": "التشخيص" if self.phase == "diagnose" else "الإصلاح",
                              "chosen": o["text"], "why": o["why"], "correct": correct})
        self.add_log("✗ غلط (−%d): %s" % (pen, o["why"]), ui.BAD)
        self.build_buttons()
        for b in self.buttons:
            if b.label == o["text"]:
                b.flash = 1.0

    def finish(self, ok):
        self.st["fixed"] = ok
        self.phase = "done_ok" if ok else "done_fail"
        if ok:
            self.score = max(100, int(500 + 5 * max(0, self.st["stab"]) - 100 * len(self.mistakes)))
        else:
            self.score = 0
            self.app.sound.play("bad")
        self.app.record({
            "case": self.case, "ok": ok, "score": self.score, "stab": max(0, self.st["stab"]),
            "time": self.st["t_case"], "mistakes": self.mistakes, "tools": len(self.tools_used),
        })
        self.build_buttons()

    def next_case(self):
        self.app.next_case()

    # ------------------------------------------------------------- تحديث
    def handle(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_p and self.phase in ("investigate", "diagnose", "fix"):
            self.paused = not self.paused
            return True
        if self.paused:
            return False
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_SPACE) and self.phase.startswith("done"):
            self.next_case()
            return True
        return super().handle(ev)

    def update(self, dt):
        super().update(dt)
        if self.paused:
            return
        self.t += dt
        active = self.phase in ("investigate", "diagnose", "fix")
        if active:
            self.st["t_case"] += dt
            self.st["stab"] -= 100.0 / self.case["time"] * dt
            if self.st["stab"] <= 0:
                self.st["stab"] = 0
                self.add_log("✗ المريض تضرر! انتهى الوقت.", ui.BAD)
                self.finish(False)
            self.alarm_timer -= dt
            if self.alarm_timer <= 0:
                self.app.sound.play("alarm")
                self.alarm_timer = 4.0 if self.st["stab"] > 35 else 2.0
        self.monitor.update(dt, self.t, self.st)
        # صوت النبض
        hr = BEAT_HR.get(self.case["id"])
        if self.case["id"] == "vf" and self.st["fixed"]:
            hr = 95
        if hr:
            ph = r_peak_phase(self.t, hr)
            if ph < self.prev_beat:
                self.app.sound.play("beat")
            self.prev_beat = ph

    # ------------------------------------------------------------- رسم
    def draw(self, s):
        s.fill(ui.BG)
        c, st = self.case, self.st
        # الشريط العلوي
        T.draw(s, "الحالة %d من %d" % (self.index + 1, self.total), (W - 20, 12), 20, ui.TXT, True, "right")
        T.draw(s, c["device"], (W - 190, 14), 18, ui.ACCENT, False, "right")
        T.draw(s, "النقاط: %d" % self.app.total_score(), (20, 12), 20, ui.WARN, True, "left")
        T.draw(s, "M صوت  |  P إيقاف  |  Esc القائمة", (190, 16), 14, ui.DIM, False, "left")

        # شاشة المراقبة
        self.monitor.draw(s, c["numerics"](self.t, st))

        # لوحة الحالة (يمين)
        r = pygame.Rect(790, 58, 470, 384)
        panel(s, r)
        T.draw(s, c["title"], (r.right - 16, r.top + 10), 25, ui.TXT, True, "right")
        y = r.top + 56
        y += T.draw_block(s, c["story"], (r.left + 16, y, r.width - 32, 200), 17, ui.TXT)
        y += 8
        if not st["fixed"]:
            k = ui.pulse(self.t, 1.2) if self.phase not in ("done_fail",) else 1
            col = tuple(int(a * (0.55 + 0.45 * k)) for a in (210, 40, 40))
            ar = pygame.Rect(r.left + 16, y, r.width - 32, 40)
            pygame.draw.rect(s, col, ar, border_radius=8)
            T.draw(s, "⚠ " + c["alarm"], ar.center, 18, (255, 255, 255), True, "center", "middle")
        else:
            ar = pygame.Rect(r.left + 16, y, r.width - 32, 40)
            pygame.draw.rect(s, (25, 110, 60), ar, border_radius=8)
            T.draw(s, "✓ الجهاز رجع يشتغل طبيعي والمريض مستقر", ar.center, 18, (255, 255, 255), True, "center", "middle")
        if self.phase.startswith("done"):
            self.draw_buttons(s)
        else:
            T.draw(s, "الوقت: %d ثانية   |   أدوات الفحص: %d من %d" % (st["t_case"], len(self.tools_used), len(c["tools"])),
                   (r.right - 16, r.bottom - 130), 16, ui.DIM, False, "right")
        ui.bar(s, (r.left + 16, r.bottom - 92, r.width - 32, 30), st["stab"] / 100.0,
               "استقرار المريض: %d%%" % max(0, st["stab"]))
        hint = {"investigate": "المرحلة 1: الفحص — اجمع أدلة",
                "diagnose": "المرحلة 2: شنو سبب المشكلة؟",
                "fix": "المرحلة 3: شلون تصلّحها؟",
                "done_ok": "أحسنت! +%d نقطة" % self.score,
                "done_fail": "فشلت الحالة — تعلّم من الحل الصحيح"}[self.phase]
        hc = ui.OK if self.phase == "done_ok" else (ui.BAD if self.phase == "done_fail" else ui.WARN)
        T.draw(s, hint, (r.right - 16, r.bottom - 50), 20, hc, True, "right")
        T.draw(s, "أخطاء: %d" % len(self.mistakes), (r.left + 16, r.bottom - 48), 17, ui.BAD if self.mistakes else ui.DIM, True, "left")

        if self.phase.startswith("done"):
            self.draw_fact(s)
        else:
            self.draw_log(s)
            self.draw_buttons(s)

        if self.paused:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 170))
            s.blit(ov, (0, 0))
            T.draw(s, "إيقاف مؤقت — اضغط P للمتابعة", (W // 2, H // 2 - 20), 34, ui.TXT, True, "center")

    def draw_log(self, s):
        r = pygame.Rect(20, 455, 605, 255)
        panel(s, r, ui.PANEL)
        T.draw(s, "سجل الفحص", (r.right - 14, r.top + 6), 18, ui.DIM, True, "right")
        s.set_clip(r.inflate(-6, -6))
        y = r.top + 38
        for msg, col in self.log:
            h = T.draw_block(s, msg, (r.left + 14, y, r.width - 28, 400), 16, col)
            y += h + 6
            if y > r.bottom:
                break
        s.set_clip(None)

    def draw_fact(self, s):
        r = pygame.Rect(20, 455, W - 40, 255)
        ok = self.phase == "done_ok"
        panel(s, r, ui.PANEL2, ui.OK if ok else ui.BAD)
        x_right = r.right - 20
        y = r.top + 10
        if not ok:
            d = next(o["text"] for o in self.case["diagnosis"] if o["ok"])
            f = next(o["text"] for o in self.case["fix"] if o["ok"])
            T.draw(s, "التشخيص الصحيح: " + d, (x_right, y), 17, ui.OK, True, "right")
            y += 26
            T.draw(s, "الإصلاح الصحيح: " + f, (x_right, y), 17, ui.OK, True, "right")
            y += 32
        T.draw(s, "معلومة هندسية: " + self.case["fact"][0], (x_right, y), 22, ui.ACCENT, True, "right")
        y += 36
        T.draw_block(s, self.case["fact"][1], (r.left + 20, y, r.width - 40, 200), 17, ui.TXT)


# =====================================================================
class ReportScene(Scene):
    def __init__(self, app, results):
        super().__init__(app)
        self.results = results
        self.scroll = 0
        self.total = sum(r["score"] for r in results)
        self.max_total = 1000 * len(results)
        frac = self.total / max(1, self.max_total)
        self.rank = ("خبير طوارئ 🏆" if frac >= 0.8 else "مهندس ماهر" if frac >= 0.6
                     else "مهندس مقيم" if frac >= 0.4 else "مهندس متدرب")
        self.rank = self.rank.replace(" 🏆", "")
        self.path = app.save_report(results, self.total, self.rank)
        app.save_best(self.total)
        self.buttons = [
            Button((40, H - 66, 240, 48), "القائمة الرئيسية", lambda: app.go(MenuScene(app)), style="primary"),
            Button((300, H - 66, 240, 48), "مناوبة جديدة", lambda: app.start_shift(full=len(results) >= len(CASES))),
        ]
        self.content = self.build()

    def build(self):
        B = []
        add = lambda t, sz=18, c=ui.TXT, b=False, gap=6: B.append((t, sz, c, b, gap))
        add("ملخص الحالات", 22, ui.ACCENT, True, 10)
        for i, r in enumerate(self.results, 1):
            c = r["case"]
            status = "نجحت" if r["ok"] else "فشلت"
            add("%d. %s — %s | النقاط: %d | الوقت: %d ثانية | الاستقرار: %d%% | الأخطاء: %d | أدوات الفحص: %d"
                % (i, c["title"], status, r["score"], r["time"], r["stab"], len(r["mistakes"]), r["tools"]),
                17, ui.OK if r["ok"] else ui.BAD)
        add("", gap=10)
        all_m = [(r["case"], m) for r in self.results for m in r["mistakes"]]
        add("تقرير الأخطاء (%d)" % len(all_m), 22, ui.ACCENT, True, 10)
        if not all_m:
            add("ماكو ولا غلطة! شغل مهندس محترف.", 19, ui.OK, True)
        for c, m in all_m:
            add("● %s — مرحلة %s" % (c["title"], m["phase"]), 18, ui.WARN, True, 2)
            add("اخترت: " + m["chosen"], 17, ui.BAD, False, 2)
            add("ليش غلط: " + m["why"], 17, ui.TXT, False, 2)
            add("الصحيح: " + m["correct"], 17, ui.OK, False, 14)
        failed = [r for r in self.results if not r["ok"]]
        if failed:
            add("", gap=6)
            add("راجع هذي المواضيع بالموسوعة:", 20, ui.ACCENT, True, 6)
            for r in failed:
                add("● " + r["case"]["fact"][0], 17)
        return _compose(B, W - 80)

    def handle(self, ev):
        if ev.type == pygame.MOUSEWHEEL:
            self.scroll -= ev.y * 40
        elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_DOWN:
            self.scroll += 60
        elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_UP:
            self.scroll -= 60
        self.scroll = max(0, min(self.scroll, max(0, self.content.get_height() - (H - 260))))
        return super().handle(ev)

    def draw(self, s):
        s.fill(ui.BG)
        T.draw(s, "نهاية المناوبة — التقرير", (W - 40, 20), 34, ui.TXT, True, "right")
        T.draw(s, "النقاط: %d من %d" % (self.total, self.max_total), (40, 26), 28, ui.WARN, True, "left")
        okn = sum(1 for r in self.results if r["ok"])
        T.draw(s, "الرتبة: %s   |   الحالات الناجحة: %d من %d" % (self.rank, okn, len(self.results)),
               (W - 40, 80), 22, ui.ACCENT, True, "right")
        view = pygame.Rect(40, 130, W - 80, H - 230)
        panel(s, view.inflate(10, 10))
        s.set_clip(view)
        s.blit(self.content, (view.x, view.y - self.scroll))
        s.set_clip(None)
        T.draw(s, "المهندس: " + AUTHOR, (W - 40, H - 80), 15, ui.WARN, True, "right")
        if self.path:
            rel = os.path.relpath(self.path, os.path.dirname(DATA_ROOT) if DATA_ROOT != ROOT else ROOT)
            T.draw(s, "انحفظ التقرير بملف: " + rel.replace(os.sep, "/"), (W - 40, H - 52), 15, ui.DIM, False, "right")
        self.draw_buttons(s)


# =====================================================================
class App:
    def __init__(self, web=False):
        # web: النسخة اللي تشتغل بالمتصفح (موبايل/تابلت/أي جهاز) عن طريق pygbag
        self.web = web or sys.platform == "emscripten"
        pygame.init()
        pygame.display.set_caption("مهندس الطوارئ - Emergency Engineer — " + AUTHOR)
        flags = pygame.SCALED | pygame.RESIZABLE
        try:
            self.screen = pygame.display.set_mode((W, H), 0 if self.web else flags)
        except pygame.error:
            self.screen = pygame.display.set_mode((W, H))
        # أزرار اللمس (للموبايل): بدل Esc و M
        self.touch_btns = [Button((188, 12, 104, 36), "القائمة", lambda: self.go(MenuScene(self)), size=15),
                           Button((300, 12, 92, 36), "الصوت", lambda: self.sound.toggle(), size=15)]
        self.clock = pygame.time.Clock()
        self.sound = Sound()
        self.running = True
        self.results = []
        self.queue = []
        self.qi = 0
        self.scene = MenuScene(self)

    # ------------------------------------------------------------- إدارة
    def mouse(self):
        return pygame.mouse.get_pos()

    def go(self, scene):
        self.scene = scene

    def quit(self):
        self.running = False

    def start_shift(self, full=True):
        if full:
            self.queue = list(CASES)
        else:
            picked = random.sample(range(len(CASES)), 5)
            self.queue = [CASES[i] for i in sorted(picked)]
        # إعادة ضبط الخيارات المجرّبة
        for c in self.queue:
            for o in c["diagnosis"] + c["fix"]:
                o.pop("_tried", None)
        self.results = []
        self.qi = 0
        self.go(CaseScene(self, self.queue[0], 0, len(self.queue)))

    def record(self, result):
        self.results.append(result)

    def total_score(self):
        return sum(r["score"] for r in self.results)

    def next_case(self):
        self.qi += 1
        if self.qi >= len(self.queue):
            self.go(ReportScene(self, self.results))
        else:
            self.go(CaseScene(self, self.queue[self.qi], self.qi, len(self.queue)))

    # ------------------------------------------------------------- حفظ
    def best_score(self):
        try:
            with open(os.path.join(SAVE_DIR, "best.json"), encoding="utf-8") as f:
                return json.load(f).get("best", 0)
        except Exception:
            return 0

    def save_best(self, score):
        try:
            if score > self.best_score():
                os.makedirs(SAVE_DIR, exist_ok=True)
                with open(os.path.join(SAVE_DIR, "best.json"), "w", encoding="utf-8") as f:
                    json.dump({"best": score}, f)
        except Exception:
            pass

    def save_report(self, results, total, rank):
        try:
            os.makedirs(REPORT_DIR, exist_ok=True)
            now = datetime.datetime.now()
            path = os.path.join(REPORT_DIR, "report_%s.txt" % now.strftime("%Y-%m-%d_%H-%M-%S"))
            L = ["تقرير مناوبة — مهندس الطوارئ", "تصميم وبرمجة اللعبة: " + AUTHOR, "التاريخ: " + now.strftime("%Y-%m-%d %H:%M"),
                 "المجموع: %d من %d — الرتبة: %s" % (total, 1000 * len(results), rank), ""]
            for i, r in enumerate(results, 1):
                c = r["case"]
                L.append("%d) %s [%s] — %s — نقاط %d — وقت %d ث — أخطاء %d" % (
                    i, c["title"], c["device"], "نجاح" if r["ok"] else "فشل", r["score"], r["time"], len(r["mistakes"])))
                for m in r["mistakes"]:
                    L.append("    ✗ (%s) اخترت: %s" % (m["phase"], m["chosen"]))
                    L.append("      السبب: " + m["why"])
                    L.append("      الصحيح: " + m["correct"])
                L.append("    المعلومة: %s — %s" % c["fact"])
                L.append("")
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(L))
            return path
        except Exception:
            return None

    # ------------------------------------------------------------- الحلقة
    def handle_global(self, ev):
        if ev.type == pygame.QUIT:
            self.running = False
            return True
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_m:
                self.sound.toggle()
                return True
            if ev.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
                return True
            if ev.key == pygame.K_ESCAPE:
                if isinstance(self.scene, MenuScene):
                    self.running = False
                else:
                    self.go(MenuScene(self))
                return True
        return False

    def step(self, dt, events):
        for ev in events:
            if self.handle_global(ev):
                continue
            if self.web:
                if isinstance(self.scene, CaseScene) and ev.type == pygame.MOUSEBUTTONDOWN:
                    if any(b.handle(ev) for b in self.touch_btns):
                        continue
                # سحب بالإصبع للتمرير (الموسوعة، طريقة اللعب، التقرير)
                if ev.type == pygame.MOUSEMOTION and ev.buttons[0] and hasattr(self.scene, "scroll"):
                    self.scene.scroll -= ev.rel[1]
            self.scene.handle(ev)
        self.scene.update(dt)
        self.scene.draw(self.screen)
        if self.web and isinstance(self.scene, CaseScene):
            pygame.draw.rect(self.screen, ui.BG, (180, 8, 220, 44))
            for b in self.touch_btns:
                b.update(dt, self.mouse())
                b.draw(self.screen)
        if self.sound.muted:
            T.draw(self.screen, "الصوت مكتوم (M)", (W // 2, H - 26), 14, ui.DIM, False, "center")

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            self.step(dt, pygame.event.get())
            pygame.display.flip()
        pygame.quit()
