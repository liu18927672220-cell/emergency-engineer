"""
مهندس الطوارئ — نسخة المتصفح (تشتغل على الموبايل والتابلت وأي كمبيوتر)
نفس كود Python للنسخة 2D، يتحول لـ WebAssembly بأداة pygbag.
تصميم وبرمجة: عبدالله خماس Nix
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402
from game.app import App  # noqa: E402


async def main():
    app = App(web=True)
    while app.running:
        dt = min(0.05, app.clock.tick(60) / 1000.0)
        app.step(dt, pygame.event.get())
        pygame.display.flip()
        await asyncio.sleep(0)       # نرجع التحكم للمتصفح كل فريم


asyncio.run(main())
