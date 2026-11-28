"""
بناء غرفة العناية المركزة ثلاثية الأبعاد:
  - شخصيات بشرية واقعية (مريض، ممرضة، دكتور) من مكتبة Microsoft Rocketbox (ترخيص MIT)
  - سرير مرفوع الرأس والمريض يتنفس (حركة الصدر بالشيدر)
  - أسلاك وخراطيم واقعية: تتدلّى بوزنها، سلك حلزوني، خراطيم مضلّعة، أقطاب على صدر المريض
  - أجهزة بحواف مدوّرة وأزرار ومفاتيح حقيقية تنضغط (قابلة للاستعمال)
  - خمس محطات أجهزة: شاشة المراقبة، جهاز تخطيط القلب، جهاز التنفس، مضخة التسريب، جهاز الصدمات
  - محطة تمريض وممرضة، سرير ثاني، مغسلة، ساعة حائط حقيقية، لوحة غازات طبية، شباك، ولوحة التوقيع
كل جهاز بيه شاشة حيّة (تكستشر ديناميكي) وشريط ضوء إنذار.
"""
import math
import datetime
import pygame
from ursina import Entity, Vec3, color, Cylinder, scene, BoxCollider
from ursina.shaders import unlit_shader

from game import text as T
from game import signals as SG
from .dyntex import DynTex
from .shading import soft_shader
from . import textures as TX
from . import meshes as MS
from .characters import character, available as chars_available

AUTHOR = "عبدالله خماس Nix"

# الأبعاد بالمتر
ROOM_X, ROOM_Z, ROOM_H = 6.0, 5.0, 3.0
SCREEN_W, SCREEN_H = 760, 400        # دقة شاشة الجهاز بالبكسل
SKIN = (226, 178, 140)
HAIR = (45, 32, 26)


def rgb(r, g, b, a=255):
    return color.rgba(r / 255, g / 255, b / 255, a / 255)


def box(parent, pos, scale, col, **kw):
    return Entity(parent=parent, model="cube", position=pos, scale=scale, color=rgb(*col), **kw)


def ball(parent, pos, scale, col, **kw):
    return Entity(parent=parent, model="sphere", position=pos, scale=scale, color=rgb(*col), **kw)


def cyl(parent, pos, radius, height, col, **kw):
    return Entity(parent=parent, model=Cylinder(12, radius=radius, height=height), position=pos, color=rgb(*col), **kw)


def rbox(parent, pos, size, col, r=0.015, **kw):
    """صندوق بحواف مدوّرة (شكل الأجهزة الحقيقية)."""
    return Entity(parent=parent, model=MS.rounded_box(size[0], size[1], size[2], r), position=pos, color=rgb(*col), **kw)


def wire(parent, pts, radius, col, sag=0.1, **kw):
    """سلك ناعم يتدلّى بين نقاط التثبيت (إحداثيات parent)."""
    return Entity(parent=parent, model=MS.cable(pts, radius, sag), color=rgb(*col), **kw)


def pipe(parent, pts, radius, col, **kw):
    return Entity(parent=parent, model=MS.smooth_tube(pts, radius), color=rgb(*col), **kw)


def face_yaw(frm, to):
    """زاوية الدوران حتى الشخصية (وجهها باتجاه −z) تباوع من النقطة frm للنقطة to."""
    dx, dz = to[0] - frm[0], to[1] - frm[1]
    return math.degrees(math.atan2(dx, dz)) + 180


_shadow_tex = []


def shadow_tex():
    if not _shadow_tex:
        d = DynTex(64, 64)
        for r in range(32, 0, -1):
            a = int(150 * (1 - (r / 32.0)) ** 1.4)
            pygame.draw.circle(d.surf, (0, 0, 0, a), (32, 32), r)
        d.upload()
        _shadow_tex.append(d)
    return _shadow_tex[0]


_view_tex = []


