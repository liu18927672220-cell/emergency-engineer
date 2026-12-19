"""عناصر الواجهة: الأزرار، لوحات العرض، وشريط الوقت."""
import math
import pygame
from . import text as T

BG = (14, 20, 28)
PANEL = (24, 33, 45)
PANEL2 = (30, 42, 57)
BORDER = (52, 68, 88)
TXT = (228, 233, 240)
DIM = (140, 155, 175)
ACCENT = (64, 196, 255)
OK = (60, 220, 130)
BAD = (255, 85, 85)
WARN = (255, 190, 60)


def panel(surf, rect, color=PANEL, border=BORDER, radius=10):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surf, border, rect, 1, border_radius=radius)


class Button:
    def __init__(self, rect, label, action, key=None, style="normal", size=18, enabled=True):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.action = action
        self.key = key            # رقم الاختصار من الكيبورد
        self.style = style
        self.size = size
        self.enabled = enabled
        self.hover = False
        self.flash = 0.0          # وميض بعد الضغط (أحمر للخطأ)

    def colors(self):
        base = {"normal": (38, 54, 74), "primary": (20, 110, 170), "danger": (150, 40, 40),
                "ok": (25, 120, 70)}[self.style]
        if not self.enabled:
            return (30, 36, 44), (95, 105, 118)
        if self.hover:
            base = tuple(min(255, c + 28) for c in base)
        return base, TXT

    def draw(self, surf):
        bg, fg = self.colors()
        if self.flash > 0:
            k = min(1.0, self.flash)
            bg = tuple(int(b * (1 - k) + r * k) for b, r in zip(bg, (190, 40, 40)))
        pygame.draw.rect(surf, bg, self.rect, border_radius=8)
        pygame.draw.rect(surf, BORDER if not self.hover else ACCENT, self.rect, 1, border_radius=8)
        pad_r = 14
        if self.key is not None:
            badge = pygame.Rect(0, 0, 26, 26)
            badge.midright = (self.rect.right - 10, self.rect.centery)
            pygame.draw.rect(surf, (0, 0, 0, 0), badge)
            pygame.draw.rect(surf, (12, 18, 26), badge, border_radius=6)
            T.draw(surf, str(self.key), badge.center, 16, ACCENT, True, "center", "middle")
            pad_r = 46
        area_w = self.rect.width - pad_r - 12
        lines = T.wrap(self.label, self.size, area_w)
        lh = int(self.size * 1.35)
        y = self.rect.centery - (len(lines) - 1) * lh / 2
        for ln in lines:
            if self.key is None:
                T.draw(surf, ln, (self.rect.centerx, y), self.size, fg, self.style != "normal", "center", "middle")
            else:
                T.draw(surf, ln, (self.rect.right - pad_r, y), self.size, fg, False, "right", "middle")
            y += lh

    def update(self, dt, mouse):
        self.hover = self.enabled and self.rect.collidepoint(mouse)
        if self.flash > 0:
            self.flash -= dt * 2

    def handle(self, ev):
        if not self.enabled:
            return False
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos):
            self.action()
            return True
        if ev.type == pygame.KEYDOWN and self.key is not None:
            if ev.unicode == str(self.key) or ev.key == getattr(pygame, "K_KP%d" % self.key, -1):
                self.action()
                return True
        return False


def bar(surf, rect, frac, label):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, (10, 14, 20), rect, border_radius=7)
    frac = max(0.0, min(1.0, frac))
    col = OK if frac > 0.6 else (WARN if frac > 0.3 else BAD)
    fill = rect.copy()
    fill.width = int(rect.width * frac)
    fill.right = rect.right          # الشريط يمتلئ من اليمين (اتجاه عربي)
    if fill.width > 0:
        pygame.draw.rect(surf, col, fill, border_radius=7)
    pygame.draw.rect(surf, BORDER, rect, 1, border_radius=7)
    T.draw(surf, label, rect.center, 16, (255, 255, 255), True, "center", "middle")


def pulse(t, speed=3.0):
    return 0.5 + 0.5 * math.sin(t * speed * 2 * math.pi)
