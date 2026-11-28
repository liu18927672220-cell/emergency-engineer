"""
مهندس الطوارئ — النسخة ثلاثية الأبعاد (3D)

التشغيل:
    pip install -r requirements.txt
    python main_3d.py            (ملء الشاشة، 60 فريم)
    python main_3d.py --window   (نافذة)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game3d.app3d import App3D  # noqa: E402

if __name__ == "__main__":
    App3D(fullscreen="--window" not in sys.argv).run()
