"""
أصوات اللعبة مولّدة رياضياً (بدون ملفات صوت): نغمة النبض، الإنذار، صح/خطأ.
إذا ما كان بالجهاز كارت صوت، اللعبة تشتغل بدون صوت.
"""
import math
from array import array
import pygame

RATE = 22050


class Sound:
    def __init__(self):
        self.ok = False
        self.muted = False
        self.snd = {}
        try:
            pygame.mixer.init(RATE, -16, 1, 512)
            _, _, self.ch = pygame.mixer.get_init()
            self.snd["beat"] = self._tone([(880, 0.07)], 0.25)
            self.snd["alarm"] = self._tone([(980, 0.12), (0, 0.06), (980, 0.12), (0, 0.06), (980, 0.12)], 0.22)
            self.snd["ok"] = self._tone([(660, 0.09), (880, 0.09), (1175, 0.16)], 0.3)
            self.snd["bad"] = self._tone([(220, 0.25)], 0.3, square=True)
            self.snd["click"] = self._tone([(1500, 0.02)], 0.15)
            self.ok = True
        except Exception:
            self.ok = False

    def _tone(self, parts, vol, square=False):
        buf = array("h")
        for f, dur in parts:
            n = int(RATE * dur)
            for i in range(n):
                env = min(1.0, i / 200.0, (n - i) / 200.0)
                if f == 0:
                    v = 0.0
                else:
                    v = math.sin(2 * math.pi * f * i / RATE)
                    if square:
                        v = 1.0 if v > 0 else -1.0
                s = int(32767 * vol * env * v)
                for _ in range(self.ch):
                    buf.append(s)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, name):
        if self.ok and not self.muted and name in self.snd:
            self.snd[name].play()

    def toggle(self):
        self.muted = not self.muted
        if self.muted and self.ok:
            pygame.mixer.stop()
