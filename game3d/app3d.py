"""
النسخة ثلاثية الأبعاد من مهندس الطوارئ (محرك Ursina / Panda3D).

الفكرة: نفس منطق اللعبة (الحالات، المراحل، النقاط، التقرير) من مجلد game،
لكن داخل غرفة طوارئ 3D. اللاعب يمشي بالغرفة، يروح للجهاز اللي يطلق إنذار،
ويضغط E حتى يفحصه. الإشارات الحيّة تنرسم على شاشة الجهاز نفسه داخل العالم،
والواجهة العربية تنرسم بـ pygame وتنعرض فوق المشهد كطبقة شفافة.
"""
import math
import random
import sys

import pygame
from ursina import (Ursina, Entity, camera, window, mouse, held_keys, time as utime, color, Vec3, scene,
                    application, invoke, lerp, curve)
from ursina.shaders import unlit_shader

from game import text as T
from game import ui
from game import app as A
from game.ui import Button, Monitor, panel
from game.cases import CASES
from game.sound import Sound
from .dyntex import DynTex
from .world import build_world, label_texture, ROOM_X, ROOM_Z

W, H = 1280, 720
EYE = 1.65
SPEED = 2.6
REACH = 1.6

# أي جهاز مسؤول عن كل حالة
STATION_OF = {"mains50": "monitor", "leadoff": "monitor", "wander": "monitor", "spo2": "monitor", "vf": "monitor",
              "reversal": "ecg_cart", "highpaw": "vent", "leak": "vent", "occlusion": "pump", "air": "pump",
              "defib": "defib", "leakage": "monitor", "power": "vent", "dust": "monitor", "nibp": "monitor",
              "pumprate": "pump", "sync": "defib"}
AUTHOR = A.AUTHOR


