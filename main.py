"""
ورشة المعايرة — Calibration Workshop
لعبة محاكاة لمعايرة وفحص سلامة الأجهزة الطبية (الصيانة الوقائية).

التشغيل:
    pip install -r requirements.txt
    python main.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game.app import App  # noqa: E402

if __name__ == "__main__":
    App().run()
