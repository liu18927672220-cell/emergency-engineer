"""
تكستشر ديناميكي: نرسم بـ pygame على Surface عادي، وبعدين نرفعه لكارت الشاشة كتكستشر
حتى يظهر داخل العالم الثلاثي الأبعاد (شاشات الأجهزة) أو فوق المشهد (الواجهة العربية).

سر السرعة: ذاكرة pygame (على الأجهزة العادية) مرتبة BGRA، ونفس الترتيب اللي يريده Panda3D.
فننسخ البايتات مباشرة بدون أي تحويل (أقل من 1 ملي ثانية لصورة 1280×720)،
والصورة تطلع مقلوبة عمودياً فنقلبها بإحداثيات التكستشر (texture_scale = 1, -1).
"""
import sys
import pygame
from panda3d.core import Texture as PTexture, SamplerState
from ursina import Texture

_FAST_MASKS = (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)


class DynTex:
    def __init__(self, w, h, alpha=True, mipmap=False):
        self.w, self.h = w, h
        self.surf = pygame.Surface((w, h), pygame.SRCALPHA)  # دائماً RGBA حتى تكون الشفافية صحيحة
        self.fast = (sys.byteorder == "little" and self.surf.get_masks() == _FAST_MASKS
                     and self.surf.get_pitch() == w * 4)
        self.ptex = PTexture("dyn")
        self.ptex.setup2dTexture(w, h, PTexture.T_unsigned_byte, PTexture.F_rgba8)
        self.ptex.setMinfilter(SamplerState.FT_linear_mipmap_linear if mipmap else SamplerState.FT_linear)
        self.ptex.setMagfilter(SamplerState.FT_linear)
        if mipmap:
            self.ptex.setAnisotropicDegree(4)
            self.ptex.setWrapU(SamplerState.WM_repeat)
            self.ptex.setWrapV(SamplerState.WM_repeat)
        else:
            self.ptex.setWrapU(SamplerState.WM_clamp)
            self.ptex.setWrapV(SamplerState.WM_clamp)
        self.texture = Texture(self.ptex)
        self.upload()

    def upload(self):
        if self.fast:
            data = self.surf.get_buffer().raw
        else:
            data = pygame.image.tobytes(self.surf, "BGRA", False) if hasattr(pygame.image, "tobytes") \
                else pygame.image.tostring(self.surf, "BGRA", False)
        self.ptex.modifyRamImage().setData(data)

    @staticmethod
    def apply(entity, tex, repeat=(1, 1)):
        """ركّب التكستشر على Entity مع قلب عمودي (لأن بايتات pygame تبدأ من الأعلى)."""
        entity.texture = tex.texture
        entity.texture_scale = (repeat[0], -repeat[1])
        entity.texture_offset = (0, repeat[1])
