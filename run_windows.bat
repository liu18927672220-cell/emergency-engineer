@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "main.py" (
  echo.
  echo [!] main.py not found. Please EXTRACT the whole zip first ^(Extract All^), then run run_windows.bat from the extracted folder.
  echo [!] فك الضغط عن الملف كامل اول، وبعدين شغل run_windows.bat من داخل المجلد.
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
%PY% -m pip install --disable-pip-version-check pygame arabic-reshaper python-bidi
%PY% main.py
pause