def baghdad_view():
    """منظر من شباك المستشفى ببغداد: سما صيفية مغبرة، بنايات بلون الطابوق، قبة ومنارة، نهر دجلة،
    جسر، ونخيل على الشاطئ. كله مرسوم بـ pygame حتى ما نحتاج صور خارجية."""
    if _view_tex:
        return _view_tex[0]
    import random
    rnd = random.Random(7)
    W_, H_ = 640, 330
    d = DynTex(W_, H_)
    s = d.surf
    for y in range(H_):                                   # سما من الأزرق للأصفر الترابي قرب الأفق
        k = min(1.0, y / 170.0)
        c = (int(120 + 110 * k), int(175 + 45 * k), int(225 - 35 * k), 255)
        pygame.draw.line(s, c, (0, y), (W_, y))
    pygame.draw.circle(s, (255, 248, 210), (90, 48), 22)  # شمس الظهر
    for _ in range(5):                                    # غيوم خفيفة
        x, y = rnd.randint(150, 620), rnd.randint(20, 70)
        for i in range(4):
            pygame.draw.ellipse(s, (240, 242, 240), (x + i * 18, y - (i % 2) * 6, 46, 16))
    horizon = 170
    x = 0
    while x < W_:                                         # بنايات بعيدة بلون الطابوق والجص
        w = rnd.randint(22, 55)
        h = rnd.randint(25, 80)
        tone = rnd.choice([(214, 190, 150), (196, 170, 132), (226, 214, 190), (180, 160, 130)])
        pygame.draw.rect(s, tone, (x, horizon - h, w, h))
        for wy in range(horizon - h + 6, horizon - 6, 11):
            for wx in range(x + 4, x + w - 6, 9):
                if rnd.random() < 0.7:
                    pygame.draw.rect(s, (110, 120, 130), (wx, wy, 4, 5))
        x += w + rnd.randint(0, 6)
    # قبة ومنارة (طابع بغدادي عام)
    pygame.draw.rect(s, (205, 190, 160), (430, horizon - 70, 70, 70))
    pygame.draw.ellipse(s, (40, 140, 150), (432, horizon - 110, 66, 74))
    pygame.draw.rect(s, (205, 190, 160), (430, horizon - 72, 70, 6))
    pygame.draw.rect(s, (215, 200, 170), (515, horizon - 135, 12, 135))
    pygame.draw.rect(s, (40, 140, 150), (511, horizon - 105, 20, 7))
    pygame.draw.polygon(s, (40, 140, 150), [(515, horizon - 135), (527, horizon - 135), (521, horizon - 152)])
    # برج اتصالات بعيد
    pygame.draw.line(s, (150, 150, 160), (250, horizon - 20), (250, horizon - 120), 4)
    pygame.draw.ellipse(s, (160, 160, 170), (238, horizon - 105, 24, 14))
    # نهر دجلة
    river_top, river_bot = horizon + 20, 270
    pygame.draw.rect(s, (190, 175, 135), (0, horizon, W_, 20))            # الشاطئ البعيد
    for y in range(river_top, river_bot):
        k = (y - river_top) / (river_bot - river_top)
        pygame.draw.line(s, (int(70 + 30 * k), int(125 + 20 * k), int(135 + 10 * k)), (0, y), (W_, y))
    for _ in range(90):                                    # تموجات وانعكاس الشمس
        y = rnd.randint(river_top + 3, river_bot - 3)
        x = rnd.randint(0, W_)
        pygame.draw.line(s, (160, 200, 210), (x, y), (x + rnd.randint(6, 22), y), 1)
    # جسر معلّق على النهر
    by = river_top + 14
    pygame.draw.rect(s, (225, 225, 220), (0, by, W_, 7))
    for px in range(40, W_, 120):
        pygame.draw.rect(s, (225, 225, 220), (px, by, 8, river_bot - by - 30))
        pygame.draw.arc(s, (200, 200, 200), (px - 112, by - 30, 120, 60), 0, math.pi, 2)
    for cx in range(10, W_, 70):                           # سيارات على الجسر
        pygame.draw.rect(s, rnd.choice([(250, 250, 250), (200, 40, 40), (240, 200, 40), (60, 60, 70)]), (cx, by - 5, 12, 5))
    # الشاطئ القريب: عشب وكورنيش
    pygame.draw.rect(s, (150, 160, 95), (0, river_bot, W_, H_ - river_bot))
    pygame.draw.rect(s, (205, 195, 170), (0, river_bot, W_, 6))
    # نخيل
    for px in (40, 150, 300, 380, 560, 615):
        top = rnd.randint(150, 190)
        hgt = H_ - top
        for i in range(hgt):
            ww = 7 - int(3 * i / hgt)
            pygame.draw.line(s, (120, 90, 55) if (i // 6) % 2 else (100, 75, 45), (px - ww // 2 + int(4 * math.sin(i / 40)), H_ - i),
                             (px + ww // 2 + int(4 * math.sin(i / 40)), H_ - i))
        tx = px + int(4 * math.sin(hgt / 40))
        for a in range(0, 360, 30):
            r = math.radians(a)
            ln = rnd.randint(34, 46)
            ex = tx + ln * math.cos(r)
            ey = top + ln * 0.55 * math.sin(r) + 14
            mx = tx + ln * 0.5 * math.cos(r)
            my = top - 6 + ln * 0.2 * math.sin(r)
            pygame.draw.lines(s, (55, 110, 45), False, [(tx, top), (mx, my), (ex, ey)], 5)
            pygame.draw.lines(s, (85, 140, 60), False, [(tx, top), (mx, my), (ex, ey)], 2)
        for k in range(5):                                 # عذوق تمر
            pygame.draw.circle(s, (200, 140, 40), (tx - 6 + k * 3, top + 8 + (k % 2) * 3), 3)
    d.upload()
    _view_tex.append(d)
    return d


def textured(e, tex, repeat=(1, 1)):
    DynTex.apply(e, tex, repeat)
    return e


def tube(parent, a, b, thick, col):
    """أنبوب/سلك بين نقطتين (إحداثيات العالم)."""
    a, b = Vec3(*a), Vec3(*b)
    e = Entity(parent=parent, model="cube", position=(a + b) / 2, scale=(thick, thick, (b - a).length()),
               color=rgb(*col))
    e.look_at(b)
    return e


def curve_tube(parent, pts, thick, col):
    return [tube(parent, pts[i], pts[i + 1], thick, col) for i in range(len(pts) - 1)]


def label_texture(txt, size=40, fg=(255, 255, 255), bg=(20, 110, 170, 235), pad=18, sub=None):
    s = T.render(txt, size, fg, True)
    s2 = T.render(sub, int(size * 0.6), fg, False) if sub else None
    w = max(s.get_width(), s2.get_width() if s2 else 0) + pad * 2
    h = s.get_height() + pad + (s2.get_height() if s2 else 0)
    d = DynTex(w, h)
    pygame.draw.rect(d.surf, bg, (0, 0, w, h), border_radius=14)
    d.surf.blit(s, ((w - s.get_width()) // 2, pad // 2))
    if s2:
        d.surf.blit(s2, ((w - s2.get_width()) // 2, pad // 2 + s.get_height()))
    d.upload()
    return d, w / h


def sign(parent, txt, pos, height, rot_y=0, fg=(255, 255, 255), bg=(20, 110, 170, 255), size=44, sub=None):
    d, ar = label_texture(txt, size, fg, bg, sub=sub)
    e = Entity(parent=parent, model="quad", shader=unlit_shader, position=pos, scale=(height * ar, height),
               rotation_y=rot_y, color=color.white)
    textured(e, d)
    return e


# =====================================================================
class Station:
    """محطة جهاز طبي داخل الغرفة: شاشة حيّة، شريط ضوء إنذار، وأزرار/مفاتيح حقيقية تنضغط."""

    def __init__(self, key, name, root, screen_local, screen_w, light_local, interact_point, idle="ecg",
                 light_size=(0.2, 0.035, 0.04)):
        self.key = key
        self.name = name
        self.root = root
        self.idle = idle
        self.dyn = DynTex(SCREEN_W, SCREEN_H)
        self.screen = Entity(parent=root, model="quad", position=screen_local,
                             scale=(screen_w, screen_w * SCREEN_H / SCREEN_W), shader=unlit_shader, color=color.white)
        textured(self.screen, self.dyn)
        # زجاج الشاشة: طبقة لامعة رقيقة فوگ الشاشة
        self.light = Entity(parent=root, model=MS.rounded_box(*light_size, r=min(light_size[1], light_size[2]) * 0.45),
                            position=light_local, color=rgb(50, 60, 70), shader=unlit_shader)
        self.interact_point = Vec3(*interact_point)
        self.controls = []          # الأزرار والمفاتيح اللي ينضغط عليها بالماوس
        self.brightness = 1.0
        self.view_drop = 0.0        # ننزّل الكاميرا شوية إذا أزرار الجهاز تحت الشاشة
        self.draw_idle()

    def add_control(self, ent, action, label, kind="button"):
        """يخلي القطعة قابلة للضغط: action اسم الوظيفة، label الاسم اللي يطلع للاعب."""
        ent.collider = "box"
        ent.station = self
        ent.action = action
        ent.label = label
        ent.kind = kind
        ent.rest = Vec3(ent.position)
        ent.press = Vec3(0, 0, 0.006)
        ent.base_color = ent.color
        self.controls.append(ent)
        return ent

    def draw_idle(self):
        """شاشة الجهاز وهو شغال طبيعي (صورة ثابتة خفيفة)."""
        s = self.dyn.surf
        s.fill((3, 7, 9, 255))
        pygame.draw.rect(s, (40, 60, 70), s.get_rect(), 3)
        col = {"ecg": (40, 235, 120), "vent": (255, 215, 70), "pump": (255, 150, 70), "defib": (40, 235, 120)}[self.idle]
        pts = []
        for x in range(20, 540, 3):
            t = x / 170.0
            if self.idle == "vent":
                v = SG.vent_pressure(t, 14) / 30.0
            elif self.idle == "pump":
                v = 0.2 + SG.pump_ripple(t) / 30.0
            else:
                v = SG.ecg(t, 72) * 0.5
            pts.append((x, 220 - v * 160))
        pygame.draw.lines(s, col, False, pts, 3)
        T.draw(s, "OK", (700, 120), 70, col, True, "right")
        T.draw(s, "يشتغل طبيعي", (700, 230), 34, (150, 170, 180), False, "right")
        self.dyn.upload()

    def view_pose(self, fill=0.27):
        """وضعية الكاميرا أمام الشاشة: الشاشة تملأ جزء من العرض وتظهر بالنص الأيسر من الصورة.
        زاوية الرؤية الأفقية 80 درجة، فالعرض المرئي على مسافة d = 2·d·tan(40°) ≈ 1.68·d"""
        sp = self.screen.world_position
        fwd = self.screen.forward          # اتجاه نظر الكاميرا نحو الشاشة
        yaw = math.degrees(math.atan2(fwd.x, fwd.z))
        pitch = max(0.0, -math.degrees(math.asin(max(-1, min(1, fwd.y)))))   # الشاشة المايلة: نطل عليها من فوگ
        yr, pr = math.radians(yaw), math.radians(pitch)
        look = Vec3(math.sin(yr) * math.cos(pr), -math.sin(pr), math.cos(yr) * math.cos(pr))
        right = Vec3(math.cos(yr), 0, -math.sin(yr))
        w = self.screen.world_scale_x
        d = w / (1.68 * fill)
        pos = sp - look * d + right * (0.26 * 1.68 * d) - Vec3(0, self.view_drop, 0)
        return pos, Vec3(pitch, yaw, 0)


# =====================================================================
class World:
    def __init__(self):
        Entity.default_shader = soft_shader
        scene.setShaderInput("cam_pos", Vec3(0, 1.6, 0))     # موقع الكاميرا (للمعة) يتحدث كل فريم
        scene.setShaderInput("quality", 1.0)
        self.root = Entity()
        self.static = Entity()          # كل الأشياء الثابتة تندمج بالآخر بنموذج واحد (أسرع بكثير لكارت الشاشة)
        self.shadows = Entity()         # ظلال ناعمة تحت الأشياء
        self.pump_running = True
        self.printing = 0.0
        self._labels = {}
        self.label_ents = []
        self.stations = {}
        self.colliders = []
        self.t = 0.0
        self.build_room()
        self.build_bed()
        self.build_devices()
        self.build_extras()
        self.static.flattenStrong()
        self.merge_devices()
        self.shadows.setTransparency(True)
        self.shadows.setDepthWrite(False)
        self.shadows.flattenStrong()

    # ------------------------------------------------------------ الغرفة
    def build_room(self):
        R = self.static
        fl = Entity(parent=R, model="plane", scale=(ROOM_X * 2, 1, ROOM_Z * 2), color=color.white)
        textured(fl, TX.floor(), (ROOM_X * 2 / 1.2, ROOM_Z * 2 / 1.2))
        wall_c = (205, 228, 232)
        for pos, sc, rep in [((0, ROOM_H / 2, ROOM_Z), (ROOM_X * 2, ROOM_H, 0.1), (6, 2)),
                             ((0, ROOM_H / 2, -ROOM_Z), (ROOM_X * 2, ROOM_H, 0.1), (6, 2)),
                             ((ROOM_X, ROOM_H / 2, 0), (0.1, ROOM_H, ROOM_Z * 2), (5, 2)),
                             ((-ROOM_X, ROOM_H / 2, 0), (0.1, ROOM_H, ROOM_Z * 2), (5, 2))]:
            textured(box(R, pos, sc, wall_c), TX.wall(), rep)
        textured(box(R, (0, ROOM_H, 0), (ROOM_X * 2, 0.1, ROOM_Z * 2), (255, 255, 255)), TX.ceiling(), (20, 16))
        # إزارة سفلية ملونة (مثل المستشفيات)
        for p, s in [((0, 0.06, ROOM_Z - 0.06), (ROOM_X * 2, 0.12, 0.03)), ((0, 0.06, -ROOM_Z + 0.06), (ROOM_X * 2, 0.12, 0.03)),
                     ((ROOM_X - 0.06, 0.06, 0), (0.03, 0.12, ROOM_Z * 2)), ((-ROOM_X + 0.06, 0.06, 0), (0.03, 0.12, ROOM_Z * 2))]:
            box(R, p, s, (40, 110, 130))
        for p, s in [((0, 1.0, ROOM_Z - 0.06), (ROOM_X * 2, 0.06, 0.02)), ((0, 1.0, -ROOM_Z + 0.06), (ROOM_X * 2, 0.06, 0.02)),
                     ((ROOM_X - 0.06, 1.0, 0), (0.02, 0.06, ROOM_Z * 2)), ((-ROOM_X + 0.06, 1.0, 0), (0.02, 0.06, ROOM_Z * 2))]:
            box(R, p, s, (60, 160, 180))
        # إضاءة السقف
        for x in (-3.6, 0, 3.6):
            for z in (-2.5, 1.2, 3.6):
                box(R, (x, ROOM_H - 0.06, z), (1.25, 0.03, 0.62), (150, 150, 150))
                box(R, (x, ROOM_H - 0.08, z), (1.15, 0.02, 0.52), (255, 255, 246), shader=unlit_shader)
        # خط إرشادي على الأرض من الباب للسرير
        box(R, (-3.5, 0.003, -3.0), (0.12, 0.004, 3.6), (240, 200, 40))
        box(R, (-1.75, 0.003, -1.25), (3.6, 0.004, 0.12), (240, 200, 40))
        # الباب
        box(R, (-3.5, 1.1, -ROOM_Z + 0.06), (1.4, 2.2, 0.06), (225, 230, 232))
        textured(box(R, (-3.5, 1.05, -ROOM_Z + 0.1), (1.2, 2.1, 0.05), (255, 255, 255)), TX.wood(), (1, 2))
        box(R, (-3.5, 1.55, -ROOM_Z + 0.13), (0.4, 0.5, 0.01), (170, 210, 230))
        box(R, (-3.0, 1.0, -ROOM_Z + 0.15), (0.16, 0.03, 0.05), (200, 200, 205))
        sign(self.root, "مخرج", (-3.5, 2.4, -ROOM_Z + 0.12), 0.22, 180, bg=(30, 140, 70, 255), size=34, sub="EXIT")
        # الشباك (جدار يمين)
        box(R, (ROOM_X - 0.06, 1.7, 0.6), (0.04, 1.3, 2.4), (240, 240, 240))
        # منظر بغداد من الشباك: نهر دجلة والنخيل والبنايات (مرسوم بالكود)
        textured(Entity(parent=self.root, model="quad", position=(ROOM_X - 0.085, 1.7, 0.6), rotation_y=90,
                        scale=(2.25, 1.15), shader=unlit_shader, color=color.white), baghdad_view())
        box(R, (ROOM_X - 0.09, 1.7, 0.6), (0.02, 1.15, 0.04), (240, 240, 240))
        box(R, (ROOM_X - 0.12, 1.02, 0.6), (0.12, 0.04, 2.5), (235, 235, 235))
        # لوحة القسم على الجدار الخلفي
        sign(self.root, "وحدة العناية المركزة", (-4.3, 2.45, ROOM_Z - 0.07), 0.32, 0, bg=(170, 30, 40, 255), sub="ICU — بغداد")
        # لوحة مصدر الكهرباء: الوطنية والمولّدة (تتغير بحالة انقطاع الكهرباء)
        pnl = Entity(parent=self.root, position=(ROOM_X - 0.06, 1.6, 3.3), rotation_y=90)
        rbox(pnl, (0, 0, 0), (0.62, 0.4, 0.06), (225, 228, 230), r=0.015)
        pd = DynTex(310, 200)
        pd.surf.fill((40, 46, 54, 255))
        T.draw(pd.surf, "مصدر الكهرباء", (155, 10), 26, (255, 255, 255), True, "center")
        T.draw(pd.surf, "الوطنية", (232, 150), 24, (255, 255, 255), True, "center")
        T.draw(pd.surf, "المولّدة", (78, 150), 24, (255, 255, 255), True, "center")
        pd.upload()
        textured(Entity(parent=pnl, model="quad", z=-0.032, scale=(0.58, 0.37),
                        shader=unlit_shader, color=color.white), pd)
        self.lamp_grid = Entity(parent=pnl, model="sphere", position=(0.14, 0.0, -0.04), scale=0.075,
                                shader=unlit_shader, color=rgb(40, 220, 70))
        self.lamp_gen = Entity(parent=pnl, model="sphere", position=(-0.14, 0.0, -0.04), scale=0.075,
                               shader=unlit_shader, color=rgb(70, 60, 30))
        self.label_ents += [self.lamp_grid, self.lamp_gen]
        # لوحة القسم والجامعة (تدريب ميداني)
        sign(self.root, "قسم هندسة تقنيات الأجهزة الطبية", (ROOM_X - 0.07, 2.6, -3.55), 0.34, 90,
             bg=(20, 70, 130, 255), size=40, sub="جامعة دجلة — تدريب ميداني — بغداد")

    # ------------------------------------------------------------ الجودة
    def set_quality(self, high):
        """الجودة العالية: لمعة وظلال. المنخفضة: أخف على كروت الشاشة الضعيفة."""
        scene.setShaderInput("quality", 1.0 if high else 0.0)
        self.shadows.enabled = high

    # ------------------------------------------------------------ دمج القطع الثابتة
    def merge_devices(self):
        """قطع كل جهاز الثابتة تندمج بنموذج واحد (أسرع)، والأشياء اللي تتحرك أو تنضغط تبقى منفصلة."""
        dyn = [self.patient, self.et_tube, self.cannula, self.paper, self.drop] + list(self.vent_hoses) + self.label_ents
        for s in self.stations.values():
            dyn += [s.screen, s.light] + s.controls
        roots = {self.bed}
        for s in self.stations.values():
            e = s.screen
            while e.parent is not self.root:
                e = e.parent
            roots.add(e)
        for r in roots:
            self._merge(r, dyn)

    def _merge(self, ent, dyn):
        if any(d is ent for d in dyn):
            return
        movable, others = [], []
        for c in ent.children:
            (others if any(d is c or d.has_ancestor(c) for d in dyn) else movable).append(c)
        if len(movable) > 1:
            node = Entity(parent=ent)
            for c in movable:
                c.reparentTo(node)
            node.flattenStrong()
        for c in others:
            self._merge(c, dyn)

    # ------------------------------------------------------------ أدوات مساعدة
    def wp(self, parent, local):
        """إحداثيات العالم لنقطة محلية داخل parent."""
        e = Entity(parent=parent, position=local)
        v = Vec3(e.world_position)
        e.removeNode()
        return v

    def shadow(self, pos, sx, sz, rot=0, alpha=1.0):
        """ظل ناعم تحت الأشياء (يثبّتها على الأرض بدل ما تبين طايرة)."""
        e = Entity(parent=self.shadows, model="quad", position=(pos[0], 0.004, pos[1]), rotation=(90, rot, 0),
                   scale=(sx, sz), shader=unlit_shader, color=color.rgba(1, 1, 1, alpha))
        textured(e, shadow_tex())
        return e

    def button(self, st, parent, pos, size, col, action, label, rot=(0, 0, 0), text=None):
        e = rbox(parent, pos, size, col, r=min(size) * 0.45, rotation=rot)
        if text:                                  # الكتابة المطبوعة تحت الزر (مثل الأجهزة الحقيقية)
            self.print_label(parent, text, (pos[0], pos[1] - size[1] * 0.5 - 0.011, pos[2] - size[2] * 0.5 + 0.004), 0.011)
        return st.add_control(e, action, label)

    def print_label(self, parent, text, pos, height, col=(70, 75, 82)):
        key = (text, col)
        if key not in self._labels:
            s = T.render(text, 30, col, True)
            d = DynTex(s.get_width() + 8, s.get_height() + 4)
            d.surf.blit(s, (4, 2))
            d.upload()
            self._labels[key] = (d, d.surf.get_width() / d.surf.get_height())
        d, ar = self._labels[key]
        e = Entity(parent=parent, model="quad", position=pos, scale=(height * ar, height), shader=unlit_shader,
                   color=color.white)
        textured(e, d)
        e.setTransparency(True)
        self.label_ents.append(e)
        return e

    def knob(self, st, parent, pos, radius, col, action, label, depth=0.03, text=None):
        if text:
            self.print_label(parent, text, (pos[0], pos[1] - radius - 0.012, pos[2] - 0.008), 0.011)
        e = Entity(parent=parent, position=pos)
        Entity(parent=e, model=Cylinder(20, radius=radius, height=depth), rotation_x=-90, color=rgb(*col))
        Entity(parent=e, model=Cylinder(20, radius=radius * 0.8, height=depth + 0.004), rotation_x=-90,
               color=rgb(*[max(0, c - 25) for c in col]))
        rbox(e, (0, radius * 0.55, -depth - 0.002), (radius * 0.18, radius * 0.6, 0.006), (245, 245, 245), r=0.002)
        st.add_control(e, action, label, kind="knob")
        e.collider = BoxCollider(e, center=Vec3(0, 0, -depth / 2), size=Vec3(radius * 2, radius * 2, depth))
        return e

    def wheels(self, parent, pts, r=0.045):
        for x, z in pts:
            box(parent, (x, r * 2 + 0.03, z), (0.025, 0.06, 0.025), (150, 155, 160))
            Entity(parent=parent, model=Cylinder(14, radius=r, height=0.035), position=(x - 0.0175, r, z),
                   rotation_z=90, color=rgb(35, 35, 38))

    # ------------------------------------------------------------ السرير والمريض
    def build_bed(self):
        R = self.root
        S = self.static
        bed = Entity(parent=R, position=(0, 0, 3.2))
        self.bed = bed
        metal = (180, 186, 194)
        # القاعدة والعجلات
        textured(rbox(bed, (0, 0.28, 0), (0.98, 0.07, 2.15), (255, 255, 255), r=0.02), TX.metal(), (2, 4))
        rbox(bed, (0, 0.17, 0), (0.62, 0.16, 1.5), (110, 116, 124), r=0.04)
        for z in (-0.5, 0.5):
            Entity(parent=bed, model=Cylinder(12, radius=0.03, height=0.14), position=(0, 0.17, z), color=rgb(150, 155, 160))
        for x in (-0.42, 0.42):
            for z in (-0.95, 0.95):
                box(bed, (x, 0.15, z), (0.035, 0.14, 0.035), (120, 125, 130))
        self.wheels(bed, [(-0.42, -0.95), (0.42, -0.95), (-0.42, 0.95), (0.42, 0.95)], 0.055)
        # الفرشة: جزء مسطح للرجلين وجزء مرفوع 30 درجة للظهر
        textured(rbox(bed, (0, 0.39, -0.45), (0.92, 0.14, 1.2), (255, 255, 255), r=0.05), TX.fabric((236, 240, 244), (226, 232, 238)), (1, 2))
        hinge = Entity(parent=bed, position=(0, 0.39, 0.15), rotation_x=-30)
        self.hinge = hinge
        textured(rbox(hinge, (0, 0, 0.47), (0.92, 0.14, 0.95), (255, 255, 255), r=0.05), TX.fabric((236, 240, 244), (226, 232, 238)), (1, 1))
        # لوحتي الرأس والرجلين (بلاستك مدوّر)
        rbox(bed, (0, 0.78, 1.1), (1.0, 0.72, 0.05), (110, 145, 172), r=0.025)
        rbox(bed, (0, 1.12, 1.1), (1.02, 0.07, 0.08), (85, 115, 140), r=0.03)
        rbox(bed, (0, 0.62, -1.1), (1.0, 0.45, 0.05), (110, 145, 172), r=0.025)
        rbox(bed, (0, 0.85, -1.1), (1.02, 0.06, 0.08), (85, 115, 140), r=0.028)
        # حواجز جانبية أنابيب معدنية مدوّرة
        for x in (-0.53, 0.53):
            pipe(bed, [(x, 0.46, -0.2), (x, 0.66, -0.15), (x, 0.66, 0.55), (x, 0.46, 0.62)], 0.014, metal)
            pipe(bed, [(x, 0.56, -0.17), (x, 0.56, 0.58)], 0.009, metal)
        # ريموت السرير معلّق على الحاجز بسلك حلزوني
        rbox(bed, (0.56, 0.5, 0.35), (0.03, 0.14, 0.06), (230, 232, 235), r=0.012)
        Entity(parent=bed, model=MS.coil(Vec3(0.56, 0.57, 0.35), Vec3(0.5, 0.3, 0.9), 0.008, 0.002, 18, 0.2), color=rgb(220, 222, 225))
        # ملف المريض معلّق على طرف السرير
        rbox(bed, (0.2, 0.68, -1.14), (0.24, 0.32, 0.015), (240, 240, 235), r=0.006)
        box(bed, (0.2, 0.83, -1.15), (0.08, 0.03, 0.02), (60, 60, 60))
        # مخدة
        textured(rbox(hinge, (0, 0.11, 0.8), (0.55, 0.11, 0.3), (255, 255, 255), r=0.05), TX.fabric((250, 250, 250), (240, 244, 248)), (1, 1))
        self.shadow((0, 3.2), 1.5, 2.6)

        # ---------------- المريض: شخصية واقعية نايمة على الظهر
        P = character("patient", parent=hinge, position=(0, 0.21, -0.92), rotation_x=90)
        self.patient = P
        # البطانية فوق الرجلين
        self.blanket = rbox(bed, (0, 0.6, -0.48), (0.86, 0.22, 1.16), (255, 255, 255), r=0.09)
        textured(self.blanket, TX.fabric((120, 175, 215), (106, 160, 205)), (2, 3))
        textured(rbox(bed, (0, 0.7, 0.08), (0.88, 0.035, 0.16), (255, 255, 255), r=0.016), TX.fabric((245, 248, 250), (235, 240, 245)), (1, 1))
        # أقطاب ECG على الصدر (إحداثيات النموذج: x يمين/يسار، y فوق، z −أمام)
        self.electrodes = []
        for p, c in (((0.085, 1.40, -0.112), (255, 255, 255)), ((-0.085, 1.40, -0.112), (30, 30, 30)),
                     ((-0.07, 1.16, -0.139), (210, 40, 40)), ((0.07, 1.16, -0.139), (40, 160, 70)),
                     ((0.0, 1.27, -0.145), (150, 110, 70))):
            e = Entity(parent=P, position=p)
            Entity(parent=e, model=Cylinder(14, radius=0.02, height=0.004), rotation_x=-90, color=rgb(245, 245, 240))
            Entity(parent=e, model="sphere", scale=0.008, z=-0.006, color=rgb(190, 195, 200))
            e.lead_color = c
            self.electrodes.append(e)
        # ملقط SpO2 على إصبع اليد
        self.spo2_clip = Entity(parent=P, position=(0.146, 0.53, -0.172))
        rbox(self.spo2_clip, (0, 0, 0), (0.035, 0.05, 0.03), (60, 60, 64), r=0.01)
        Entity(parent=self.spo2_clip, model="sphere", position=(0, 0.0, -0.016), scale=0.01, color=rgb(255, 40, 40), shader=unlit_shader)
        # كانيولا وريدية على ظهر اليد الثانية
        self.iv_site = Entity(parent=P, position=(-0.15, 0.6, -0.13))
        rbox(self.iv_site, (0, 0, 0), (0.035, 0.05, 0.012), (240, 245, 250), r=0.004)
        Entity(parent=self.iv_site, model="sphere", position=(0, 0.03, 0), scale=0.012, color=rgb(240, 200, 40))
        # أنبوب التنفس (بحالات جهاز التنفس) وقنية الأوكسجين (باقي الحالات)
        mouth = Vec3(0, 1.605, -0.135)
        self.et_tube = Entity(parent=P)
        pipe(self.et_tube, [mouth + Vec3(0, 0, 0.02), mouth + Vec3(0, 0.0, -0.05), mouth + Vec3(0, 0.03, -0.1)], 0.007, (235, 238, 242))
        rbox(self.et_tube, mouth + Vec3(0, 0, -0.012), (0.11, 0.018, 0.006), (245, 245, 250), r=0.003)      # لاصق التثبيت
        self.ypiece = self.wp(P, mouth + Vec3(0, 0.03, -0.11))
        self.cannula = Entity(parent=P)
        nose = Vec3(0, 1.645, -0.15)
        for sx in (-1, 1):
            pipe(self.cannula, [nose + Vec3(0.008 * sx, -0.012, 0.0), nose + Vec3(0.045 * sx, -0.03, 0.02),
                                Vec3(0.075 * sx, 1.66, -0.02), Vec3(0.08 * sx, 1.70, 0.03), Vec3(0.07 * sx, 1.62, 0.06),
                                Vec3(0.03 * sx, 1.5, 0.02)], 0.0035, (150, 215, 185))
        self.cannula_end = self.wp(P, (0, 1.48, 0.02))

    # ------------------------------------------------------------ الأجهزة
    def build_devices(self):
        R, S, st = self.root, self.static, self.stations
        plastic = (214, 218, 222)
        dark = (32, 35, 40)

        # ---- لوحة الغازات الطبية خلف راس المريض (قبل الأجهزة حتى نعرف مواقع المآخذ)
        rbox(S, (0, 1.5, ROOM_Z - 0.08), (2.7, 0.24, 0.07), (232, 234, 237), r=0.02)
        for x, c in ((-0.35, (40, 170, 80)), (-0.15, (30, 30, 30)), (0.05, (240, 200, 40)), (0.25, (40, 170, 80))):
            Entity(parent=S, model=Cylinder(16, radius=0.035, height=0.03), position=(x, 1.5, ROOM_Z - 0.115),
                   rotation_x=-90, color=rgb(*c))
        Entity(parent=S, model=Cylinder(16, radius=0.025, height=0.2), position=(0.25, 1.25, ROOM_Z - 0.15), color=rgb(215, 238, 222))
        Entity(parent=S, model=Cylinder(16, radius=0.03, height=0.04), position=(0.25, 1.45, ROOM_Z - 0.15), color=rgb(200, 200, 205))
        outlets = {}
        for x in (-1.1, -0.9, 0.9, 1.1):
            rbox(S, (x, 1.5, ROOM_Z - 0.12), (0.09, 0.11, 0.02), (250, 250, 250), r=0.008)
            box(S, (x, 1.5, ROOM_Z - 0.132), (0.035, 0.035, 0.006), (220, 40, 40))
            outlets[x] = Vec3(x, 1.48, ROOM_Z - 0.14)

        # ---- 1) شاشة المراقبة على ذراع متحرك بالحائط (يسار راس المريض)
        arm = Entity(parent=S, position=(-1.0, 0, ROOM_Z - 0.05))
        rbox(arm, (0, 2.0, -0.04), (0.12, 0.34, 0.06), (190, 194, 198), r=0.02)
        pipe(arm, [(0, 2.0, -0.07), (0, 2.0, -0.3), (0.05, 1.98, -0.48)], 0.028, (200, 204, 208))
        r = Entity(parent=R, position=(-1.0, 0, ROOM_Z - 0.58), rotation_y=22)
        rbox(r, (0, 1.95, 0.02), (0.78, 0.6, 0.1), plastic, r=0.035)
        rbox(r, (0, 1.95, 0.1), (0.5, 0.38, 0.08), (200, 204, 208), r=0.03)                # ظهر الجهاز
        rbox(r, (0, 1.99, -0.032), (0.68, 0.38, 0.012), dark, r=0.012)                     # إطار الشاشة
        st["monitor"] = Station("monitor", "شاشة مراقبة المريض", r, (0, 1.99, -0.04), 0.64,
                                (0, 2.255, -0.01), (-0.95, 0, 3.15), light_size=(0.34, 0.03, 0.07))
        m = st["monitor"]
        y = 1.72
        self.button(m, r, (-0.3, y, -0.035), (0.06, 0.035, 0.02), (245, 200, 40), "silence", "كتم الإنذار (Alarm Pause)", text="ALARM")
        self.button(m, r, (-0.22, y, -0.035), (0.06, 0.035, 0.02), (70, 130, 200), "freeze", "تجميد الشاشة (Freeze)", text="FREEZE")
        self.button(m, r, (-0.14, y, -0.035), (0.06, 0.035, 0.02), (140, 145, 150), "bright", "سطوع الشاشة", text="BRIGHT")
        self.knob(m, r, (0.24, y, -0.03), 0.026, (175, 180, 186), "gain", "حجم الموجة (Gain)", text="GAIN")
        self.button(m, r, (0.32, y, -0.035), (0.03, 0.03, 0.02), (40, 200, 90), "power", "زر التشغيل")
        # أسلاك المراقبة: كيبل رئيسي يتدلّى من الشاشة للسرير، وبعدين أسلاك الأقطاب الملونة
        out = self.wp(r, (-0.3, 1.7, 0.03))
        yoke = Vec3(-0.5, 0.68, 3.55)
        wire(S, [out, Vec3(-0.85, 0.95, 4.0), yoke], 0.0065, (55, 58, 62), sag=0.12)
        rbox(S, yoke, (0.05, 0.03, 0.08), (60, 62, 66), r=0.01)
        for e in self.electrodes:
            wire(S, [yoke, Vec3(-0.35, 0.75, 3.55), e.world_position], 0.0028, e.lead_color, sag=0.12)
        # سلك الـ SpO2
        wire(S, [self.wp(r, (-0.25, 1.7, 0.03)), Vec3(-0.6, 0.75, 3.4), Vec3(-0.15, 0.62, 2.75),
                 self.spo2_clip.world_position], 0.004, (40, 70, 140), sag=0.15)
        # كيبل الكهرباء للحائط
        wire(S, [self.wp(r, (0.2, 1.75, 0.12)), outlets[-1.1]], 0.005, (40, 40, 44), sag=0.25)

        # ---- 2) جهاز التنفس (يمين راس المريض)
        r = Entity(parent=R, position=(1.35, 0, 4.15), rotation_y=-28)
        rbox(r, (0, 0.12, 0), (0.64, 0.06, 0.64), (75, 80, 88), r=0.025)
        self.wheels(r, [(-0.27, -0.27), (0.27, -0.27), (-0.27, 0.27), (0.27, 0.27)])
        Entity(parent=r, model=Cylinder(16, radius=0.035, height=0.45), position=(0, 0.15, 0), color=rgb(165, 170, 176))
        textured(rbox(r, (0, 0.84, 0), (0.52, 0.56, 0.44), (255, 255, 255), r=0.04), TX.metal())
        rbox(r, (0, 0.98, -0.222), (0.38, 0.07, 0.012), (40, 140, 180), r=0.006, shader=unlit_shader)
        # منافذ الشهيق والزفير + جرّة المرطّب
        insp = self.wp(r, (-0.12, 0.74, -0.24))
        exp_ = self.wp(r, (0.12, 0.74, -0.24))
        for px in (-0.12, 0.12):
            Entity(parent=r, model=Cylinder(16, radius=0.03, height=0.05), position=(px, 0.74, -0.22), rotation_x=-90,
                   color=rgb(90, 160, 210))
        Entity(parent=r, model=Cylinder(18, radius=0.07, height=0.16), position=(-0.32, 0.6, -0.1),
               color=rgb(200, 225, 240, 200))
        h = Entity(parent=r, position=(0, 1.42, -0.05), rotation_x=-12)
        rbox(h, (0, 0, 0), (0.66, 0.5, 0.08), plastic, r=0.035)
        rbox(h, (0, 0.015, -0.036), (0.58, 0.32, 0.01), dark, r=0.01)
        st["vent"] = Station("vent", "جهاز التنفس الاصطناعي", h, (0, 0.015, -0.043), 0.54, (0, 0.27, -0.01),
                             (1.05, 0, 3.05), idle="vent", light_size=(0.3, 0.028, 0.06))
        v = st["vent"]
        y = -0.175
        self.button(v, h, (-0.27, y, -0.04), (0.055, 0.032, 0.02), (245, 200, 40), "silence", "كتم الإنذار (Alarm Pause)", text="ALARM")
        self.button(v, h, (-0.19, y, -0.04), (0.055, 0.032, 0.02), (70, 130, 200), "freeze", "تجميد الشاشة (Freeze)", text="FREEZE")
        self.button(v, h, (-0.11, y, -0.04), (0.055, 0.032, 0.02), (90, 190, 120), "o2", "أوكسجين 100% لدقيقتين", text="O2 100%")
        self.button(v, h, (-0.03, y, -0.04), (0.055, 0.032, 0.02), (140, 145, 150), "hold", "توقف شهيق (Insp. Hold)", text="HOLD")
        self.knob(v, h, (0.24, y + 0.01, -0.035), 0.04, (90, 160, 210), "gain", "حجم الموجة (Gain)", text="GAIN")
        # الخراطيم المضلعة لحد الـ Y-piece عند فم المريض
        yp = self.ypiece
        self.vent_hoses = [
            Entity(parent=R, model=MS.hose([insp, insp + Vec3(-0.2, 0.05, -0.15), Vec3(0.7, 0.92, 3.6),
                                            Vec3(0.3, 1.0, 3.75), yp + Vec3(0.05, 0.0, -0.03)], 0.019), color=rgb(190, 215, 232)),
            Entity(parent=R, model=MS.hose([exp_, exp_ + Vec3(-0.18, -0.05, -0.2), Vec3(0.75, 0.85, 3.5),
                                            Vec3(0.3, 0.95, 3.65), yp + Vec3(-0.0, -0.02, -0.04)], 0.019), color=rgb(160, 195, 222)),
            Entity(parent=R, model=MS.rounded_box(0.05, 0.05, 0.05, 0.02), position=yp, color=rgb(170, 200, 220)),
        ]
        wire(S, [self.wp(r, (0.2, 0.3, 0.2)), Vec3(1.2, 0.01, 4.6), Vec3(1.1, 0.01, 4.85), outlets[1.1]], 0.005, (40, 40, 44), sag=0.05)
        Entity(parent=S, model=MS.smooth_tube([self.wp(r, (-0.2, 0.9, 0.2)), Vec3(0.9, 1.3, 4.7), Vec3(0.25, 1.38, ROOM_Z - 0.16)], 0.007),
               color=rgb(240, 240, 240))       # خرطوم الأوكسجين من الحائط
        self.shadow((1.35, 4.15), 0.95, 0.95, 28)

        # ---- 3) عمود المغذي ومضخة التسريب (يمين السرير)
        r = Entity(parent=R, position=(0.95, 0, 2.55), rotation_y=40)
        Entity(parent=r, model=Cylinder(12, radius=0.014, height=2.0), position=(0, 0.06, 0), color=rgb(200, 204, 208))
        for a in range(0, 360, 72):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            pipe(r, [(0, 0.07, 0), (0.29 * ca, 0.05, -0.29 * sa)], 0.012, (95, 100, 108))
            self.wheels(r, [(0.3 * ca, -0.3 * sa)], 0.03)
        pipe(r, [(-0.2, 2.06, 0), (-0.2, 2.02, 0), (0, 2.02, 0), (0.2, 2.02, 0), (0.2, 2.06, 0)], 0.008, (200, 204, 208))
        # كيس المغذي (شفاف وبيه سائل)
        bag = rbox(r, (0.2, 1.8, 0), (0.15, 0.26, 0.04), (225, 238, 248, 150), r=0.018)
        bag.setTransparency(True)
        rbox(r, (0.2, 1.76, 0), (0.13, 0.17, 0.03), (205, 228, 245), r=0.014)
        rbox(r, (0.2, 1.85, -0.022), (0.1, 0.06, 0.004), (40, 110, 180), r=0.003)
        self.drip_chamber = Entity(parent=r, model=Cylinder(12, radius=0.016, height=0.09), position=(0.2, 1.57, 0),
                                   color=rgb(220, 235, 245, 160))
        self.drip_chamber.setTransparency(True)
        self.drop = ball(r, (0.2, 1.65, 0), 0.01, (120, 180, 255), shader=unlit_shader)
        # جسم المضخة
        rbox(r, (0, 1.2, -0.02), (0.3, 0.3, 0.18), (236, 232, 222), r=0.03)
        rbox(r, (0, 1.2, 0.07), (0.07, 0.12, 0.06), (150, 155, 160), r=0.01)            # المشبك على العمود
        rbox(r, (0, 1.283, -0.112), (0.27, 0.15, 0.008), dark, r=0.008)
        st["pump"] = Station("pump", "مضخة التسريب", r, (0, 1.283, -0.117), 0.25, (0, 1.37, -0.06),
                             (1.45, 0, 1.75), idle="pump", light_size=(0.14, 0.02, 0.05))
        p = st["pump"]
        y = 1.14
        self.button(p, r, (-0.09, y, -0.113), (0.045, 0.028, 0.016), (60, 180, 90), "pump_run", "تشغيل / إيقاف التسريب", text="RUN")
        self.button(p, r, (-0.03, y, -0.113), (0.045, 0.028, 0.016), (245, 200, 40), "silence", "كتم الإنذار (Alarm Pause)", text="ALARM")
        self.button(p, r, (0.03, y, -0.113), (0.045, 0.028, 0.016), (70, 130, 200), "freeze", "تجميد الشاشة (Freeze)", text="FREEZE")
        self.button(p, r, (0.09, y, -0.113), (0.045, 0.028, 0.016), (140, 145, 150), "bright", "سطوع الشاشة", text="BRIGHT")
        # خط المغذي: الكيس ← غرفة التقطير ← المضخة ← يتدلّى لحد يد المريض
        top = self.wp(r, (0.2, 1.52, 0))
        pin = self.wp(r, (0.14, 1.3, -0.04))
        pout = self.wp(r, (0.14, 1.08, -0.04))
        wire(S, [top, top + Vec3(0, -0.08, 0), pin], 0.0035, (238, 242, 246), sag=0.02)
        wire(S, [pout, pout + Vec3(0, -0.15, 0), Vec3(0.5, 0.62, 2.9), self.iv_site.world_position], 0.0035, (238, 242, 246), sag=0.18)
        wire(S, [self.wp(r, (-0.1, 1.15, 0.05)), self.wp(r, (0.0, 0.6, 0.0)), self.wp(r, (0.25, 0.01, 0.25)),
                 Vec3(0.9, 0.01, 4.8), outlets[0.9]], 0.005, (40, 40, 44), sag=0.04)
        self.shadow((0.95, 2.55), 0.8, 0.8)

        # ---- 4) عربة تخطيط القلب (يسار السرير)
        r = Entity(parent=R, position=(-1.7, 0, 2.3), rotation_y=55)
        textured(rbox(r, (0, 0.52, 0), (0.56, 0.76, 0.46), (255, 255, 255), r=0.03), TX.metal())
        for yy in (0.33, 0.58):
            rbox(r, (0, yy, -0.232), (0.5, 0.2, 0.012), (225, 228, 232), r=0.008)
            pipe(r, [(-0.08, yy + 0.05, -0.24), (-0.08, yy + 0.05, -0.255), (0.08, yy + 0.05, -0.255), (0.08, yy + 0.05, -0.24)],
                 0.006, (150, 155, 160))
        rbox(r, (0, 0.11, 0), (0.62, 0.06, 0.52), (75, 80, 88), r=0.02)
        self.wheels(r, [(-0.25, -0.2), (0.25, -0.2), (-0.25, 0.2), (0.25, 0.2)])
        pipe(r, [(-0.25, 0.9, 0.25), (-0.25, 1.0, 0.29), (0.25, 1.0, 0.29), (0.25, 0.9, 0.25)], 0.012, (160, 165, 170))  # مسكة
        h = Entity(parent=r, position=(0, 1.05, -0.02), rotation_x=-20)
        rbox(h, (0, 0, 0), (0.56, 0.36, 0.07), plastic, r=0.03)
        rbox(h, (0, 0.02, -0.031), (0.5, 0.27, 0.01), dark, r=0.008)
        st["ecg_cart"] = Station("ecg_cart", "جهاز تخطيط القلب", h, (0, 0.02, -0.037), 0.46, (0, 0.195, -0.01),
                                 (-1.05, 0, 1.6), light_size=(0.22, 0.022, 0.05))
        e = st["ecg_cart"]
        rbox(r, (0, 0.93, -0.05), (0.5, 0.05, 0.3), (225, 228, 232), r=0.015)              # الكيبورد
        for k, (col, act, lab) in enumerate([((245, 200, 40), "silence", "كتم الإنذار (Alarm Pause)"),
                                              ((70, 130, 200), "freeze", "تجميد الشاشة (Freeze)"),
                                              ((60, 180, 90), "print", "طباعة التخطيط"),
                                              ((140, 145, 150), "bright", "سطوع الشاشة")]):
            b = self.button(e, r, (-0.18 + k * 0.08, 0.958, -0.12), (0.06, 0.012, 0.045), col, act, lab)
            b.press = Vec3(0, -0.005, 0)
        self.knob(e, h, (0.2, -0.15, -0.032), 0.022, (175, 180, 186), "gain", "حجم الموجة (Gain)", text="GAIN")
        self.paper = Entity(parent=r, position=(0, 0.95, 0.12))
        textured(rbox(self.paper, (0, 0, 0), (0.22, 0.004, 0.01), (255, 255, 255), r=0.001), TX.fabric((250, 245, 245), (240, 200, 200)))
        self.paper_len = 0.01
        # السلك الحلزوني للأقطاب من العربة للسرير
        Entity(parent=S, model=MS.coil(self.wp(r, (0.2, 0.92, -0.2)), Vec3(-0.62, 0.6, 2.95), 0.012, 0.0035, 40, 0.25),
               color=rgb(230, 230, 232))
        wire(S, [Vec3(-0.62, 0.6, 2.95), Vec3(-0.4, 0.62, 3.1), self.electrodes[2].world_position], 0.0028, (210, 40, 40), sag=0.1)
        self.shadow((-1.7, 2.3), 0.85, 0.75, -55)

        # ---- 5) عربة الإنعاش وجهاز الصدمات (قرب الجدار اليمين)
        r = Entity(parent=R, position=(3.0, 0, 4.4))
        rbox(r, (0, 0.52, 0), (0.76, 0.82, 0.52), (200, 40, 45), r=0.03)
        for yy in (0.27, 0.47, 0.67):
            rbox(r, (0, yy, -0.262), (0.68, 0.16, 0.012), (220, 60, 60), r=0.01)
            pipe(r, [(-0.1, yy, -0.27), (-0.1, yy, -0.285), (0.1, yy, -0.285), (0.1, yy, -0.27)], 0.008, (235, 235, 235))
        rbox(r, (0, 0.11, 0), (0.8, 0.06, 0.56), (75, 80, 88), r=0.02)
        self.wheels(r, [(-0.32, -0.2), (0.32, -0.2), (-0.32, 0.2), (0.32, 0.2)])
        rbox(r, (0, 0.95, 0), (0.82, 0.05, 0.56), (60, 60, 65), r=0.02)
        rbox(r, (0, 1.12, 0.03), (0.52, 0.3, 0.34), (245, 200, 40), r=0.04)                 # جهاز الصدمات (أصفر)
        pipe(r, [(-0.18, 1.27, 0.12), (-0.18, 1.33, 0.12), (0.18, 1.33, 0.12), (0.18, 1.27, 0.12)], 0.014, (50, 50, 55))  # مسكة
        for sx in (-1, 1):                                                                     # المجاديف بمكانها
            rbox(r, (0.33 * sx, 1.04, -0.05), (0.11, 0.1, 0.2), (55, 55, 60), r=0.025)
            Entity(parent=r, model=MS.coil(Vec3(0.33 * sx, 1.04, 0.05), Vec3(0.2 * sx, 1.0, 0.18), 0.01, 0.003, 14, 0.4),
                   color=rgb(40, 40, 44))
        h = Entity(parent=r, position=(0, 1.44, -0.02), rotation_x=-12)
        rbox(h, (0, 0, 0), (0.48, 0.32, 0.06), dark, r=0.025)
        st["defib"] = Station("defib", "جهاز الصدمات (عربة الإنعاش)", h, (0, 0.01, -0.031), 0.4, (0, 0.175, -0.0),
                              (3.0, 0, 3.3), idle="defib", light_size=(0.2, 0.02, 0.05))
        d = st["defib"]
        d.view_drop = 0.13
        rbox(r, (0, 1.27, -0.0), (0.08, 0.1, 0.04), dark, r=0.01)
        self.knob(d, r, (-0.17, 1.12, -0.14), 0.045, (60, 60, 64), "energy", "اختيار الطاقة (جول)", depth=0.035, text="ENERGY")
        self.button(d, r, (0.05, 1.16, -0.142), (0.06, 0.04, 0.02), (250, 220, 60), "charge", "شحن (Charge)", text="CHARGE")
        self.button(d, r, (0.15, 1.16, -0.142), (0.06, 0.04, 0.02), (230, 80, 30), "shock", "صدمة (Shock)", text="SHOCK")
        self.button(d, r, (0.1, 1.07, -0.142), (0.1, 0.03, 0.02), (245, 245, 245), "silence", "كتم الإنذار (Alarm Pause)", text="ALARM")
        sign(R, "عربة الإنعاش", (3.0, 2.15, ROOM_Z - 0.07), 0.2, 0, bg=(200, 40, 45, 255), size=36, sub="CRASH CART")
        self.shadow((3.0, 4.4), 1.1, 0.8)

        self.colliders += [
            (-0.55, 0.55, 2.05, 4.35),        # السرير
            (1.05, 1.7, 3.85, 4.5),           # جهاز التنفس
            (0.75, 1.15, 2.35, 2.75),         # عمود المغذي
            (-2.05, -1.35, 2.0, 2.6),         # عربة التخطيط
            (2.6, 3.4, 4.1, 4.75),            # عربة الإنعاش
        ]

    # ------------------------------------------------------------ تفاصيل إضافية
    def build_extras(self):
        R = self.static
        # ---- سرير ثاني فارغ وستارة
        b2 = Entity(parent=R, position=(-4.3, 0, 3.2))
        textured(rbox(b2, (0, 0.28, 0), (0.98, 0.08, 2.15), (255, 255, 255)), TX.metal(), (2, 4))
        textured(rbox(b2, (0, 0.4, 0), (0.92, 0.16, 2.05), (255, 255, 255)), TX.fabric(), (1, 3))
        rbox(b2, (0, 0.5, 0.75), (0.55, 0.1, 0.3), (250, 250, 250))
        rbox(b2, (0, 0.5, -0.5), (0.85, 0.05, 0.5), (120, 175, 215))
        rbox(b2, (0, 0.75, 1.1), (1.02, 0.75, 0.06), (95, 130, 155))
        rbox(b2, (0, 0.6, -1.1), (1.02, 0.45, 0.06), (95, 130, 155))
        for x in (-0.42, 0.42):
            for z in (-0.95, 0.95):
                rbox(b2, (x, 0.12, z), (0.04, 0.16, 0.04), (110, 115, 120))
        m2 = Entity(parent=R, position=(-5.2, 0, ROOM_Z - 0.55), rotation_y=22)
        rbox(m2, (0, 1.95, 0), (0.6, 0.42, 0.1), (48, 54, 62))
        rbox(m2, (0, 1.95, -0.052), (0.54, 0.34, 0.005), (8, 10, 12))
        rbox(R, (-2.6, 2.7, 3.0), (0.04, 0.04, 4.0), (185, 185, 185))                         # سكة الستارة
        for i, z in enumerate((1.6, 2.15, 2.7, 3.25, 3.8, 4.35)):
            rbox(R, (-2.6 + (0.04 if i % 2 else -0.04), 1.55, z), (0.03, 2.2, 0.58), (130, 190, 200))
        self.colliders += [(-4.85, -3.75, 2.05, 4.35), (-2.7, -2.5, 1.3, 4.9)]

        # ---- محطة التمريض
        d = Entity(parent=R, position=(3.9, 0, -2.6))
        textured(rbox(d, (0, 0.74, 0), (2.2, 0.06, 0.8), (255, 255, 255)), TX.wood())
        rbox(d, (0, 0.38, 0.38), (2.2, 0.72, 0.04), (90, 120, 140))
        rbox(d, (-1.06, 0.38, 0), (0.04, 0.72, 0.8), (90, 120, 140))
        rbox(d, (1.06, 0.38, 0), (0.04, 0.72, 0.8), (90, 120, 140))
        rbox(d, (0, 1.05, 0.39), (2.2, 0.6, 0.04), (90, 120, 140))
        sign(self.root, "محطة التمريض", (3.9, 1.25, -2.236), 0.18, 180, bg=(30, 110, 140, 255), size=32)
        rbox(d, (-0.4, 1.0, 0.15), (0.5, 0.32, 0.03), (30, 30, 34))                        # كمبيوتر
        rbox(d, (-0.4, 1.0, 0.133), (0.46, 0.28, 0.005), (40, 90, 140), shader=unlit_shader)
        rbox(d, (-0.4, 0.8, 0.15), (0.06, 0.1, 0.05), (40, 40, 44))
        rbox(d, (-0.4, 0.775, -0.1), (0.45, 0.02, 0.15), (50, 50, 55))                     # كيبورد
        rbox(d, (0.45, 0.8, 0.0), (0.22, 0.06, 0.3), (240, 240, 240))                      # ملفات
        rbox(d, (0.48, 0.84, 0.0), (0.22, 0.02, 0.3), (120, 170, 220))
        cyl(d, (0.8, 0.77, -0.1), 0.04, 0.1, (250, 250, 250))                              # كوب چاي
        # كرسي
        c = Entity(parent=R, position=(3.6, 0, -3.25))
        rbox(c, (0, 0.45, 0), (0.45, 0.07, 0.45), (40, 60, 80))
        rbox(c, (0, 0.75, -0.22), (0.45, 0.5, 0.06), (40, 60, 80))
        cyl(c, (0, 0.05, 0), 0.03, 0.4, (90, 90, 95))
        self.colliders += [(2.75, 5.05, -3.05, -2.15), (3.3, 3.9, -3.55, -2.95)]

        # ---- الممرضة والدكتور (شخصيات واقعية)
        self.nurse = character("nurse", parent=self.root, position=(2.55, 0, -2.3), rotation_y=-140 + 180)
        self.shadow((2.55, -2.3), 0.7, 0.7)
        self.nurse_yaw = face_yaw((2.55, -2.3), (0.3, 2.0))     # تباوع على المريض
        self.nurse.rotation_y = self.nurse_yaw
        rbox(self.static, (3.35, 0.83, -2.75), (0.22, 0.012, 0.3), (240, 240, 235), r=0.004)       # ورقة على المكتب
        self.colliders += [(2.3, 2.8, -2.55, -2.05)]
        self.doctor = character("doctor", parent=self.root, position=(-2.15, 0, 0.75), rotation_y=-136)
        self.shadow((-2.15, 0.75), 0.75, 0.75)
        self.doctor_yaw = face_yaw((-2.15, 0.75), (0.0, 3.0))
        self.doctor.rotation_y = self.doctor_yaw
        self.colliders += [(-2.4, -1.9, 0.5, 1.0)]

        # ---- مغسلة ومعقم
        rbox(R, (-5.7, 0.85, -1.5), (0.5, 0.12, 0.7), (235, 238, 240))
        rbox(R, (-5.7, 0.45, -1.5), (0.45, 0.8, 0.6), (210, 215, 220))
        cyl(R, (-5.85, 0.9, -1.5), 0.015, 0.2, (200, 200, 205))
        rbox(R, (-5.75, 1.1, -1.5), (0.18, 0.02, 0.02), (200, 200, 205))
        rbox(R, (-5.93, 1.35, -0.95), (0.06, 0.25, 0.12), (240, 240, 240))
        rbox(R, (-5.9, 1.3, -0.95), (0.02, 0.06, 0.06), (60, 160, 220))
        sign(self.root, "اغسل إيدك قبل وبعد المريض", (-ROOM_X + 0.07, 1.85, -1.5), 0.16, -90, bg=(30, 120, 180, 255), size=32)
        self.colliders += [(-6, -5.4, -1.9, -1.1)]
        # ---- دواليب وحاوية نفايات
        textured(rbox(R, (-5.65, 0.5, 0.6), (0.6, 1.0, 1.6), (255, 255, 255)), TX.wood(), (2, 1))
        rbox(R, (-5.65, 2.0, 0.6), (0.5, 0.6, 1.6), (235, 238, 240))
        for z in (0.2, 1.0):
            rbox(R, (-5.34, 0.7, z), (0.02, 0.15, 0.03), (120, 125, 130))
        cyl(R, (5.6, 0, 3.3), 0.18, 0.5, (240, 200, 40))
        cyl(R, (5.2, 0, 3.3), 0.18, 0.5, (90, 90, 95))
        self.colliders += [(-6, -5.3, -0.25, 1.45), (4.95, 6, 3.05, 3.55)]
        # ---- كرسي زوار وساندة
        c = Entity(parent=R, position=(1.7, 0, 1.1), rotation_y=-30)
        rbox(c, (0, 0.45, 0), (0.5, 0.08, 0.5), (80, 120, 160))
        rbox(c, (0, 0.75, 0.22), (0.5, 0.55, 0.07), (80, 120, 160))
        for x in (-0.22, 0.22):
            for z in (-0.22, 0.22):
                rbox(c, (x, 0.22, z), (0.03, 0.45, 0.03), (90, 90, 95))
        self.colliders += [(1.4, 2.0, 0.8, 1.4)]

        # ---- ساعة حائط حقيقية فوق الباب
        clock = Entity(parent=self.root, position=(-3.5, 2.6, -ROOM_Z + 0.1), rotation_y=180)
        cface = DynTex(128, 128)
        s = cface.surf
        pygame.draw.circle(s, (250, 250, 250), (64, 64), 62)
        pygame.draw.circle(s, (40, 40, 40), (64, 64), 62, 4)
        for i in range(12):
            a = math.radians(i * 30)
            pygame.draw.line(s, (30, 30, 30), (64 + 50 * math.sin(a), 64 - 50 * math.cos(a)),
                             (64 + 57 * math.sin(a), 64 - 57 * math.cos(a)), 4 if i % 3 == 0 else 2)
        cface.upload()
        textured(Entity(parent=clock, model="quad", scale=0.42, shader=unlit_shader, color=color.white), cface)
        self.h_hand = Entity(parent=clock, z=-0.01)
        rbox(self.h_hand, (0, 0.06, 0), (0.025, 0.12, 0.005), (20, 20, 20), shader=unlit_shader)
        self.m_hand = Entity(parent=clock, z=-0.012)
        rbox(self.m_hand, (0, 0.085, 0), (0.016, 0.17, 0.005), (20, 20, 20), shader=unlit_shader)
        self.s_hand = Entity(parent=clock, z=-0.014)
        rbox(self.s_hand, (0, 0.08, 0), (0.006, 0.18, 0.004), (210, 30, 30), shader=unlit_shader)

        # ---- لوحة التوقيع واللوحة البيضاء
        sign(self.root, "تصميم وبرمجة: " + AUTHOR, (-1.6, 1.75, -ROOM_Z + 0.08), 0.3, 180,
             bg=(25, 35, 50, 255), size=40, sub="Emergency Engineer 3D — Python")
        wb = Entity(parent=self.root, position=(ROOM_X - 0.07, 1.75, -3.55), rotation_y=90)
        rbox(wb, (0, 0, 0), (1.8, 1.0, 0.03), (200, 200, 205))
        bd = DynTex(540, 300)
        s = bd.surf
        s.fill((252, 252, 250, 255))
        T.draw(s, "مناوبة اليوم", (520, 14), 34, (30, 90, 160), True, "right")
        T.draw(s, "المهندس المناوب: " + AUTHOR, (520, 70), 26, (20, 20, 20), True, "right")
        T.draw(s, "• فحص يومي لجهاز الصدمات", (520, 120), 22, (60, 60, 60), False, "right")
        T.draw(s, "• فحص السلامة الكهربائية للأجهزة", (520, 158), 22, (60, 60, 60), False, "right")
        T.draw(s, "• معايرة مضخات التسريب", (520, 196), 22, (60, 60, 60), False, "right")
        T.draw(s, "عالج المريض، مو الشاشة!", (520, 246), 24, (200, 40, 40), True, "right")
        bd.upload()
        textured(Entity(parent=wb, model="quad", z=-0.02, scale=(1.72, 0.92), shader=unlit_shader, color=color.white), bd)

    # ------------------------------------------------------------ الحركة
    def update(self, dt, case_id=None, fixed=True, phase=""):
        self.t += dt
        t = self.t
        # التنفس
        rr, amp = 14, 1.0
        if case_id == "wander":
            rr, amp = 24, 1.5
        if case_id == "vf" and not fixed:
            amp = 0.0
        if case_id == "leak" and not fixed:
            amp = 0.25
        if case_id == "highpaw" and not fixed:
            rr, amp = 20, 0.6
        k = 0.5 - 0.5 * math.cos(2 * math.pi * rr / 60.0 * t)
        self.patient.set_shader_input("breath", 0.014 * amp * k)
        # أنبوب التنفس أو قنية الأوكسجين
        vent = case_id in ("highpaw", "leak", "power")
        self.et_tube.enabled = vent
        self.cannula.enabled = not vent
        for hose in self.vent_hoses:
            hose.enabled = vent or case_id is None
        # لوحة الكهرباء: بحالة الانقطاع الوطنية طافية والمولّدة شغالة (ترمش وقت ما تشتغل)
        outage = case_id == "power"
        self.lamp_grid.color = rgb(60, 25, 25) if outage else rgb(40, 220, 70)
        on = outage and (fixed or int(t * 2) % 2 == 0)
        self.lamp_gen.color = rgb(255, 190, 30) if on else rgb(70, 60, 30)
        # التقطير
        flowing = not (case_id in ("occlusion", "air") and not fixed) and self.pump_running
        self.drop.enabled = flowing
        if flowing:
            c = (t % 1.4) / 1.4
            self.drop.y = 1.645 - 0.07 * c * c
        # ورق جهاز التخطيط يطلع شوية شوية وقت الطباعة
        if self.printing > 0:
            self.printing -= dt
            self.paper_len = min(0.35, self.paper_len + dt * 0.08)
            self.paper.scale_z = 1
            self.paper.children[0].scale_z = self.paper_len / 0.01
            self.paper.children[0].z = self.paper_len / 2
        # الممرضة تتحرك شوية
        self.nurse.rotation_y = self.nurse_yaw + 8 * math.sin(t * 0.25)
        self.doctor.rotation_y = self.doctor_yaw + 5 * math.sin(t * 0.2 + 1.0)
        # الساعة بالوقت الحقيقي
        now = datetime.datetime.now()
        self.s_hand.rotation_z = now.second * 6
        self.m_hand.rotation_z = now.minute * 6 + now.second * 0.1
        self.h_hand.rotation_z = (now.hour % 12) * 30 + now.minute * 0.5


def build_world():
    w = World()
    return w, w.stations, w.colliders
