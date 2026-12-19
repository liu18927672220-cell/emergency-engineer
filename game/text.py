"""
عرض النصوص العربية في pygame.

pygame لا يدعم الكتابة من اليمين لليسار ولا وصل الحروف العربية،
لذلك نستخدم:
  - arabic_reshaper : لتحويل الحروف إلى أشكالها الموصولة (أول/وسط/آخر الكلمة)
  - python-bidi     : لترتيب النص بصرياً من اليمين لليسار
ثم نرسم الحروف العربية بخط Noto Sans Arabic، والحروف اللاتينية والأرقام بخط DejaVu Sans.
"""
import os
import re
import pygame
import arabic_reshaper

try:  # الخوارزمية الكاملة (تعكس الأقواس بشكل صحيح)
    from bidi.algorithm import get_display
except ImportError:
    from bidi import get_display

_BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
_AR = {False: os.path.join(_BASE, "NotoSansArabic-Regular.ttf"),
       True: os.path.join(_BASE, "NotoSansArabic-Bold.ttf")}
_LAT = {False: os.path.join(_BASE, "DejaVuSans.ttf"),
        True: os.path.join(_BASE, "DejaVuSans-Bold.ttf")}

_reshaper = arabic_reshaper.ArabicReshaper(configuration={"delete_harakat": False})
_font_cache = {}
_surf_cache = {}


def _is_arabic(ch):
    o = ord(ch)
    return (o == 0x200C or 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or
            0x08A0 <= o <= 0x08FF or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF)


def _fonts(size, bold):
    key = (size, bold)
    if key not in _font_cache:
        _font_cache[key] = (pygame.font.Font(_AR[bold], size),
                            pygame.font.Font(_LAT[bold], int(size * 0.86)))
    return _font_cache[key]


_NUM_UNIT = re.compile(r"(?<![\w.±\u200e])(\d[\d.]*\s?[A-Za-zµΩ°])")
_LAMS = set(range(0xFEDD, 0xFEE1))
_ALEFS = set(range(0xFE81, 0xFE89)) | {0xFE8D, 0xFE8E}


def visual(text):
    """تحويل نص منطقي إلى ترتيب بصري جاهز للرسم."""
    # علامة ± قبل الرقم تنقلب بالنص العربي (تطلع 3±)، فنحط قبلها علامة اتجاه LRM غير مرئية
    text = text.replace("±", "\u200e±")
    # ونفس الشي للرقم ووحدته الإنكليزية (50 µA تطلع µA 50)
    text = _NUM_UNIT.sub("\u200e\\1", text)
    # النص اللي بيه عربي اتجاهه دائماً من اليمين، حتى لو يبدي برقم أو كلمة إنكليزية
    rtl = any(_is_arabic(ch) for ch in text)
    v = get_display(_reshaper.reshape(text), base_dir="R" if rtl else None)
    v = v.replace("\u200e", "").replace("\u200f", "")
    # بعد قلب الاتجاه يصير (لام ثم ألف) متجاورين، وبعض مكتبات الرسم تدمجهم بالغلط
    # إلى "لا". نضيف فاصل غير مرئي (ZWNJ) بينهم حتى نمنع هذا الدمج.
    out = []
    for i, ch in enumerate(v):
        out.append(ch)
        if ord(ch) in _LAMS and i + 1 < len(v) and ord(v[i + 1]) in _ALEFS:
            out.append("\u200c")
    return "".join(out)


def render(text, size=20, color=(230, 230, 230), bold=False):
    """يرجّع Surface فيه النص (عربي أو مختلط) مرسوم بشكل صحيح."""
    key = (text, size, tuple(color), bold)
    s = _surf_cache.get(key)
    if s is not None:
        return s
    ar_font, lat_font = _fonts(size, bold)
    vis = visual(text) if text else " "

    # تقسيم النص إلى مقاطع: عربي / غير عربي (الفراغ يتبع المقطع السابق)
    runs = []
    for ch in vis:
        kind = "a" if _is_arabic(ch) else ("s" if ch == " " else "l")
        if kind == "s":
            kind = runs[-1][0] if runs else "a"
        if runs and runs[-1][0] == kind:
            runs[-1][1] += ch
        else:
            runs.append([kind, ch])

    pieces = []
    for kind, chunk in runs:
        f = ar_font if kind == "a" else lat_font
        pieces.append((f, f.render(chunk, True, color)))

    asc = max(f.get_ascent() for f, _ in pieces)
    desc = max(-f.get_descent() for f, _ in pieces)
    w = sum(p.get_width() for _, p in pieces)
    s = pygame.Surface((max(1, w), asc + desc), pygame.SRCALPHA)
    x = 0
    for f, p in pieces:
        s.blit(p, (x, asc - f.get_ascent()))
        x += p.get_width()
    if len(_surf_cache) > 3000:
        _surf_cache.clear()
    _surf_cache[key] = s
    return s


def width(text, size=20, bold=False):
    return render(text, size, (255, 255, 255), bold).get_width()


def wrap(text, size, max_w, bold=False):
    """تقسيم النص إلى أسطر حسب العرض المتاح (يحترم \\n)."""
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            if cur and width(test, size, bold) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = test
        lines.append(cur)
    return lines


def draw(surface, text, pos, size=20, color=(230, 230, 230), bold=False, align="right", valign="top"):
    """رسم سطر واحد. pos هو نقطة المحاذاة (يمين/وسط/يسار) من الأعلى أو من المنتصف."""
    s = render(text, size, color, bold)
    x, y = pos
    if valign == "middle":
        y -= s.get_height() // 2
    if align == "right":
        x -= s.get_width()
    elif align == "center":
        x -= s.get_width() // 2
    surface.blit(s, (x, y))
    return s.get_rect(topleft=(x, y))


def draw_block(surface, text, rect, size=20, color=(230, 230, 230), bold=False,
               align="right", line_gap=1.45):
    """رسم فقرة داخل مستطيل مع التفاف الأسطر. يرجّع ارتفاع النص المرسوم."""
    rect = pygame.Rect(rect)
    lines = wrap(text, size, rect.width, bold)
    lh = int(size * line_gap)
    y = rect.top
    for ln in lines:
        if align == "right":
            draw(surface, ln, (rect.right, y), size, color, bold, "right")
        elif align == "center":
            draw(surface, ln, (rect.centerx, y), size, color, bold, "center")
        else:
            draw(surface, ln, (rect.left, y), size, color, bold, "left")
        y += lh
    return y - rect.top


def block_height(text, size, max_w, bold=False, line_gap=1.45):
    return len(wrap(text, size, max_w, bold)) * int(size * line_gap)
