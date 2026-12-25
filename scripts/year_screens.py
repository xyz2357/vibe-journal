"""Five screens of a yearly page side by side, for the README. Needs Playwright and Pillow.

  python scripts/year_screens.py PAGE.html OUT.jpg [screen names...]
"""
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

NAMES = ["开场", "可以卖了吧", "日历", "睡觉", "封面墙"]


def main():
    page, out, names = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3:] or NAMES
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport=dict(width=390, height=780), device_scale_factor=1.5)
        p.goto(page.as_uri())
        have = p.evaluate("VY.pages")
        ims = []
        for n in names:
            p.evaluate("i => { VY.go(i); document.querySelector('.pg.on').classList.add('all'); }", have.index(n))
            p.wait_for_timeout(1200)
            ims.append(Image.open(io.BytesIO(p.screenshot())).convert("RGB"))
        b.close()
    w, h = ims[0].size
    s = Image.new("RGB", (len(ims) * w + (len(ims) - 1) * 18, h), "white")
    for k, im in enumerate(ims):
        s.paste(im, (k * (w + 18), 0))
    s = s.resize((1800, round(h * 1800 / s.width)))
    s.save(out, quality=86)
    print(out, s.size, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
