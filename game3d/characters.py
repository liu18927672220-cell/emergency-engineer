"""
تحميل الشخصيات الواقعية (الممرضة، الدكتور، المريض).

الشخصيات من مكتبة Microsoft Rocketbox: شخصيات بشرية واقعية مسوّاة أصلاً ببرنامج 3ds Max
وبترخيص MIT المجاني (ملف الترخيص بمجلد assets/models).
حوّلناها من FBX لصيغة glTF (ملف .glb) وثبّتنا وضعيتها (واگف / نايم على السرير)، وصغّرنا التكستشرات
حتى تكون خفيفة. Python تقراها مباشرة عن طريق مكتبة panda3d-gltf اللي تجي ويه ursina.
"""
import os
from panda3d.core import NodePath, TransparencyAttrib
from ursina import Entity

from .shading import char_shader

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models")
_cache = {}


def _load(name):
    if name not in _cache:
        import gltf
        settings = gltf.GltfSettings()
        settings.no_srgb = True
        node = gltf.load_model(os.path.join(_DIR, name + ".glb"), gltf_settings=settings)
        np = NodePath(node)
        np.clearTransparency()
        np.setTransparency(TransparencyAttrib.MNone)
        np.setTwoSided(True)
        np.flattenStrong()
        _cache[name] = np
    return _cache[name]


def character(name, parent=None, **kw):
    """يرجع Entity بيه الشخصية. إحداثيات النموذج: الرجلين على الأرض والوجه باتجاه −z."""
    e = Entity(parent=parent, **kw)
    e.shader = char_shader
    _load(name).instanceTo(e)
    e.set_shader_input("breath", 0.0)
    e.set_shader_input("chest", (0.0, -0.1, 1.25))
    return e


def available():
    return all(os.path.exists(os.path.join(_DIR, n + ".glb")) for n in ("nurse", "doctor", "patient"))
