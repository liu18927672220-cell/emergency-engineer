# -*- mode: python ; coding: utf-8 -*-
"""
يبني برنامج الكمبيوتر الجاهز (ملف exe واحد، ما يحتاج Python ولا إنترنت).
    EE_TARGET=3d  →  EmergencyEngineer3D.exe  (3D، وإذا كارت الشاشة ما يدعمها تشتغل 2D)
    EE_TARGET=2d  →  EmergencyEngineer2D.exe  (2D خفيف، يشتغل حتى على الحاسبات القديمة)
الأمر:  pyinstaller windows/EmergencyEngineer.spec
تصميم وبرمجة: عبدالله خماس Nix
"""
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

TARGET = os.environ.get("EE_TARGET", "3d")
ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
NAME = "EmergencyEngineer3D" if TARGET == "3d" else "EmergencyEngineer2D"

datas = [(os.path.join(ROOT, "assets", "fonts"), os.path.join("assets", "fonts"))]
binaries = []
hidden = collect_submodules("game") + collect_submodules("arabic_reshaper") + collect_submodules("bidi")
excludes = ["test", "lib2to3", "IPython", "matplotlib", "scipy", "pandas"]

# مكتبات Panda3D اللي ما نحتاجها (فيزياء، فيديو، DirectX...) حتى يصغر البرنامج ويفتح أسرع
DROP = ("cgd3d", "assimp", "ffmpeg", "avcodec", "avformat", "avutil", "swresample",
        "swscale", "bullet", "pandaode", "p3vrpn", "p3vision", "pandadx9", "tinydisplay", "pandaai", "opencv")


def keep(path):
    n = os.path.basename(path).lower()
    return not any(k in n for k in DROP)


if TARGET == "3d":
    datas += [(os.path.join(ROOT, "assets", "models"), os.path.join("assets", "models"))]
    datas += collect_data_files("ursina") + collect_data_files("panda3d")
    binaries += [b for b in collect_dynamic_libs("panda3d") if keep(b[0])]
    skip = ("ursina.editor", "ursina.scripts", "ursina.build", "ursina.networking", "ursina.mesh_exporter",
            "ursina.cmd_tool_maker")
    hidden += collect_submodules("game3d") + collect_submodules("gltf") + collect_submodules("screeninfo")
    hidden += collect_submodules("ursina", filter=lambda n: not n.startswith(skip))
    hidden += ["panda3d.core", "panda3d.direct", "panda3d.physics", "panda3d.fx", "panda3d.egg"]
    excludes += ["panda3d.bullet", "panda3d.ode", "panda3d.vrpn", "panda3d.vision", "panda3d.ai"]
else:
    excludes += ["game3d", "ursina", "panda3d", "direct", "gltf", "PIL", "numpy", "screeninfo", "pyperclip"]

a = Analysis(
    [os.path.join(SPECPATH, "play.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=excludes,
    noarchive=False,
)
a.binaries = [b for b in a.binaries if keep(b[0]) and keep(b[1])]
pyz = PYZ(a.pure)

# معلومات البرنامج (تبين من Properties بالويندوز)
ver = os.path.join(workpath, "version_info.txt")
with open(ver, "w", encoding="utf-8") as f:
    f.write("""VSVersionInfo(
  ffi=FixedFileInfo(filevers=(1, 0, 0, 0), prodvers=(1, 0, 0, 0), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Abdullah Khammas Nix'),
      StringStruct('FileDescription', 'Emergency Engineer - medical device fault simulator'),
      StringStruct('FileVersion', '1.0.0'),
      StringStruct('InternalName', '%(n)s'),
      StringStruct('LegalCopyright', 'Abdullah Khammas Nix'),
      StringStruct('OriginalFilename', '%(n)s.exe'),
      StringStruct('ProductName', 'Emergency Engineer'),
      StringStruct('ProductVersion', '1.0.0')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)""" % {"n": NAME})

extra = []
if sys.platform == "win32":
    splash = Splash(os.path.join(SPECPATH, "splash.png"), binaries=a.binaries, datas=a.datas,
                    text_pos=None)
    extra = [splash, splash.binaries]

exe = EXE(
    pyz,
    a.scripts,
    *extra,
    a.binaries,
    a.datas,
    [],
    name=NAME,
    console=False,
    icon=os.path.join(SPECPATH, "icon.ico"),
    version=ver if sys.platform == "win32" else None,
    upx=False,
    runtime_tmpdir=None,
)
