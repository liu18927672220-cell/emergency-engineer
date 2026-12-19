# -*- mode: python ; coding: utf-8 -*-
"""
يبني برنامج الكمبيوتر الجاهز: ملف CalibrationWorkshop.exe واحد، ما يحتاج Python ولا إنترنت.
الأمر:  pyinstaller windows/CalibrationWorkshop.spec
تصميم وبرمجة: عبدالله خماس Nix
"""
import os
from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
NAME = "CalibrationWorkshop"

a = Analysis(
    [os.path.join(SPECPATH, "play.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "assets", "fonts"), os.path.join("assets", "fonts"))],
    hiddenimports=collect_submodules("game") + collect_submodules("arabic_reshaper") + collect_submodules("bidi"),
    excludes=["test", "lib2to3", "IPython", "matplotlib", "scipy", "pandas", "numpy", "PIL", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

ver = os.path.join(workpath, "version_info.txt")
with open(ver, "w", encoding="utf-8") as f:
    f.write("""VSVersionInfo(
  ffi=FixedFileInfo(filevers=(1, 0, 0, 0), prodvers=(1, 0, 0, 0), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'عبدالله خماس Nix'),
      StringStruct('FileDescription', 'Calibration Workshop - medical device calibration simulator'),
      StringStruct('FileVersion', '1.0.0'),
      StringStruct('InternalName', 'CalibrationWorkshop'),
      StringStruct('LegalCopyright', 'عبدالله خماس Nix'),
      StringStruct('OriginalFilename', 'CalibrationWorkshop.exe'),
      StringStruct('ProductName', 'Calibration Workshop'),
      StringStruct('ProductVersion', '1.0.0')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)""")

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name=NAME,
    console=False,
    icon=os.path.join(SPECPATH, "icon.ico"),
    version=ver,
    upx=False,
    runtime_tmpdir=None,
)
