"""One picture per project for the yearly page: a screenshot the project already keeps, or its own page opened in a
headless browser. Optional; needs Pillow, and Playwright for the second kind. No model calls.

  python scripts/covers.py --work WORK [--limit 90] [--no-browser]

Reads the project folders in WORK/paths.json (never writes there), saves WORK/covers/<id>.jpg (320x200) and
WORK/covers_sheet.jpg, every cover with its id and name on one image. Look at the sheet: put the names of blank, broken
or private ones into "hide" of stories.json, and the prettiest 15 to 20 into "front". A picture that is already in
WORK/covers is kept. Pages are opened without network access.
"""
import argparse
import json
import re
import sys
from pathlib import Path

GOOD = re.compile(r"cover|screenshot|screen-?shot|preview|thumb|poster|hero|banner|封面|截图|预览|海报", re.I)
SKIP = {"node_modules", ".git", ".venv", "venv", "__pycache__", "vendor", "third_party", "site-packages", "Library", "Temp"}
PAGES = ("index.html", "dist/index.html", "web/index.html", "docs/index.html", "public/index.html", "src/index.html")
W, H = 320, 200


def flat(im):
    """Nearly one colour: a blank page, a loading screen."""
    from PIL import ImageStat
    return max(ImageStat.Stat(im.convert("RGB").resize((80, 50))).stddev) < 9


def crop(im):
    from PIL import Image, ImageOps
    return ImageOps.fit(im.convert("RGB"), (W, H), Image.LANCZOS, centering=(.5, .3))


def kept_picture(folder):
    """The best-looking candidate among the pictures in the project: named like a cover, landscape, big enough."""
    from PIL import Image
    best, seen, todo = None, 0, [(folder, 0)]
    while todo and seen < 4000:
        d, depth = todo.pop(0)
        try:
            entries = sorted(d.iterdir())
        except OSError:
            continue
        for f in entries:
            seen += 1
            if f.is_dir():
                if depth < 2 and f.name not in SKIP and not f.name.startswith("."):
                    todo.append((f, depth + 1))
            elif f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and GOOD.search(str(f.relative_to(folder))):
                try:
                    with Image.open(f) as im:
                        w, h = im.size
                        if w < 480 or not 1.1 < w / h < 2.4:
                            continue
                        key = (bool(re.search(r"cover|封面|hero|poster", f.name, re.I)), -depth, f.stat().st_mtime)
                        if (best is None or key > best[0]) and not flat(im):
                            best = (key, f)
                except Exception:
                    continue
    return best and best[1]


def main():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SystemExit("covers need Pillow (pip install pillow); the yearly page works without covers")
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--limit", type=int, default=90, help="at most this many projects, the most talked-about first")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    work, out = Path(a.work), Path(a.work) / "covers"
    out.mkdir(exist_ok=True)
    data = json.loads((work / "data.json").read_text(encoding="utf-8"))
    paths = json.loads((work / "paths.json").read_text(encoding="utf-8"))
    items = sorted((i for i in data["items"] if not i.get("sensitive")), key=lambda i: -((i.get("prompts") or 0) + (i.get("commits") or 0)))
    todo, made = [], 0
    for i in items:
        if (out / f"{i['id']}.jpg").exists():
            continue
        if made + len(todo) >= a.limit:
            break
        folder = Path(paths[i["id"]])
        f = kept_picture(folder) if folder.is_dir() else None
        if f:
            crop(Image.open(f)).save(out / f"{i['id']}.jpg", quality=80)
            made += 1
        elif not a.no_browser:
            page = next((folder / p for p in PAGES if (folder / p).exists()), None)
            if page:
                todo.append((i["id"], page))
    shot = 0
    if todo:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("Playwright is not installed: only pictures the projects already keep")
            todo = []
    if todo:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport=dict(width=1280, height=800), accept_downloads=False)
            ctx.route(re.compile(r"^(https?|wss?):"), lambda r: r.abort())
            for k in range(0, len(todo), 3):          # three pages at a time
                tabs = []
                for iid, f in todo[k:k + 3]:
                    pg = ctx.new_page()
                    pg.on("dialog", lambda d: d.dismiss())
                    try:
                        pg.goto(f.resolve().as_uri(), wait_until="commit", timeout=5000)
                        tabs.append((iid, pg))
                    except Exception:
                        pg.close()
                if tabs:
                    tabs[0][1].wait_for_timeout(2200)
                for iid, pg in tabs:
                    dst = out / f"{iid}.jpg"
                    try:
                        pg.screenshot(path=str(dst), type="jpeg", quality=90, timeout=6000)
                        im = Image.open(dst)
                        im.load()
                        if flat(im):
                            dst.unlink()
                        else:
                            crop(im).save(dst, quality=80)
                            shot += 1
                    except Exception:
                        dst.unlink(missing_ok=True)
                    pg.close()
            b.close()
    have = [i for i in data["items"] if (out / f"{i['id']}.jpg").exists()]
    if have:
        cols, cw, ch = 6, 270, 200
        font = next((ImageFont.truetype(f, 15) for f in ("C:/Windows/Fonts/msyh.ttc", "/System/Library/Fonts/PingFang.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc") if Path(f).exists()), None) or ImageFont.load_default()
        sheet = Image.new("RGB", (cols * cw, (len(have) + cols - 1) // cols * ch), "#222")
        g = ImageDraw.Draw(sheet)
        for k, i in enumerate(have):
            x, y = k % cols * cw, k // cols * ch
            sheet.paste(Image.open(out / f"{i['id']}.jpg").resize((cw - 6, 165)), (x + 3, y + 3))
            g.text((x + 5, y + 172), f"{i['id']} {i['name'][:18]}", fill="#fff", font=font)
        sheet.save(work / "covers_sheet.jpg", quality=82)
    left = sum(bool(i.get("sensitive")) for i in data["items"])
    if left:
        print(f"{left} projects flagged sensitive get no cover, not even on the user's own page")
    print(f"{made} from pictures in the projects, {shot} opened in a browser, {len(have)} covers in all; look at {work / 'covers_sheet.jpg'}")


if __name__ == "__main__":
    main()
