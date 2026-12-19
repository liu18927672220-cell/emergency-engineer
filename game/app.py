"""
محرك اللعبة: الشاشات (القائمة، أمر العمل، التقرير، الموسوعة، التعليمات).

كل جهاز يمر بمراحل (آلة حالات State Machine):
  الفحص الظاهري ← القياس بالمحلل والحكم على كل نقطة ← المعايرة أو الإصلاح ← قرار الملصق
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
from .ui import Button, panel
from .cases import CASES, VERDICTS, WHY_NONE, WHY_RED, WHY_GREEN
from .sound import Sound

W, H = 1280, 720
AUTHOR = "عبدالله خماس Nix"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = (os.path.join(os.path.dirname(sys.executable), "CalibrationWorkshop_files")
             if getattr(sys, "frozen", False) else ROOT)
SAVE_DIR = os.path.join(DATA_ROOT, "saves")
REPORT_DIR = os.path.join(DATA_ROOT, "reports")

# خصم من "وقت أمر العمل" لكل خطوة أو غلطة
PEN_INSPECT, PEN_JUDGE, PEN_CAL, PEN_REPAIR, PEN_VERDICT = 2.0, 10.0, 8.0, 15.0, 15.0


# =====================================================================
# حسابات القياس (منفصلة عن الرسم حتى نقدر نفحصها لوحدها)
def fmt(v, dec):
    s = ("%." + str(dec) + "f") % v
    return s[1:] if s.startswith("-") and float(s) == 0 else s      # بدون "-0"


def sg(x):
    """رقم بإشارته (+5 أو -2) بدون "-0"."""
    return "%+g" % (round(x, 6) + 0.0)


def allowed(case, p):
    """أكبر فرق مسموح لنقطة دقة: أكبر قيمة من (ثابت، نسبة%)."""
    a, pct = case["tol"]
    return max(a, abs(p["ref"]) * pct / 100.0)


def true_reading(case, p, st):
    """قراءة الجهاز الحقيقية (بدون ضوضاء) حسب حالة الجهاز: قبل/بعد الإصلاح، وضبط الصفر والمدى."""
    if "lim" in p:
        return p["after"] if st["repaired"] else p["val"]
    if st["repaired"]:
        if "after" in p:
            return p["after"]
        if "after_err" in case:
            g, o = case["after_err"]
            return p["ref"] * (1 + g / 100.0) + o
    if "dev" in p:
        base = p["dev"]
    else:
        g, o = case.get("err", (0.0, 0.0))
        base = p["ref"] * (1 + g / 100.0) + o
    # ضبط المعايرة: المدى (Span) يغيّر الميل، والصفر (Zero) يزيح الخط كله
    return base + p["ref"] * st["span"] / 100.0 + st["zero"]


def point_ok(case, p, v):
    if "lim" in p:
        return v <= p["lim"] + 1e-9
    return abs(v - p["ref"]) <= allowed(case, p) + 1e-9


def all_ok(case, st):
    return all(point_ok(case, p, true_reading(case, p, st)) for p in case["points"])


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
            ("يوم عمل كامل (%d أجهزة)" % len(CASES), lambda: app.start_day(full=True), "primary"),
            ("يوم سريع (5 أجهزة عشوائية)", lambda: app.start_day(full=False), "normal"),
            ("موسوعة المعايرة", lambda: app.go(LibraryScene(app)), "normal"),
            ("طريقة اللعب", lambda: app.go(HelpScene(app)), "normal"),
            ("خروج", app.quit, "danger"),
        ]
        for label, act, style in items:
            self.buttons.append(Button((cx - bw // 2, y, bw, bh), label, act, style=style, size=20))
            y += bh + 12

    def update(self, dt):
        super().update(dt)
        self.t += dt

    def draw(self, s):
        s.fill(ui.BG)
        # بالخلفية: منحنى معايرة يتعدل لحاله نحو الخط المثالي (القراءة = المرجع)
        k = 0.35 * math.cos(self.t * 0.6) * math.exp(-0.08 * (self.t % 25))
        base = 238
        pygame.draw.line(s, (25, 60, 45), (60, base + 22), (W - 60, base - 22), 1)
        pts = [(x, base + 22 - (x - 60) * 44 / (W - 120) - k * (x - W // 2) * 0.06) for x in range(60, W - 59, 20)]
        pygame.draw.lines(s, (30, 90, 120), False, pts, 2)
        for x, y in pts[::6]:
            pygame.draw.circle(s, (40, 130, 170), (int(x), int(y)), 4)
        T.draw(s, "ورشة المعايرة", (W // 2, 70), 64, ui.TXT, True, "center")
        T.draw(s, "Calibration Workshop", (W // 2, 178), 22, ui.ACCENT, True, "center")
        T.draw(s, "قسم هندسة تقنيات الأجهزة الطبية — جامعة دجلة — بغداد", (W // 2, 24), 17, ui.DIM, False, "center")
        T.draw(s, "لعبة محاكاة للصيانة الوقائية: افحص الجهاز بالمحلل، عايره، وقرر إذا يرجع للمريض", (W // 2, 285), 20,
               ui.DIM, False, "center")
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
            T.draw(s, "مرّر بعجلة الماوس أو الأسهم للمزيد", (W - 40, H - 62), 16, ui.DIM, False, "right")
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
        add("أنت مهندس الأجهزة الطبية بورشة الصيانة بالمستشفى.", 22, ui.ACCENT, True)
        add("كل يوم توصلك أجهزة للفحص الدوري أو بشكوى من القسم. شغلك تفحصها بأجهزة الفحص المرجعية (المحللات)، "
            "وتقرر: الجهاز سليم؟ يحتاج معايرة؟ يحتاج تصليح؟ أو لازم يطلع من الخدمة؟", gap=20)
        add("مراحل كل جهاز:", 21, ui.WARN, True)
        add("1. الفحص الظاهري: افحص السلك والقطع والسجل. كل فحص ياخذ وقت (−2).")
        add("2. القياس بالمحلل: لكل نقطة شوف قراءة الجهاز والمرجع، واحسب الفرق، وقرر: ضمن السماحية لو خارجها؟ "
            "الحكم الغلط (−10).")
        add("3. المعايرة: إذا الخطأ خطأ معايرة، ادخل لقائمة الخدمة واضبط الصفر (Zero) والمدى (Span) لحد ما كل النقاط تصير خضرة. "
            "الرسم البياني يبين الخطأ بكل نقطة: الصفر يرفع وينزل الخط، والمدى يغير ميله. حفظ معايرة غلط (−8).")
        add("   أو الإصلاح: إذا السبب قطعة أو إعداد، اختار الإجراء الصحيح. الإجراء الغلط (−15).")
        add("4. الملصق: أخضر (صالح) لو أحمر (خارج الخدمة). القرار الغلط (−15).", gap=20)
        add("انتبه: مو كل جهاز بيه عطل! أحياناً الجهاز سليم والمشكلة بطريقة الاستخدام.", 19, ui.OK, True, 20)
        add("النقاط:", 21, ui.WARN, True)
        add("كل جهاز ناجح = 500 + (5 × نسبة الوقت المتبقي) − (100 × عدد الأخطاء). إذا خلص الوقت يفشل أمر العمل.", gap=20)
        add("الكيبورد:", 21, ui.WARN, True)
        add("الأرقام 1 - 5 لاختيار الأزرار. بالمعايرة: الأسهم ← → للصفر، و ↑ ↓ للمدى، و Enter للحفظ. "
            "P إيقاف مؤقت، M كتم الصوت، F11 ملء الشاشة، Esc رجوع للقائمة.", gap=20)
        add("نصيحة المهندس: لا تصدّق شاشة الجهاز، صدّق الجهاز المرجعي المعاير.", 21, ui.OK, True)
        return _compose(B, W - 80)


class LibraryScene(TextScene):
    title = "موسوعة المعايرة: المعلومات الهندسية"

    def build(self):
        B = []
        for i, c in enumerate(CASES, 1):
            B.append(("%d. %s" % (i, c["device"]), 17, ui.DIM, False, 2))
            B.append((c["fact"][0], 22, ui.ACCENT, True, 4))
            B.append((c["fact"][1], 18, ui.TXT, False, 26))
        return _compose(B, W - 80)


# =====================================================================
class CaseScene(Scene):
    TABLE = pygame.Rect(20, 58, 750, 384)
    INFO = pygame.Rect(790, 58, 470, 384)
    ROW0, ROW_H = 96, 46

    def __init__(self, app, case, index, total):
        super().__init__(app)
        self.case = case
        self.index, self.total = index, total
        self.wo = "WO-%d-%03d" % (datetime.date.today().year, 100 + index * 7 + len(case["id"]))
        self.st = {"zero": 0.0, "span": 0.0, "repaired": False, "left": 100.0, "t_case": 0.0}
        self.t = 0.0
        self.phase = "inspect"
        self.log = []
        self.mistakes = []
        self.inspected = set()
        self.marks = {}                      # رقم النقطة → حكم اللاعب ("in" / "out")
        self.jit = [0.0] * len(case["points"])
        self.jit_timer = 0.0
        self.paused = False
        self.score = 0
        self.sticker = None
        self.repair = [dict(o) for o in case.get("repair", [])]
        random.shuffle(self.repair)
        self.verdicts = list(VERDICTS)
        self.tried_v = set()
        self.add_log("وصل الجهاز للورشة. ابدأ بالفحص الظاهري قبل ما تشبك المحلل.", ui.DIM)
        self.build_buttons()

    # ------------------------------------------------------------- منطق
    def add_log(self, msg, color=ui.TXT):
        self.log.insert(0, (msg, color))

    def reading(self, k):
        p = self.case["points"][k]
        return true_reading(self.case, p, self.st) + self.jit[k]

    def build_buttons(self):
        self.buttons = []
        x, w = 640, 620
        c = self.case
        if self.phase == "inspect":
            y = 482
            for k, (name, finding, issue) in enumerate(c["inspect"]):
                used = k in self.inspected
                self.buttons.append(Button((x, y, w, 44), name + ("  ✓" if used else ""), lambda k=k: self.inspect(k),
                                           key=k + 1, enabled=not used, size=17))
                y += 50
            self.buttons.append(Button((x, y + 8, w, 48), "شبّك المحلل وابدأ القياس", self.to_measure,
                                       key=len(c["inspect"]) + 1, style="primary", size=18))
        elif self.phase == "measure":
            r = self.TABLE
            for k in range(len(c["points"])):
                if k in self.marks:
                    continue
                y = r.top + self.ROW0 + k * self.ROW_H + 5
                self.buttons.append(Button((r.left + 14, y, 96, 34), "خارج ✗", lambda k=k: self.judge(k, "out"),
                                           style="danger", size=15))
                self.buttons.append(Button((r.left + 116, y, 96, 34), "ضمن ✓", lambda k=k: self.judge(k, "in"),
                                           style="ok", size=15))
        elif self.phase == "calibrate":
            y = 476
            if "z" in c["knobs"]:
                self._knob_buttons(y, "zero")
                y += 64
            if "s" in c["knobs"]:
                self._knob_buttons(y, "span")
                y += 64
            self.buttons.append(Button((x, 650, w, 50), "احفظ المعايرة  (Enter)", self.save_cal, style="primary", size=19))
        elif self.phase == "repair":
            y = 486
            for k, o in enumerate(self.repair):
                self.buttons.append(Button((x, y, w, 52), o["text"], lambda k=k: self.choose_repair(k), key=k + 1,
                                           size=16, enabled=not o.get("_tried")))
                y += 57
        elif self.phase == "verdict":
            y = 500
            for k, (code, label) in enumerate(self.verdicts):
                style = {"green": "ok", "red": "danger"}.get(code, "normal")
                self.buttons.append(Button((x, y, w, 56), label, lambda k=k: self.choose_verdict(k), key=k + 1,
                                           size=17, style=style if k not in self.tried_v else "normal",
                                           enabled=k not in self.tried_v))
                y += 64
        elif self.phase in ("done_ok", "done_fail"):
            last = self.index + 1 >= self.total
            r = self.INFO
            self.buttons.append(Button((r.left + 16, r.top + 236, r.width - 32, 50),
                                       "شوف التقرير النهائي" if last else "الجهاز التالي  (Enter)", self.app.next_case,
                                       style="primary" if self.phase == "done_ok" else "normal", size=20))

    def _knob_buttons(self, y, which):
        c = self.case
        step = c["zstep"] if which == "zero" else c["sstep"]
        xs = 640
        for i, (lab, d) in enumerate((("−−", -5), ("−", -1), ("+", 1), ("++", 5))):
            self.buttons.append(Button((xs + i * 74, y + 14, 66, 40), lab,
                                       lambda d=d, which=which: self.adjust(which, d * step), size=20))

    def adjust(self, which, d):
        self.st[which] = round(self.st[which] + d, 6)

    def inspect(self, k):
        if k in self.inspected:
            return
        self.inspected.add(k)
        name, finding, issue = self.case["inspect"][k]
        self.st["left"] -= PEN_INSPECT
        self.add_log("● " + name + ": " + finding, ui.WARN if issue else ui.ACCENT)
        self.build_buttons()

    def to_measure(self):
        if not self.inspected:
            self.add_log("تلميح: الفحص الظاهري يكشف أسباب كثيرة قبل القياس. بس إذا مستعجل، كمل.", ui.WARN)
        self.phase = "measure"
        self.add_log("المحلل مشبوك. لكل نقطة احسب الفرق بين قراءة الجهاز والمرجع، وقرر: ضمن لو خارج السماحية؟", ui.DIM)
        self.build_buttons()

    def explain(self, p, v):
        c = self.case
        d = p.get("dec", c["dec"])
        if "lim" in p:
            return "القراءة %s %s الحد الأعلى %s" % (fmt(v, d), "أكبر من" if v > p["lim"] else "ما تتجاوز", fmt(p["lim"], d))
        diff = abs(v - p["ref"])
        return "الفرق |%s − %s| = %s، والمسموح ±%s" % (fmt(v, d), fmt(p["ref"], d), fmt(diff, d), fmt(allowed(c, p), d))

    def judge(self, k, mark):
        c = self.case
        p = c["points"][k]
        v = true_reading(c, p, self.st)
        ok = point_ok(c, p, v)
        right = "in" if ok else "out"
        self.marks[k] = right
        if mark == right:
            self.app.sound.play("ok")
            self.add_log("✓ %s: %s" % (p["label"], "ضمن السماحية" if ok else "خارج السماحية"), ui.OK)
        else:
            self.app.sound.play("bad")
            self.st["left"] -= PEN_JUDGE
            why = self.explain(p, v)
            self.mistakes.append({"phase": "القياس", "chosen": "%s: %s" % (p["label"], "ضمن" if mark == "in" else "خارج"),
                                  "why": why, "correct": "ضمن السماحية" if ok else "خارج السماحية"})
            self.add_log("✗ غلط (−%d) %s: %s" % (PEN_JUDGE, p["label"], why), ui.BAD)
        if len(self.marks) == len(c["points"]):
            self.after_measure()
        self.build_buttons()

    def after_measure(self):
        mode = self.case["mode"]
        if mode == "calibrate":
            self.phase = "calibrate"
            self.add_log("خطأ معايرة. ادخل لقائمة الخدمة: اضبط الصفر (Zero) أول، وبعدين المدى (Span)، "
                         "لحد ما كل النقاط تصير خضرة.", ui.WARN)
        elif mode == "repair":
            self.phase = "repair"
            self.add_log("لازم تعرف شنو السبب وتختار الإجراء الصحيح. ارجع لنتائج الفحص الظاهري.", ui.WARN)
        else:
            self.phase = "verdict"
            self.add_log("خلص القياس. هسه قرر شنو الملصق اللي ينحط على الجهاز.", ui.WARN)

    def save_cal(self):
        if all_ok(self.case, self.st):
            self.app.sound.play("ok")
            self.add_log("✓ انحفظت المعايرة (الصفر %s، المدى %s%%). كل النقاط ضمن السماحية." %
                         (sg(self.st["zero"]), sg(self.st["span"])), ui.OK)
            self.phase = "verdict"
        else:
            self.app.sound.play("bad")
            self.st["left"] -= PEN_CAL
            bad = [p["label"] for p in self.case["points"] if not point_ok(self.case, p, true_reading(self.case, p, self.st))]
            self.mistakes.append({"phase": "المعايرة", "chosen": "حفظ المعايرة والنقاط بعدها خارج السماحية",
                                  "why": "النقاط الحمرة: " + "، ".join(bad),
                                  "correct": "اضبط الصفر على النقطة الواطية والمدى على النقطة العالية لحد ما كلها تخضر"})
            self.add_log("✗ (−%d) ما تنحفظ: بعد في نقاط خارج السماحية: %s" % (PEN_CAL, "، ".join(bad)), ui.BAD)
        self.build_buttons()

    def choose_repair(self, k):
        o = self.repair[k]
        if o["ok"]:
            self.app.sound.play("ok")
            self.st["repaired"] = True
            self.add_log("✓ " + o["text"], ui.OK)
            okn = sum(1 for p in self.case["points"] if point_ok(self.case, p, true_reading(self.case, p, self.st)))
            n = len(self.case["points"])
            self.add_log("أعدت القياس: %d من %d نقاط ضمن السماحية." % (okn, n), ui.OK if okn == n else ui.WARN)
            self.phase = "verdict"
        else:
            self.app.sound.play("bad")
            o["_tried"] = True
            self.st["left"] -= PEN_REPAIR
            correct = next(x["text"] for x in self.repair if x["ok"])
            self.mistakes.append({"phase": "الإصلاح", "chosen": o["text"], "why": o["why"], "correct": correct})
            self.add_log("✗ غلط (−%d): %s" % (PEN_REPAIR, o["why"]), ui.BAD)
        self.build_buttons()

    def choose_verdict(self, k):
        c = self.case
        code, label = self.verdicts[k]
        right = c.get("verdict", "green")
        if code == right:
            self.sticker = code
            self.add_log("✓ " + label, ui.OK)
            self.finish(True)
            return
        self.app.sound.play("bad")
        self.tried_v.add(k)
        self.st["left"] -= PEN_VERDICT
        why = WHY_NONE if code == "none" else (c.get("why_red", WHY_RED) if code == "red" else c.get("why_green", WHY_GREEN))
        self.mistakes.append({"phase": "الملصق", "chosen": label, "why": why,
                              "correct": next(l for cd, l in self.verdicts if cd == right)})
        self.add_log("✗ غلط (−%d): %s" % (PEN_VERDICT, why), ui.BAD)
        self.build_buttons()

    def finish(self, ok):
        self.phase = "done_ok" if ok else "done_fail"
        if ok:
            self.app.sound.play("ok")
            self.score = max(100, int(500 + 5 * max(0, self.st["left"]) - 100 * len(self.mistakes)))
        else:
            self.score = 0
            self.app.sound.play("bad")
        readings = [(p, true_reading(self.case, p, self.st)) for p in self.case["points"]]
        self.app.record({
            "case": self.case, "ok": ok, "score": self.score, "left": max(0, self.st["left"]),
            "time": self.st["t_case"], "mistakes": self.mistakes, "inspected": len(self.inspected),
            "sticker": self.sticker, "readings": readings, "wo": self.wo,
            "zero": self.st["zero"], "span": self.st["span"],
        })
        self.build_buttons()

    # ------------------------------------------------------------- تحديث
    def handle(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_p and not self.phase.startswith("done"):
            self.paused = not self.paused
            return True
        if self.paused:
            return False
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_RETURN, pygame.K_SPACE) and self.phase.startswith("done"):
                self.app.next_case()
                return True
            if self.phase == "calibrate":
                c = self.case
                if ev.key in (pygame.K_LEFT, pygame.K_RIGHT) and "z" in c["knobs"]:
                    self.adjust("zero", c["zstep"] * (1 if ev.key == pygame.K_RIGHT else -1))
                    return True
                if ev.key in (pygame.K_UP, pygame.K_DOWN) and "s" in c["knobs"]:
                    self.adjust("span", c["sstep"] * (1 if ev.key == pygame.K_UP else -1))
                    return True
                if ev.key == pygame.K_RETURN:
                    self.save_cal()
                    return True
        return super().handle(ev)

    def update(self, dt):
        super().update(dt)
        if self.paused:
            return
        self.t += dt
        # ضوضاء القياس: القراءة "ترجف" شوية مثل الجهاز الحقيقي
        self.jit_timer -= dt
        if self.jit_timer <= 0:
            self.jit_timer = 0.35
            for k, p in enumerate(self.case["points"]):
                n = 0.01 * p["lim"] if "lim" in p else self.case["noise"]
                self.jit[k] = random.uniform(-n, n)
        if not self.phase.startswith("done"):
            self.st["t_case"] += dt
            self.st["left"] -= 100.0 / self.case["time"] * dt
            if self.st["left"] <= 0:
                self.st["left"] = 0
                self.add_log("✗ خلص وقت أمر العمل! القسم ينتظر الجهاز.", ui.BAD)
                self.finish(False)

    # ------------------------------------------------------------- رسم
    def draw(self, s):
        s.fill(ui.BG)
        c, st = self.case, self.st
        T.draw(s, "الجهاز %d من %d" % (self.index + 1, self.total), (W - 20, 12), 20, ui.TXT, True, "right")
        T.draw(s, c["device"], (W - 175, 14), 18, ui.ACCENT, False, "right")
        T.draw(s, "النقاط: %d" % self.app.total_score(), (20, 12), 20, ui.WARN, True, "left")
        T.draw(s, "M صوت  |  P إيقاف  |  Esc القائمة", (190, 16), 14, ui.DIM, False, "left")

        self.draw_table(s)
        self.draw_info(s)
        if self.phase.startswith("done"):
            self.draw_fact(s)
        else:
            self.draw_log(s)
            if self.phase == "measure":
                self.draw_measure_help(s)
            elif self.phase == "calibrate":
                self.draw_knobs(s)
            elif self.phase == "verdict":
                T.draw(s, "شنو الملصق اللي تحطه على الجهاز؟", (W - 20, 462), 20, ui.WARN, True, "right")
            self.draw_buttons(s)
        if self.phase.startswith("done"):
            self.draw_buttons(s)

        if self.paused:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 170))
            s.blit(ov, (0, 0))
            T.draw(s, "إيقاف مؤقت — اضغط P للمتابعة", (W // 2, H // 2 - 20), 34, ui.TXT, True, "center")

    def show_status(self, k):
        return self.phase not in ("inspect", "measure") or k in self.marks

    def draw_table(self, s):
        c, r = self.case, self.TABLE
        pygame.draw.rect(s, (6, 12, 16), r, border_radius=10)
        pygame.draw.rect(s, ui.BORDER, r, 1, border_radius=10)
        T.draw(s, "جهاز الفحص: " + c["analyzer"], (r.right - 16, r.top + 10), 19, ui.ACCENT, True, "right")
        T.draw(s, c["tol_text"], (r.right - 16, r.top + 40), 15, ui.WARN, False, "right")
        if self.phase == "inspect":
            T.draw(s, "المحلل مو مشبوك بعد", r.center, 26, ui.DIM, True, "center", "middle")
            T.draw(s, "خلص الفحص الظاهري أول، وبعدين اضغط «شبّك المحلل»", (r.centerx, r.centery + 34), 16, ui.DIM,
                   False, "center")
            return
        is_lim = "lim" in c["points"][0]
        cols = {"label": r.right - 16, "ref": r.right - 270, "read": r.right - 400, "diff": r.right - 520}
        hy = r.top + self.ROW0 - 26
        T.draw(s, "نقطة الفحص", (cols["label"], hy), 15, ui.DIM, True, "right")
        T.draw(s, "الحد الأعلى" if is_lim else "المرجع", (cols["ref"], hy), 15, ui.DIM, True, "center")
        T.draw(s, "قراءة الجهاز" if not is_lim else "القراءة", (cols["read"], hy), 15, ui.DIM, True, "center")
        if not is_lim:
            T.draw(s, "الفرق", (cols["diff"], hy), 15, ui.DIM, True, "center")
        T.draw(s, "الحكم", (r.left + 112, hy), 15, ui.DIM, True, "center")
        pygame.draw.line(s, ui.BORDER, (r.left + 10, hy + 22), (r.right - 10, hy + 22))
        d = c["dec"]
        for k, p in enumerate(c["points"]):
            y = r.top + self.ROW0 + k * self.ROW_H
            mid = y + self.ROW_H // 2 - 1
            v = self.reading(k)
            T.draw(s, p["label"], (cols["label"], mid), 17, ui.TXT, False, "right", "middle")
            d = p.get("dec", c["dec"])
            unit = " " + p.get("unit", c["unit"])
            T.draw(s, fmt(p["lim"] if is_lim else p["ref"], d) + unit, (cols["ref"], mid), 18, ui.TXT,
                   False, "center", "middle")
            shown = self.show_status(k)
            ok = point_ok(c, p, true_reading(c, p, self.st))
            col = (ui.OK if ok else ui.BAD) if shown else (255, 255, 255)
            T.draw(s, fmt(v, d) + unit, (cols["read"], mid), 22, col, True, "center", "middle")
            if not is_lim and self.phase not in ("inspect", "measure"):
                df = fmt(v - p["ref"], d)
                T.draw(s, df if df.startswith("-") else "+" + df, (cols["diff"], mid), 17, col, False, "center", "middle")
            if shown:
                badge = pygame.Rect(r.left + 30, y + 7, 166, 32)
                pygame.draw.rect(s, (20, 80, 50) if ok else (110, 30, 30), badge, border_radius=7)
                T.draw(s, "ضمن السماحية" if ok else "خارج السماحية", badge.center, 15, (255, 255, 255), True,
                       "center", "middle")
            if k:
                pygame.draw.line(s, (22, 32, 40), (r.left + 10, y), (r.right - 10, y))
        if not is_lim and self.phase not in ("measure",):
            self.draw_chart(s)

    def draw_chart(self, s):
        """رسم الخطأ (قراءة − مرجع) مقابل المرجع، مع منطقة السماحية."""
        c, r = self.case, self.TABLE
        n = len(c["points"])
        top = r.top + self.ROW0 + n * self.ROW_H + 14
        box = pygame.Rect(r.left + 60, top, r.width - 90, r.bottom - top - 26)
        if box.height < 60:
            return
        pygame.draw.rect(s, (10, 18, 24), box)
        refs = [p["ref"] for p in c["points"]]
        x0, x1 = min(refs), max(refs)
        if x1 - x0 < 1e-9:
            x1 = x0 + 1
        errs = [true_reading(c, p, self.st) - p["ref"] for p in c["points"]]
        tols = [allowed(c, p) for p in c["points"]]
        ymax = max(max(abs(e) for e in errs), max(tols)) * 1.25

        def P(x, y):
            px = box.left + 20 + (x - x0) / (x1 - x0) * (box.width - 40)
            py = box.centery - y / ymax * (box.height / 2 - 4)
            return int(px), int(py)

        band = [P(x, t) for x, t in zip(refs, tols)] + [P(x, -t) for x, t in reversed(list(zip(refs, tols)))]
        if len(band) >= 3:
            pygame.draw.polygon(s, (18, 52, 36), band)
        pygame.draw.line(s, (60, 110, 80), (box.left, box.centery), (box.right, box.centery), 1)
        pts = [P(x, e) for x, e in zip(refs, errs)]
        if len(pts) > 1:
            pygame.draw.lines(s, ui.ACCENT, False, pts, 2)
        for (x, e, t), pt in zip(zip(refs, errs, tols), pts):
            pygame.draw.circle(s, ui.OK if abs(e) <= t + 1e-9 else ui.BAD, pt, 6)
        T.draw(s, "الخطأ بكل نقطة (المنطقة الخضرة = السماحية)", (box.right, box.bottom + 3), 13, ui.DIM, False, "right")
        T.draw(s, "0", (box.left - 8, box.centery), 13, ui.DIM, False, "right", "middle")

    def draw_info(self, s):
        c, st, r = self.case, self.st, self.INFO
        panel(s, r)
        T.draw(s, c["title"], (r.right - 16, r.top + 10), 25, ui.TXT, True, "right")
        T.draw(s, "أمر عمل " + self.wo, (r.left + 16, r.bottom - 128), 14, ui.DIM, False, "left")
        y = r.top + 56
        if not self.phase.startswith("done"):
            T.draw_block(s, c["story"], (r.left + 16, y, r.width - 32, 200), 17, ui.TXT)
        else:
            sr = pygame.Rect(r.left + 16, y, r.width - 32, 160)
            if self.sticker:
                green = self.sticker == "green"
                pygame.draw.rect(s, (25, 120, 65) if green else (165, 35, 35), sr, border_radius=12)
                pygame.draw.rect(s, (255, 255, 255), sr.inflate(-10, -10), 2, border_radius=9)
                T.draw(s, "صالح للاستخدام" if green else "خارج الخدمة", (sr.centerx, sr.top + 22), 30,
                       (255, 255, 255), True, "center")
                T.draw(s, "PASSED" if green else "OUT OF SERVICE", (sr.centerx, sr.top + 70), 20,
                       (255, 255, 255), True, "center")
                nxt = datetime.date.today() + datetime.timedelta(days=365)
                T.draw(s, ("الفحص الجاي: " + nxt.strftime("%Y-%m")) if green else "لا يستخدم لحين الإصلاح",
                       (sr.centerx, sr.top + 108), 16, (255, 255, 255), False, "center")
            else:
                pygame.draw.rect(s, (60, 40, 40), sr, border_radius=12)
                T.draw(s, "أمر العمل ما خلص بالوقت", sr.center, 22, (255, 255, 255), True, "center", "middle")
        if not self.phase.startswith("done"):
            T.draw(s, "الوقت: %d ثانية   |   الفحص الظاهري: %d من %d" % (st["t_case"], len(self.inspected),
                                                                        len(c["inspect"])),
                   (r.right - 16, r.bottom - 130), 16, ui.DIM, False, "right")
        ui.bar(s, (r.left + 16, r.bottom - 92, r.width - 32, 30), st["left"] / 100.0,
               "وقت أمر العمل: %d%%" % max(0, st["left"]))
        hint = {"inspect": "المرحلة 1: الفحص الظاهري",
                "measure": "المرحلة 2: القياس والحكم",
                "calibrate": "المرحلة 3: المعايرة",
                "repair": "المرحلة 3: شنو السبب وشلون تصلحه؟",
                "verdict": "المرحلة 4: قرار الملصق",
                "done_ok": "أحسنت! +%d نقطة" % self.score,
                "done_fail": "فشل أمر العمل — تعلّم من الحل"}[self.phase]
        hc = ui.OK if self.phase == "done_ok" else (ui.BAD if self.phase == "done_fail" else ui.WARN)
        T.draw(s, hint, (r.right - 16, r.bottom - 50), 20, hc, True, "right")
        T.draw(s, "أخطاء: %d" % len(self.mistakes), (r.left + 16, r.bottom - 48), 17,
               ui.BAD if self.mistakes else ui.DIM, True, "left")

    def draw_measure_help(self, s):
        r = pygame.Rect(640, 455, 620, 255)
        panel(s, r, ui.PANEL)
        T.draw(s, "شلون تحكم؟", (r.right - 16, r.top + 10), 20, ui.WARN, True, "right")
        c = self.case
        if "lim" in c["points"][0]:
            txt = ("بفحص السلامة الكهربائية كل قراءة إلها حد أعلى. إذا القراءة أكبر من الحد = خارج السماحية. "
                   "اضغط «ضمن» أو «خارج» جنب كل نقطة بجدول المحلل.")
        else:
            txt = ("احسب الفرق = قراءة الجهاز − المرجع. إذا قيمته المطلقة أصغر أو تساوي السماحية فالنقطة ضمن السماحية. "
                   "إذا السماحية نسبة مئوية، احسبها من قيمة المرجع (مثلاً 15% من 200 = 30). "
                   "اضغط «ضمن» أو «خارج» جنب كل نقطة بجدول المحلل.")
        T.draw_block(s, txt, (r.left + 16, r.top + 48, r.width - 32, 200), 17, ui.TXT)
        T.draw(s, "حكمت على %d من %d نقاط" % (len(self.marks), len(c["points"])), (r.right - 16, r.bottom - 36), 17,
               ui.ACCENT, True, "right")

    def draw_knobs(self, s):
        c = self.case
        T.draw(s, "قائمة الخدمة — المعايرة (Service Menu)", (W - 20, 452), 19, ui.ACCENT, True, "right")
        y = 476
        if "z" in c["knobs"]:
            T.draw(s, "الصفر (Zero) ← →", (W - 20, y + 4), 18, ui.TXT, True, "right")
            T.draw(s, "\u200e%s %s" % (sg(self.st["zero"]), c["unit"]), (W - 20, y + 32), 20, ui.WARN, True, "right")
            y += 64
        if "s" in c["knobs"]:
            T.draw(s, "المدى (Span) ↑ ↓", (W - 20, y + 4), 18, ui.TXT, True, "right")
            T.draw(s, "\u200e%s%%" % sg(self.st["span"]), (W - 20, y + 32), 20, ui.WARN, True, "right")
            y += 64
        tip = "الصفر يرفع وينزل كل النقاط بنفس المقدار." if c["knobs"] == "z" else (
            "المدى يغيّر النقاط العالية أكثر من الواطية." if c["knobs"] == "s" else
            "ابدأ بالصفر حتى تصفّر أوطى نقطة، وبعدين المدى حتى تصلّح أعلى نقطة.")
        T.draw_block(s, tip, (640, y + 8, 620, 60), 15, ui.DIM)

    def draw_log(self, s):
        r = pygame.Rect(20, 455, 605, 255)
        panel(s, r, ui.PANEL)
        T.draw(s, "سجل العمل", (r.right - 14, r.top + 6), 18, ui.DIM, True, "right")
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
        y = r.top + 12
        if not ok:
            c = self.case
            right = c.get("verdict", "green")
            T.draw(s, "القرار الصحيح: " + next(l for cd, l in VERDICTS if cd == right), (x_right, y), 17, ui.OK, True,
                   "right")
            y += 30
        T.draw(s, "معلومة هندسية: " + self.case["fact"][0], (x_right, y), 22, ui.ACCENT, True, "right")
        y += 38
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
        self.rank = ("مهندس معايرة خبير" if frac >= 0.8 else "مهندس ماهر" if frac >= 0.6
                     else "مهندس مقيم" if frac >= 0.4 else "مهندس متدرب")
        self.path = app.save_report(results, self.total, self.rank)
        app.save_best(self.total)
        self.buttons = [
            Button((40, H - 66, 240, 48), "القائمة الرئيسية", lambda: app.go(MenuScene(app)), style="primary"),
            Button((300, H - 66, 240, 48), "يوم عمل جديد", lambda: app.start_day(full=len(results) >= len(CASES))),
        ]
        self.content = self.build()

    def build(self):
        B = []
        add = lambda t, sz=18, c=ui.TXT, b=False, gap=6: B.append((t, sz, c, b, gap))
        add("سجل الأجهزة", 22, ui.ACCENT, True, 10)
        for i, r in enumerate(self.results, 1):
            c = r["case"]
            st = {"green": "ملصق أخضر", "red": "ملصق أحمر"}.get(r["sticker"], "ما خلص")
            add("%d. %s — %s | النقاط: %d | الوقت: %d ثانية | الأخطاء: %d"
                % (i, c["device"], st, r["score"], r["time"], len(r["mistakes"])),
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
        failed = [r for r in self.results if not r["ok"] or r["mistakes"]]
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
        T.draw(s, "نهاية يوم العمل — التقرير", (W - 40, 20), 34, ui.TXT, True, "right")
        T.draw(s, "النقاط: %d من %d" % (self.total, self.max_total), (40, 26), 28, ui.WARN, True, "left")
        okn = sum(1 for r in self.results if r["ok"])
        T.draw(s, "الرتبة: %s   |   أوامر العمل الناجحة: %d من %d" % (self.rank, okn, len(self.results)),
               (W - 40, 80), 22, ui.ACCENT, True, "right")
        view = pygame.Rect(40, 130, W - 80, H - 230)
        panel(s, view.inflate(10, 10))
        s.set_clip(view)
        s.blit(self.content, (view.x, view.y - self.scroll))
        s.set_clip(None)
        T.draw(s, "المهندس: " + AUTHOR, (W - 40, H - 80), 15, ui.WARN, True, "right")
        if self.path:
            rel = os.path.relpath(self.path, os.path.dirname(DATA_ROOT) if DATA_ROOT != ROOT else ROOT)
            T.draw(s, "انحفظ سجل الصيانة بملف: " + rel.replace(os.sep, "/"), (W - 40, H - 52), 15, ui.DIM, False, "right")
        self.draw_buttons(s)


# =====================================================================
class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("ورشة المعايرة - Calibration Workshop — " + AUTHOR)
        try:
            self.screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            self.screen = pygame.display.set_mode((W, H))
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

    def start_day(self, full=True):
        if full:
            self.queue = list(CASES)
        else:
            picked = random.sample(range(len(CASES)), 5)
            self.queue = [CASES[i] for i in sorted(picked)]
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
        """سجل صيانة وقائية (PPM) نصي لكل الأجهزة، مثل اللي ينحفظ بالمستشفى."""
        try:
            os.makedirs(REPORT_DIR, exist_ok=True)
            now = datetime.datetime.now()
            path = os.path.join(REPORT_DIR, "ppm_report_%s.txt" % now.strftime("%Y-%m-%d_%H-%M-%S"))
            L = ["سجل الصيانة الوقائية والمعايرة — ورشة المعايرة", "المهندس: " + AUTHOR,
                 "التاريخ: " + now.strftime("%Y-%m-%d %H:%M"),
                 "المجموع: %d من %d — الرتبة: %s" % (total, 1000 * len(results), rank), ""]
            for i, r in enumerate(results, 1):
                c = r["case"]
                st = {"green": "صالح للاستخدام (ملصق أخضر)", "red": "خارج الخدمة (ملصق أحمر)"}.get(r["sticker"], "لم يكتمل")
                L.append("%d) أمر عمل %s — %s" % (i, r["wo"], c["device"]))
                L.append("    جهاز الفحص: %s" % c["analyzer"])
                for p, v in r["readings"]:
                    d = p.get("dec", c["dec"])
                    ok = point_ok(c, p, v)
                    if "lim" in p:
                        L.append("    - %s: %s %s (الحد الأعلى %s) %s" % (p["label"], fmt(v, d), p["unit"],
                                                                     fmt(p["lim"], d), "✓" if ok else "✗"))
                    else:
                        L.append("    - %s: المرجع %s، القراءة %s %s %s" % (p["label"], fmt(p["ref"], d), fmt(v, d),
                                                                      c["unit"], "✓" if ok else "✗"))
                if r["zero"] or r["span"]:
                    L.append("    ضبط المعايرة: الصفر %s، المدى %s%%" % (sg(r["zero"]), sg(r["span"])))
                L.append("    النتيجة: %s — نقاط %d — أخطاء %d" % (st, r["score"], len(r["mistakes"])))
                for m in r["mistakes"]:
                    L.append("    ✗ (%s) %s — %s" % (m["phase"], m["chosen"], m["why"]))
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
            self.scene.handle(ev)
        self.scene.update(dt)
        self.scene.draw(self.screen)
        if self.sound.muted:
            T.draw(self.screen, "الصوت مكتوم (M)", (W // 2, H - 26), 14, ui.DIM, False, "center")

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            self.step(dt, pygame.event.get())
            pygame.display.flip()
        pygame.quit()
