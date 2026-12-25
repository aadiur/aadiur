#!/usr/bin/env python3
"""Makes the smooth animated cassette label (assets/reels-*.webp). Run it by hand after a new photo.
It also makes the ones for the next two years, because the label shows the year.

Usage:  GITHUB_TOKEN=... python scripts/render_reels.py   (needs: pip install playwright pillow, and Chrome)
"""
import io
import re
from datetime import date

import build_mixtape as mix
from PIL import Image
from playwright.sync_api import sync_playwright

FRAMES, MS, SCALE = 50, 17, 2  # one sixth of a turn, after which a reel looks the same; 33 ms looks jerky in Chrome

data = mix.fetch()
made = {}
with sync_playwright() as p:
    page = p.chromium.launch(channel="chrome").new_page(viewport={"width": 372, "height": 156}, device_scale_factor=SCALE)
    for year in range(date.today().year, date.today().year + 3):
        source = re.sub(r"animation:r [^;}]*", "transform:rotate(var(--a))", mix.label(data, year))
        page.set_content(f'<style>body{{margin:0}}svg{{display:block;width:372px;height:156px}}</style>{source}')
        page.wait_for_timeout(500)
        shots = []
        for i in range(FRAMES):
            page.evaluate("a => document.documentElement.style.setProperty('--a', a + 'deg')", 60 * i / FRAMES)
            shots.append(Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA"))
        out = io.BytesIO()
        shots[0].save(out, "WEBP", save_all=True, append_images=shots[1:], duration=MS, loop=0, lossless=True, quality=80, method=4)
        made[mix.reels(data, year)] = out.getvalue()
        print(year, len(out.getvalue()) // 1024, "KB,", len({s.tobytes() for s in shots}), "different frames")
for old in mix.OUT.glob("reels-*.webp"):
    old.unlink()
for name, content in made.items():
    (mix.OUT / name).write_bytes(content)
