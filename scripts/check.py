"""Render templates against the demo datasets and check them in a headless browser.

  python scripts/check.py                     # every style x every demo dataset
  python scripts/check.py journal receipt     # only these styles
  python scripts/check.py journal --data full-en small-zh

For each page: console errors, page-level horizontal overflow at 1200px and 390px,
and screenshots under out/check/<style>/<dataset>-<width>.png. Exit code 1 if anything failed.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("styles", nargs="*")
    ap.add_argument("--data", nargs="*", default=None, help="demo dataset names, e.g. full-zh stageA-en small-zh")
    ap.add_argument("--file", action="append", default=[], help="also check against this data.json (e.g. a real run)")
    ap.add_argument("--no-shots", action="store_true")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    metas = render.styles()
    ids = a.styles or [m["id"] for m in metas]
    sets = a.data if a.data is not None else ([] if a.file else sorted(p.stem for p in DEMO.glob("*.json")))
    files = {ds: DEMO / f"{ds}.json" for ds in sets}
    for k, f in enumerate(a.file):
        files[f"file{k + 1}"] = Path(f)
    sets = list(files)
    out = ROOT / "out" / "check"
    failed = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for sid in ids:
            (out / sid).mkdir(parents=True, exist_ok=True)
            for ds in sets:
                data = render.clean(json.loads(files[ds].read_text(encoding="utf-8")))
                page_file = out / sid / f"{ds}.html"
                page_file.write_text(render.render_page(sid, data), encoding="utf-8")
                for w, h in ((1200, 800), (390, 820)):
                    pg = b.new_page(viewport={"width": w, "height": h}, reduced_motion="reduce")
                    errs = []
                    pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
                    pg.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" else None)
                    pg.goto(page_file.resolve().as_uri())
                    pg.wait_for_timeout(1200)
                    sw = pg.evaluate("document.documentElement.scrollWidth")
                    ok = not errs and sw <= w
                    failed += not ok
                    if not a.no_shots:
                        pg.screenshot(path=str(out / sid / f"{ds}-{w}.png"), full_page=True)
                    print(f"{'ok ' if ok else 'BAD'} {sid:16} {ds:10} {w:4}px  scrollWidth={sw}" + (f"  errors={errs[:2]}" if errs else ""))
                    pg.close()
        b.close()
    print(f"{failed} problem(s)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