# =====================================================================
class Menu3D(A.MenuScene):
    """القائمة الرئيسية فوق المشهد 3D (خلفية شبه شفافة)."""

    def draw(self, s):
        s.fill((8, 12, 18, 175))
        T.draw(s, "مهندس الطوارئ", (W // 2, 60), 64, ui.TXT, True, "center")
        T.draw(s, "Emergency Engineer 3D", (W // 2, 168), 22, ui.ACCENT, True, "center")
        T.draw(s, "امشي بغرفة الطوارئ، روح للجهاز اللي يصيح، شخّص العطل وصلّحه قبل ما يتضرر المريض",
               (W // 2, 270), 20, ui.TXT, False, "center")
        self.draw_buttons(s)
        best = self.app.best_score()
        if best:
            T.draw(s, "أعلى نتيجة: %d" % best, (W - 30, H - 40), 18, ui.WARN, True, "right")
        T.draw(s, "W A S D للمشي  |  الماوس للنظر  |  E للفحص  |  F11 ملء الشاشة", (30, H - 40), 16, ui.DIM, False, "left")
        T.draw(s, "تصميم وبرمجة: " + AUTHOR, (W // 2, 205), 22, ui.WARN, True, "center")
        T.draw(s, "قسم هندسة تقنيات الأجهزة الطبية — جامعة دجلة — بغداد", (W // 2, 238), 17, ui.DIM, False, "center")


class Help3D(A.HelpScene):
    def build(self):
        B = []
        add = lambda t, sz=19, c=ui.TXT, b=False, gap=10: B.append((t, sz, c, b, gap))
        add("النسخة ثلاثية الأبعاد", 22, ui.ACCENT, True)
        add("أنت بغرفة العناية المركزة. بكل حالة واحد من الأجهزة يطلق إنذار ويرمش ضوء أحمر فوقه، "
            "وفوقه سهم مكتوب عليه اسم الجهاز.", gap=16)
        add("التحكم:", 21, ui.WARN, True)
        add("W A S D أو الأسهم: المشي  |  الماوس: النظر  |  Shift: ركض")
        add("E: افحص الجهاز (لازم تكون قريب منه)  |  Q أو Esc: ارجع للمشي")
        add("الأرقام 1 - 5 أو الماوس: اختيار الأزرار  |  Enter: الحالة التالية  |  M: كتم الصوت  |  P: إيقاف")
        add("F11: ملء الشاشة / نافذة  |  F3: عداد الفريمات (FPS)  |  F4: جودة عالية / منخفضة", gap=8)
        add("وانت تفحص الجهاز: اضغط بالماوس على أزرار الجهاز نفسه (ALARM، FREEZE، GAIN...)", gap=16)
        add("مراحل كل حالة:", 21, ui.WARN, True)
        add("1. الفحص: أدوات تكشف أدلة (−2 من استقرار المريض لكل أداة).")
        add("2. التشخيص: اختار السبب (الخطأ −12).")
        add("3. الإصلاح: اختار الإجراء (الخطأ −16).")
        add("بعد الإصلاح تشوف الإشارة ترجع طبيعية على شاشة الجهاز نفسه، وتطلع لك معلومة هندسية.", gap=16)
        add("انتبه: استقرار المريض ينزل من بداية الحالة، يعني لا تتأخر بالمشي!", 20, ui.BAD, True, 16)
        add("نصيحة المهندس: دائماً افحص المريض قبل ما تصدّق الشاشة!", 21, ui.OK, True)
        return A._compose(B, W - 80)


A.MenuScene = Menu3D        # كل الشاشات اللي ترجع للقائمة تستخدم نسخة الـ 3D
A.HelpScene = Help3D


# =====================================================================
class CaseScene3D(A.CaseScene):
    PX = 690            # بداية اللوحة اليمنى

    def __init__(self, app, case, index, total):
        self.engaged = False
        super().__init__(app, case, index, total)
        self.station = app.stations[STATION_OF[case["id"]]]
        self.monitor = Monitor((0, 0, 760, 400), case["channels"], fs=1.7)
        self.screen_acc = 1.0
        self.toast = ""
        self.toast_t = 0.0
        self.alarm_paused = 0.0
        self.energy = 150
        self.charged = False
        self.hover = None

    # ---------- الأزرار باللوحة اليمنى
    def build_buttons(self):
        self.buttons = []
        if not getattr(self, "engaged", False):
            return
        x, w = self.PX + 15, W - self.PX - 30
        if self.phase == "investigate":
            y = 472
            for k, (name, clue) in enumerate(self.case["tools"]):
                used = k in self.tools_used
                self.buttons.append(Button((x, y, w, 40), name + ("  ✓" if used else ""), lambda k=k: self.use_tool(k),
                                           key=k + 1, enabled=not used, size=16))
                y += 45
            self.buttons.append(Button((x, y, w, 42), "عرفت السبب! انتقل للتشخيص", self.to_diagnose,
                                       key=5, style="primary", size=17))
        elif self.phase in ("diagnose", "fix"):
            opts = self.diag if self.phase == "diagnose" else self.fixo
            y = 476
            for k, o in enumerate(opts):
                self.buttons.append(Button((x, y, w, 52), o["text"], lambda k=k: self.choose(k), key=k + 1, size=15,
                                           enabled=not o.get("_tried")))
                y += 57
        else:
            last = self.index + 1 >= self.total
            self.buttons.append(Button((x, H - 66, w, 50), "شوف التقرير النهائي" if last else "الحالة التالية  (Enter)",
                                       self.next_case, style="primary" if self.phase == "done_ok" else "normal", size=19))

    def engage(self, on):
        self.engaged = on
        self.build_buttons()

    def say(self, msg):
        self.toast, self.toast_t = msg, 3.0

    # ---------- الأزرار الحقيقية على الجهاز (قابلة للاستعمال)
    def device_action(self, ent):
        a = ent.action
        st = self.station
        w = self.app.world
        if a == "silence":
            self.alarm_paused = 60.0
            self.alarm_timer = 60.0
            self.say("انكتم الإنذار دقيقة (Alarm Pause). انتبه: الكتم ما يصلّح المشكلة!")
        elif a == "freeze":
            self.monitor.frozen = not self.monitor.frozen
            self.say("الشاشة مجمّدة (Freeze): تگدر تدقق بالموجة" if self.monitor.frozen else "رجعت الشاشة تتحرك")
        elif a == "gain":
            g = {1.0: 1.5, 1.5: 2.0, 2.0: 0.5, 0.5: 1.0}[self.monitor.gain]
            self.monitor.gain = g
            self.say("حجم الموجة (Gain): ×%s" % ("%g" % g))
        elif a == "bright":
            st.brightness = {1.0: 0.7, 0.7: 0.45, 0.45: 1.0}[st.brightness]
            b = st.brightness
            st.screen.color = color.rgb(b, b, b)
            self.say("سطوع الشاشة: %d%%" % int(b * 100))
        elif a == "power":
            self.say("ما ينطفي الجهاز وهو مربوط على مريض!")
        elif a == "o2":
            self.say("أوكسجين 100% لمدة دقيقتين (FiO2 = 100%) قبل أي شفط أو فصل")
        elif a == "hold":
            self.say("توقف شهيق (Inspiratory Hold): الهوا يوگف لحظة حتى ينقاس ضغط الهضبة Pplat")
        elif a == "pump_run":
            w.pump_running = not w.pump_running
            self.say("المضخة شغالة" if w.pump_running else "المضخة متوقفة: التسريب واگف!")
        elif a == "print":
            w.printing = 4.0
            self.say("يطبع تخطيط القلب على الورق...")
        elif a == "energy":
            self.energy = {120: 150, 150: 200, 200: 120}[self.energy]
            self.charged = False
            self.say("الطاقة المختارة: %d جول" % self.energy)
        elif a == "charge":
            self.charged = True
            self.say("شحن المكثف لـ %d جول... جاهز" % self.energy)
        elif a == "shock":
            if not self.charged:
                self.say("لازم تشحن أول (Charge)")
            else:
                self.charged = False
                self.say("الصدمة ما تنعطى إلا بعد التشخيص الصحيح، من خطوة الإصلاح")
        self.app.sound.play("click")
        # حركة الضغط
        if ent.kind == "knob":
            ent.rotation_z += 45
        else:
            ent.position = ent.rest + ent.press
            invoke(setattr, ent, "position", ent.rest, delay=0.12)

    # ---------- تحديث
    def update(self, dt):
        super().update(dt)
        self.toast_t -= dt
        if self.alarm_paused > 0 and not self.paused:
            self.alarm_paused -= dt
        # شاشة الجهاز داخل العالم
        st = self.station
        self.screen_acc += dt
        if self.screen_acc >= 1 / 30.0:          # شاشة الجهاز تتحدث 30 مرة بالثانية (كافي للعين وأخف)
            self.screen_acc = 0.0
            self.monitor.draw(st.dyn.surf, self.case["numerics"](self.t, self.st))
            s = st.dyn.surf
            if self.alarm_paused > 0:
                T.draw(s, "ALARM PAUSED %d" % int(self.alarm_paused + 1), (300, 8), 26, (255, 210, 60), True, "center")
            if self.monitor.frozen:
                T.draw(s, "FREEZE", (300, 368), 26, (120, 180, 255), True, "center")
            st.dyn.upload()
        # ضوء الإنذار
        if self.st["fixed"]:
            st.light.color = color.rgb(0.2, 1, 0.45)
        elif self.phase == "done_fail":
            st.light.color = color.rgb(0.8, 0.1, 0.1)
        else:
            k = ui.pulse(self.t, 1.4)
            st.light.color = color.rgb(0.35 + 0.65 * k, 0.05, 0.05)

    # ---------- رسم الواجهة فوق المشهد
    def draw(self, s):
        c, st = self.case, self.st
        # الشريط العلوي
        bar = pygame.Surface((W, 52), pygame.SRCALPHA)
        bar.fill((8, 12, 18, 200))
        s.blit(bar, (0, 0))
        T.draw(s, "الحالة %d من %d" % (self.index + 1, self.total), (W - 18, 12), 20, ui.TXT, True, "right")
        T.draw(s, c["device"], (W - 175, 14), 17, ui.ACCENT, False, "right")
        T.draw(s, "النقاط: %d" % self.app.total_score(), (18, 12), 20, ui.WARN, True, "left")
        ui.bar(s, (170, 12, 330, 28), st["stab"] / 100.0, "استقرار المريض: %d%%" % max(0, st["stab"]))

        if not self.engaged:
            self.draw_walk_hud(s)
        else:
            self.draw_panel(s)

        if self.toast_t > 0:
            r = T.render(self.toast, 18, ui.TXT)
            bx = pygame.Rect(0, 0, r.get_width() + 40, 44)
            if self.engaged:                 # وانت تفحص: فوق، حتى ما يغطي أزرار الجهاز
                bx.midtop = (self.PX // 2, 62)
            else:
                bx.center = (W // 2, H - 150)
            if bx.left < 8:
                bx.left = 8
            panel(s, bx, (20, 28, 38), ui.WARN)
            s.blit(r, r.get_rect(center=bx.center))

        if self.paused:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 170))
            s.blit(ov, (0, 0))
            T.draw(s, "إيقاف مؤقت — اضغط P للمتابعة", (W // 2, H // 2 - 20), 34, ui.TXT, True, "center")

    def draw_walk_hud(self, s):
        c = self.case
        # إنذار
        if self.phase in ("investigate", "diagnose", "fix"):
            k = ui.pulse(self.t, 1.2)
            ar = pygame.Rect(0, 0, 560, 42)
            ar.midtop = (W // 2, 62)
            pygame.draw.rect(s, (int(120 + 90 * k), 30, 30, 230), ar, border_radius=8)
            T.draw(s, "⚠ " + c["alarm"], ar.center, 18, (255, 255, 255), True, "center", "middle")
        # نقطة التصويب
        pygame.draw.circle(s, (255, 255, 255, 200), (W // 2, H // 2), 4)
        pygame.draw.circle(s, (0, 0, 0, 160), (W // 2, H // 2), 4, 1)
        # التعليمات
        near = self.app.near_station() is self.station
        if near:
            msg, col = "اضغط  E  حتى تفحص " + self.station.name, ui.OK
        else:
            msg, col = "الإنذار من: " + self.station.name + " — روح يمّه (الضوء الأحمر والسهم)", ui.WARN
        r = T.render(msg, 22, col, True)
        bx = pygame.Rect(0, 0, r.get_width() + 50, 54)
        bx.midbottom = (W // 2, H - 30)
        pygame.draw.rect(s, (8, 12, 18, 210), bx, border_radius=12)
        pygame.draw.rect(s, col, bx, 2, border_radius=12)
        s.blit(r, r.get_rect(center=bx.center))
        T.draw(s, "W A S D مشي  |  ماوس نظر  |  Esc القائمة", (18, H - 30), 14, ui.DIM, False, "left")

    def draw_panel(self, s):
        c, st = self.case, self.st
        r = pygame.Rect(self.PX, 60, W - self.PX - 8, H - 68)
        bg = pygame.Surface(r.size, pygame.SRCALPHA)
        bg.fill((16, 22, 32, 238))
        s.blit(bg, r.topleft)
        pygame.draw.rect(s, ui.BORDER, r, 1, border_radius=10)
        x_r = r.right - 15
        T.draw(s, c["title"], (x_r, r.top + 8), 23, ui.TXT, True, "right")
        y = r.top + 50
        y += T.draw_block(s, c["story"], (r.left + 15, y, r.width - 30, 200), 15, ui.TXT)
        # شريط المرحلة
        hint = {"investigate": "المرحلة 1: الفحص — اجمع أدلة",
                "diagnose": "المرحلة 2: شنو سبب المشكلة؟",
                "fix": "المرحلة 3: شلون تصلّحها؟",
                "done_ok": "أحسنت! +%d نقطة" % self.score,
                "done_fail": "فشلت الحالة — تعلّم من الحل الصحيح"}[self.phase]
        hc = ui.OK if self.phase == "done_ok" else (ui.BAD if self.phase == "done_fail" else ui.WARN)
        y += 4
        T.draw(s, hint, (x_r, y), 18, hc, True, "right")
        T.draw(s, "أخطاء: %d" % len(self.mistakes), (r.left + 15, y + 2), 15, ui.BAD if self.mistakes else ui.DIM, True, "left")
        y += 34

        if self.phase.startswith("done"):
            box = pygame.Rect(r.left + 10, y, r.width - 20, H - 76 - y - 10)
            panel(s, box, ui.PANEL2, ui.OK if self.phase == "done_ok" else ui.BAD)
            yy = box.top + 8
            if self.phase == "done_fail":
                d = next(o["text"] for o in c["diagnosis"] if o["ok"])
                f = next(o["text"] for o in c["fix"] if o["ok"])
                yy += T.draw_block(s, "التشخيص الصحيح: " + d, (box.left + 12, yy, box.width - 24, 80), 15, ui.OK, True)
                yy += T.draw_block(s, "الإصلاح الصحيح: " + f, (box.left + 12, yy, box.width - 24, 80), 15, ui.OK, True) + 4
            T.draw(s, "معلومة هندسية:", (box.right - 12, yy), 15, ui.DIM, False, "right")
            yy += 24
            yy += T.draw_block(s, c["fact"][0], (box.left + 12, yy, box.width - 24, 60), 19, ui.ACCENT, True) + 2
            T.draw_block(s, c["fact"][1], (box.left + 12, yy, box.width - 24, 400), 15, ui.TXT)
        else:
            box = pygame.Rect(r.left + 10, y, r.width - 20, 462 - y)
            panel(s, box, ui.PANEL)
            T.draw(s, "سجل الفحص", (box.right - 12, box.top + 4), 15, ui.DIM, True, "right")
            s.set_clip(box.inflate(-6, -6))
            yy = box.top + 30
            for msg, col in self.log:
                yy += T.draw_block(s, msg, (box.left + 12, yy, box.width - 24, 300), 14, col) + 4
                if yy > box.bottom:
                    break
            s.set_clip(None)
        self.draw_buttons(s)
        T.draw(s, "Q: ارجع للمشي  |  اضغط بالماوس على أزرار الجهاز نفسه", (18, H - 30), 15, ui.DIM, False, "left")
        if self.hover is not None:
            mx, my = self.app.mouse()
            r = T.render(self.hover.label, 17, (255, 255, 255), True)
            bx = pygame.Rect(0, 0, r.get_width() + 24, 34)
            bx.midbottom = (mx, my - 14)
            pygame.draw.rect(s, (10, 16, 24, 230), bx, border_radius=8)
            pygame.draw.rect(s, ui.ACCENT, bx, 1, border_radius=8)
            s.blit(r, r.get_rect(center=bx.center))


# =====================================================================
class App3D:
    """يوفّر نفس واجهة App الأصلية حتى نعيد استخدام الشاشات (القائمة، التقرير، الموسوعة)."""
    web = False

    def __init__(self, fullscreen=True):
        pygame.init()
        self.u = Ursina(title="Emergency Engineer 3D - " + AUTHOR, size=(W, H), borderless=False,
                        development_mode=False, vsync=True)
        # 60 فريم ثابتة
        from panda3d.core import ClockObject
        clk = ClockObject.getGlobalClock()
        clk.setMode(ClockObject.MLimited)
        clk.setFrameRate(60)
        if fullscreen:
            window.fullscreen = True
        window.color = color.rgb(0.1, 0.12, 0.15)
        window.fps_counter.enabled = False
        window.exit_button.visible = False
        try:
            window.cog_button.enabled = False
        except Exception:
            pass
        camera.fov = 80
        self.world, self.stations, self.colliders = build_world()
        self.sound = Sound()
        self.running = True
        self.results, self.queue, self.qi = [], [], 0

        # طبقة الواجهة فوق المشهد
        self.hud = DynTex(W, H)
        self.hud_ent = Entity(parent=camera.ui, model="quad", shader=unlit_shader,
                              scale=(camera.aspect_ratio, 1), z=-1, color=color.white)
        DynTex.apply(self.hud_ent, self.hud)
        self.hud_ent.setTransparency(True)

        # سهم فوق الجهاز النشط
        self.marker = Entity(billboard=True, model="quad", shader=unlit_shader, enabled=False)
        self.marker_tex = {}

        # اللاعب
        self.pos = Vec3(-3.5, EYE, -4.0)
        self.yaw, self.pitch = 26.0, 6.0
        self.cam_anim = None       # (من، إلى، الزمن)
        self.mouse_px = (0, 0)
        self.menu_t = 0.0

        self.scene = Menu3D(self)
        self.apply_mouse()
        # الجودة: تنزل تلقائياً إذا الفريمات قليلة (أو F4 يدوياً، أو --low)
        self.high_quality = "--low" not in sys.argv
        self.world.set_quality(self.high_quality)
        self.auto_q = [0.0, 0]          # (الوقت، عدد الفريمات) لقياس الفريمات
        self.auto_done = not self.high_quality
        self.hud_acc = 1.0
        self.hud_dirty = True

    # -------------------------------------------- نفس واجهة App الأصلية
    def mouse(self):
        return self.mouse_px

    def go(self, scene):
        if isinstance(self.scene, CaseScene3D):
            self.scene.station.draw_idle()
            self.scene.station.light.color = color.rgb(0.2, 0.25, 0.3)
        self.scene = scene
        # كل حالة تبدي والأجهزة بوضعها الطبيعي
        self.world.pump_running = True
        for st in self.stations.values():
            st.brightness = 1.0
            st.screen.color = color.white
        self.marker.enabled = isinstance(scene, CaseScene3D)
        if isinstance(scene, CaseScene3D):
            self.set_marker(scene.station)
        self.apply_mouse()

    def quit(self):
        application.quit()

    def start_shift(self, full=True):
        if full:
            self.queue = list(CASES)
        else:
            picked = random.sample(range(len(CASES)), 5)
            self.queue = [CASES[i] for i in sorted(picked)]
        for c in self.queue:
            for o in c["diagnosis"] + c["fix"]:
                o.pop("_tried", None)
        self.results, self.qi = [], 0
        self.reset_player()
        self.go(CaseScene3D(self, self.queue[0], 0, len(self.queue)))

    def record(self, r):
        self.results.append(r)

    def total_score(self):
        return sum(r["score"] for r in self.results)

    def next_case(self):
        self.qi += 1
        if self.qi >= len(self.queue):
            self.leave_device(instant=True)
            self.go(A.ReportScene(self, self.results))
        else:
            self.leave_device(instant=True)
            self.reset_player(keep=True)
            self.go(CaseScene3D(self, self.queue[self.qi], self.qi, len(self.queue)))

    best_score = A.App.best_score
    save_best = A.App.save_best
    save_report = A.App.save_report

    # -------------------------------------------- اللاعب والكاميرا
    def reset_player(self, keep=False):
        if not keep:
            self.pos = Vec3(-3.5, EYE, -4.0)     # عند الباب
            self.yaw, self.pitch = 26.0, 6.0

    def walking(self):
        return isinstance(self.scene, CaseScene3D) and not self.scene.engaged and not self.scene.paused

    def apply_mouse(self):
        lock = self.walking()
        mouse.locked = lock
        mouse.visible = not lock

    def set_marker(self, st):
        if st.key not in self.marker_tex:
            self.marker_tex[st.key] = label_texture("▼ " + st.name, 40, (255, 255, 255), (190, 35, 35, 240))
        d, ar = self.marker_tex[st.key]
        DynTex.apply(self.marker, d)
        self.marker.scale = (0.2 * ar, 0.2)
        self.marker.base = st.light.world_position + Vec3(0, 0.45, 0)

    def near_station(self):
        best, bd = None, 1e9
        for st in self.stations.values():
            d = (Vec3(self.pos.x, 0, self.pos.z) - st.interact_point).length()
            if d < bd:
                best, bd = st, d
        return best if bd < REACH else None

    def blocked(self, x, z):
        r = 0.28
        if abs(x) > ROOM_X - r or abs(z) > ROOM_Z - r:
            return True
        for x0, x1, z0, z1 in self.colliders:
            if x0 - r < x < x1 + r and z0 - r < z < z1 + r:
                return True
        return False

    def move_player(self, dt):
        if not self.walking():
            return
        if mouse.locked:
            self.yaw += mouse.velocity[0] * 60
            self.pitch -= mouse.velocity[1] * 60
            self.pitch = max(-70, min(70, self.pitch))
        fx = held_keys["d"] + held_keys["right arrow"] - held_keys["a"] - held_keys["left arrow"]
        fz = held_keys["w"] + held_keys["up arrow"] - held_keys["s"] - held_keys["down arrow"]
        if fx or fz:
            sp = SPEED * (1.7 if held_keys["shift"] else 1.0) * dt
            yr = math.radians(self.yaw)
            dx = (math.sin(yr) * fz + math.cos(yr) * fx)
            dz = (math.cos(yr) * fz - math.sin(yr) * fx)
            n = math.hypot(dx, dz) or 1
            dx, dz = dx / n * sp, dz / n * sp
            if not self.blocked(self.pos.x + dx, self.pos.z):
                self.pos.x += dx
            if not self.blocked(self.pos.x, self.pos.z + dz):
                self.pos.z += dz

    def engage_device(self):
        sc = self.scene
        pos, rot = sc.station.view_pose()
        self.cam_anim = [camera.world_position, camera.world_rotation, pos, rot, 0.0]
        sc.engage(True)
        self.apply_mouse()

    def leave_device(self, instant=False):
        sc = self.scene
        if isinstance(sc, CaseScene3D) and sc.engaged:
            sc.engage(False)
            if not instant:
                self.cam_anim = [camera.world_position, camera.world_rotation, Vec3(self.pos),
                                 Vec3(self.pitch, self.yaw, 0), 0.0]
            else:
                self.cam_anim = None
        self.apply_mouse()

    def update_camera(self, dt):
        if self.cam_anim:
            p0, r0, p1, r1, t = self.cam_anim
            t = min(1.0, t + dt / 0.55)
            self.cam_anim[4] = t
            k = t * t * (3 - 2 * t)
            camera.world_position = lerp(p0, p1, k)
            rr = Vec3(r0)
            dyaw = (r1[1] - r0[1] + 180) % 360 - 180
            camera.world_rotation = Vec3(r0[0] + (r1[0] - r0[0]) * k, r0[1] + dyaw * k, 0)
            if t >= 1:
                self.cam_anim = None
            return
        sc = self.scene
        if isinstance(sc, CaseScene3D) and sc.engaged:
            return
        if isinstance(sc, CaseScene3D):
            camera.world_position = self.pos
            camera.world_rotation = Vec3(self.pitch, self.yaw, 0)
        else:
            # كاميرا تتحرك ببطء قدّام السرير بالقائمة والتقرير
            self.menu_t += dt
            a = 0.95 * math.sin(self.menu_t * 0.12)        # تتحرك يمين ويسار قدّام السرير
            camera.world_position = Vec3(0.3 + math.sin(a) * 3.2, 2.2, 3.0 - math.cos(a) * 3.4)
            camera.look_at(Vec3(0, 0.9, 3.0))

    # -------------------------------------------- الإدخال
    def hovered_control(self):
        """الزر/المفتاح اللي تحت الماوس على الجهاز اللي نفحصه."""
        sc = self.scene
        if not (isinstance(sc, CaseScene3D) and sc.engaged) or self.cam_anim:
            return None
        if self.to_px()[0] >= sc.PX:          # فوق اللوحة اليمنى
            return None
        e = mouse.hovered_entity
        if e is not None and getattr(e, "station", None) is sc.station:
            return e
        return None

    def to_px(self):
        mx, my = mouse.position[0], mouse.position[1]
        return (int((mx / camera.aspect_ratio + 0.5) * W), int((0.5 - my) * H))

    def input(self, key):
        self.hud_dirty = True
        sc = self.scene
        ev = None
        if key == "left mouse down" and not mouse.locked:
            ctl = self.hovered_control()
            if ctl is not None:
                sc.device_action(ctl)
                return
            ev = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=self.to_px())
        elif key in ("scroll up", "scroll down"):
            ev = pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1 if key == "scroll up" else -1, flipped=False)
        elif key == "escape":
            if isinstance(sc, CaseScene3D) and sc.engaged:
                self.leave_device()
            elif isinstance(sc, Menu3D):
                self.quit()
            else:
                self.leave_device(instant=True)
                self.go(Menu3D(self))
            return
        elif key == "m":
            self.sound.toggle()
            return
        elif key == "f11":
            window.fullscreen = not window.fullscreen
            return
        elif key == "f3":
            window.fps_counter.enabled = not window.fps_counter.enabled
            return
        elif key == "f4":
            self.high_quality = not self.high_quality
            self.auto_done = True
            self.world.set_quality(self.high_quality)
            if isinstance(sc, CaseScene3D):
                sc.say("الجودة: " + ("عالية" if self.high_quality else "منخفضة (أسرع)"))
            return
        elif key == "q" and isinstance(sc, CaseScene3D) and sc.engaged:
            self.leave_device()
            return
        elif key == "e" and isinstance(sc, CaseScene3D) and not sc.engaged and not sc.paused:
            near = self.near_station()
            if near is sc.station:
                self.engage_device()
            elif near is not None:
                sc.say(near.name + ": شغّال طبيعي. الإنذار من " + sc.station.name)
            else:
                sc.say("قرّب أكثر من الجهاز")
            return
        else:
            special = {"enter": (pygame.K_RETURN, "\r"), "space": (pygame.K_SPACE, " "),
                       "up arrow": (pygame.K_UP, ""), "down arrow": (pygame.K_DOWN, ""),
                       "page up": (pygame.K_PAGEUP, ""), "page down": (pygame.K_PAGEDOWN, "")}
            if key in special:
                k, u = special[key]
                ev = pygame.event.Event(pygame.KEYDOWN, key=k, unicode=u, mod=0, scancode=0)
            elif len(key) == 1:
                ev = pygame.event.Event(pygame.KEYDOWN, key=ord(key), unicode=key, mod=0, scancode=0)
        if ev is None:
            return
        if isinstance(sc, CaseScene3D) and not sc.engaged:
            # بوضع المشي: فقط P (إيقاف) و Enter بعد انتهاء الحالة
            if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_p, pygame.K_RETURN):
                sc.handle(ev)
                self.apply_mouse()
            return
        sc.handle(ev)
        self.apply_mouse()

    # -------------------------------------------- الحلقة
    def update(self):
        dt = min(0.05, utime.dt)
        if not mouse.locked:
            self.mouse_px = self.to_px()
        self.move_player(dt)
        if isinstance(self.scene, CaseScene3D):
            h = self.hovered_control()
            if h is not self.scene.hover:
                if self.scene.hover is not None:
                    self.scene.hover.color = self.scene.hover.base_color
                if h is not None and h.kind != "knob":
                    h.color = color.rgb(min(1, h.base_color.r * 1.25 + 0.1), min(1, h.base_color.g * 1.25 + 0.1),
                                        min(1, h.base_color.b * 1.25 + 0.1))
                self.scene.hover = h
        self.scene.update(dt)
        self.update_camera(dt)
        scene.setShaderInput("cam_pos", camera.world_position)
        sc = self.scene
        if isinstance(sc, CaseScene3D):
            self.world.update(dt, sc.case["id"], sc.st["fixed"], sc.phase)
        else:
            self.world.update(dt)
        if self.marker.enabled:
            sc = self.scene
            far = (Vec3(self.pos.x, 0, self.pos.z) - sc.station.interact_point).length() > 1.2
            self.marker.enabled = far and not sc.engaged and sc.phase in ("investigate", "diagnose", "fix")
            self.marker.position = self.marker.base + Vec3(0, 0.06 * math.sin(sc.t * 4), 0)
        elif isinstance(self.scene, CaseScene3D):
            sc = self.scene
            far = (Vec3(self.pos.x, 0, self.pos.z) - sc.station.interact_point).length() > 1.2
            self.marker.enabled = far and not sc.engaged and sc.phase in ("investigate", "diagnose", "fix")
        self.auto_quality(dt)
        # الواجهة تنرسم 30 مرة بالثانية (كافية للعين، ونص الشغل على المعالج)
        self.hud_acc += dt
        if self.hud_acc >= 1 / 30.0 or self.hud_dirty:
            self.hud_acc = 0.0
            self.hud_dirty = False
            s = self.hud.surf
            s.fill((0, 0, 0, 0))
            self.scene.draw(s)
            if self.sound.muted:
                T.draw(s, "الصوت مكتوم (M)", (W // 2, H - 22), 14, ui.DIM, False, "center")
            self.hud.upload()
        self.hud_ent.scale = (camera.aspect_ratio, 1)

    def auto_quality(self, dt):
        """إذا الفريمات أقل من 45 مرتين ورا بعض (كل مرة 4 ثواني) وانت تمشي، نخفف الرسم تلقائياً."""
        if self.auto_done or not self.walking():
            return
        self.auto_q[0] += utime.dt
        self.auto_q[1] += 1
        if self.auto_q[0] >= 4.0:
            fps = self.auto_q[1] / self.auto_q[0]
            self.auto_q = [0.0, 0]
            self.auto_bad = getattr(self, "auto_bad", 0) + 1 if fps < 45 else 0
            if self.auto_bad >= 2:          # مرتين ورا بعض (حتى ما تأثر تقطيعة التحميل)
                self.high_quality = False
                self.auto_done = True
                self.world.set_quality(False)
                self.scene.say("خففنا الرسم حتى تصير اللعبة أسرع (F4 يرجّع الجودة العالية)")

    def run(self):
        app = self

        class Loop(Entity):
            def update(self):
                app.update()

            def input(self, key):
                app.input(key)

        self.loop = Loop()
        self.u.run()
