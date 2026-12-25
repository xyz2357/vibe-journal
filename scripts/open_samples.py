"""Open the bundled sample gallery (fictional data, pre-rendered) in the default browser.

  python scripts/open_samples.py            # Chinese samples
  python scripts/open_samples.py --lang en  # English samples
  python scripts/open_samples.py --print    # only print the path (e.g. to publish it as an artifact instead)

Rebuild the samples after changing a template:
  python scripts/demo_data.py
  python scripts/render.py --data examples/demo/full-zh.json --all --out examples/gallery/zh
  python scripts/render.py --data examples/demo/full-en.json --all --out examples/gallery/en
"""
import argparse
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="zh", choices=["zh", "en"])
    ap.add_argument("--print", action="store_true", dest="only_print")
    a = ap.parse_args()
    page = ROOT / "examples" / "gallery" / a.lang / "index.html"
    if not page.exists():
        raise SystemExit(f"samples not built: {page} (see the rebuild commands at the top of this file)")
    print(page)
    if not a.only_print:
        webbrowser.open(page.resolve().as_uri())


if __name__ == "__main__":
    main()
