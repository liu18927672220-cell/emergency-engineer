@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "main_3d.py" (
  echo.
  echo [!] main_3d.py not found. Please EXTRACT the whole zip first ^(Extract All^), then run this file from the extracted folder.
  echo [!] فك الضغط عن الملف كامل اول، وبعدين شغل الملف من داخل المجلد.
  echo.
  pause
  exit /b 1
)
set PY=
python --version >nul 2>nul && set PY=python
if not defined PY py -3 --version >nul 2>nul && set PY=py -3
if not defined PY (
  echo [!] Python is not installed. Install it from python.org and tick "Add Python to PATH".
  echo [!] ماكو Python. نصبه من python.org واشر على Add Python to PATH
  pause
  exit /b 1
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
  echo [!] The 3D version needs Python 3.10 or newer. Running the 2D version instead...
  echo [!] النسخة 3D تحتاج Python 3.10 او احدث. راح تشتغل النسخة 2D
  %PY% -m pip install --disable-pip-version-check pygame arabic-reshaper python-bidi
  %PY% main.py
  pause
  exit /b 0
)
echo Installing / checking libraries ... (first time needs internet)
%PY% -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo [!] Library install failed. Check your internet connection and try again.
  echo [!] فشل تنصيب المكتبات. تأكد من الانترنت وعيد المحاولة
  pause
  exit /b 1
)
%PY% main_3d.py %*
if errorlevel 1 (
  echo.
  echo [!] If the game was slow or crashed, try:  run_3d_windows.bat --window --low
  echo [!] اذا علگت او كانت بطيئة جرب تشغيلها بنافذة وجودة منخفضة
)
pause
