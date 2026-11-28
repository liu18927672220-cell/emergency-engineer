"""
تكستشرات مولّدة بالكود (pygame) بدل ملفات صور: بلاط، طلاء جدران، سقف، قماش، خشب، معدن.
كلها تنعمل مرة وحدة وقت التشغيل، فما نحتاج أي ملف صور خارجي.
"""
import math
import random
import pygame
from .dyntex import DynTex

_cache = {}


def _noise(s, n, colors, size=(1, 3)):
    w, h = s.get_size()
    rnd = random.Random(7)
    for _ in range(n):
        c = rnd.choice(colors)
        r = rnd.randint(*size)
        s.fill(c, (rnd.randrange(w), rnd.randrange(h), r, r))


def _make(name, w, h, painter):
    if name not in _cache:
        d = DynTex(w, h, mipmap=True)
        painter(d.surf)
        d.upload()
        _cache[name] = d
    return _cache[name]


def floor():
    def p(s):
        s.fill((216, 221, 223, 255))
        _noise(s, 6000, [(208, 213, 216, 255), (224, 228, 230, 255), (204, 210, 214, 255)], (1, 2))
        for i in range(0, 257, 128):
            pygame.draw.line(s, (165, 172, 178, 255), (i, 0), (i, 256), 2)
            pygame.draw.line(s, (165, 172, 178, 255), (0, i), (256, i), 2)
    return _make("floor", 256, 256, p)


def wall():
    def p(s):
        s.fill((255, 255, 255, 255))
        _noise(s, 3000, [(250, 251, 251, 255), (247, 248, 248, 255)], (1, 2))
    return _make("wall", 128, 128, p)


def ceiling():
    def p(s):
        s.fill((246, 246, 244, 255))
        _noise(s, 2500, [(225, 225, 222, 255), (235, 235, 232, 255)], (1, 2))
        pygame.draw.rect(s, (205, 205, 200, 255), (0, 0, 128, 128), 2)
    return _make("ceiling", 128, 128, p)


def fabric(base=(255, 255, 255), stripe=(230, 236, 240)):
    key = "fabric%s%s" % (base, stripe)

    def p(s):
        s.fill(base + (255,))
        for y in range(0, 128, 16):
            s.fill(stripe + (255,), (0, y, 128, 6))
        _noise(s, 1500, [tuple(max(0, c - 12) for c in base) + (255,)], (1, 1))
    return _make(key, 128, 128, p)


def gown():
    def p(s):
        s.fill((150, 196, 225, 255))
        for y in range(4, 64, 12):
            for x in range(4 + (y // 12 % 2) * 6, 64, 12):
                pygame.draw.circle(s, (230, 240, 250, 255), (x, y), 2)
    return _make("gown", 64, 64, p)


def wood():
    def p(s):
        w, h = s.get_size()
        for y in range(h):
            k = 0.5 + 0.5 * math.sin(y * 0.35 + 3 * math.sin(y * 0.05))
            c = (int(150 + 40 * k), int(105 + 30 * k), int(70 + 20 * k), 255)
            s.fill(c, (0, y, w, 1))
    return _make("wood", 64, 128, p)


def metal():
    def p(s):
        s.fill((200, 205, 210, 255))
        rnd = random.Random(3)
        for y in range(128):
            v = rnd.randint(-10, 10)
            s.fill((200 + v, 205 + v, 210 + v, 255), (0, y, 128, 1))
    return _make("metal", 128, 128, p)
