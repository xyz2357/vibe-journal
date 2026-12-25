"""Templates in a headless browser, on small hand-made datasets (needs Playwright, like scripts/check.py).

  python -m unittest tests/test_templates.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render  # noqa: E402

BASE = json.loads((ROOT / "examples" / "demo" / "small-zh.json").read_text(encoding="utf-8"))


def dataset(dates, meta, heat=None, cats=None):
    d = json.loads(json.dumps(BASE))
    proto = d["items"][0]
    cats = cats or [c["id"] for c in d["categories"]]
    d["items"] = [dict(proto, id=f"p{k + 1:03d}", name=f"项目{k + 1}", date=day, last=day, cat=cats[k % len(cats)])
                  for k, day in enumerate(dates)]
    d["meta"] = dict(d["meta"], **meta)
    d["heat"] = {"commits": None, "prompts": heat} if heat else d["heat"]
    return d


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.tmp.cleanup()

    def open(self, style, data, width=1200):
        f = Path(self.tmp.name) / f"{style}-{width}.html"
        f.write_text(render.render_page(style, render.clean(data, public=True)), encoding="utf-8")
        pg = self.browser.new_page(viewport={"width": width, "height": 900})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f.as_uri())
        pg.wait_for_timeout(300)
        self.addCleanup(pg.close)
        self.assertEqual(errors, [])
        return pg


class LaziestWeekday(Browser):
    """Six days from a Saturday to a Thursday: no Friday in the window, so Friday can't be the laziest day."""

    def setUp(self):
        grid = [[0] * 24 for _ in range(7)]
        for wd, n in enumerate([30, 25, 20, 15, 0, 12, 3]):      # Mon..Sun; Friday never happened, Sunday is quiet
            grid[wd][14] = n
        dates = [f"2026-10-0{3 + k % 6}" for k in range(12)]
        self.data = dataset(dates, {"from": "2026-10-03", "since": "2026-10-03", "to": "2026-10-08"}, heat=grid)

    def test_friday_is_not_the_laziest_when_there_was_no_friday(self):
        for style, lazy in [("journal", "最懒"), ("wrapped", "最懒"), ("annual-report", "最少"), ("checkup", "最低"), ("weather", "最闲")]:
            with self.subTest(style=style):
                text = self.open(style, self.data).inner_text("body")
                said = [line for line in text.splitlines() if lazy in line]
                self.assertFalse(any("五" + lazy in line for line in said), said)
                self.assertTrue(any("日" + lazy in line for line in said), said)


class JournalTimeline(Browser):
    """Figure 1 of the journal: a report that ends in the middle of its busiest month, and a first project
    alone in a short row."""

    def setUp(self):
        dates = ["2026-08-10"] + [f"2026-09-{d:02d}" for d in (5, 12, 20, 28, 29)] + [f"2026-10-0{1 + k % 8}" for k in range(28)]
        self.data = dataset(dates, {"from": "2026-08-10", "to": "2026-10-08"})
        cats = [c["id"] for c in self.data["categories"]]
        for k, it in enumerate(self.data["items"]):
            it["cat"] = cats[-2] if k == 0 else [c for c in cats if c != cats[-2]][k % (len(cats) - 1)]   # alone, in a middle row

    def boxes(self, pg):
        return pg.evaluate("""() => {
          const s = document.querySelector('svg'), r = s.getBoundingClientRect();
          const box = e => { const b = e.getBoundingClientRect(); return [b.left - r.left, b.top - r.top, b.right - r.left, b.bottom - r.top]; };
          return { w: r.width,
                   brk: [...s.querySelectorAll('.brk')].map(box),
                   ann: [...s.querySelectorAll('text.ann')].map(e => ({ t: e.textContent, b: box(e) })),
                   lab: [...s.querySelectorAll('text.lab, text.lab2')].map(box),
                   base: [...s.querySelectorAll('line.base')].map(box) };
        }""")

    def test_annotations_stay_inside_the_figure(self):
        for width in (1200, 390):
            with self.subTest(width=width):
                g = self.boxes(self.open("journal", self.data, width))
                self.assertTrue(g["brk"], "the busiest-month bracket is drawn")
                for b in g["brk"] + [a["b"] for a in g["ann"]] + g["lab"]:
                    self.assertGreaterEqual(b[0], -2)          # glyph side bearing at x = 0
                    self.assertLessEqual(b[2], g["w"] + 2)

    def test_start_label_keeps_off_lines_and_row_names(self):
        for width in (1200, 390):
            with self.subTest(width=width):
                g = self.boxes(self.open("journal", self.data, width))
                start = next(a["b"] for a in g["ann"] if a["t"].startswith("起点"))
                for line in g["base"]:
                    self.assertFalse(start[1] < line[1] < start[3], f"crosses the row line at y={line[1]}")
                for b in g["lab"]:
                    overlap = min(start[2], b[2]) > max(start[0], b[0]) and min(start[3], b[3]) > max(start[1], b[1])
                    self.assertFalse(overlap, "overlaps a row name")
                plot = min(line[0] for line in g["base"])
                for b in g["lab"]:                       # row names stay left of the plot
                    self.assertLessEqual(b[2], plot - 2)


class StockPace(Browser):
    def test_listing_pace_leaves_out_carried_projects(self):
        dates = ["2026-08-20", "2026-09-01", "2026-09-10"] * 3                      # 9 older projects, carried to 10-03
        dates += ["2026-10-04", "2026-10-05"] * 4 + ["2026-10-06", "2026-10-07", "2026-10-08"] * 3 + ["2026-10-08"]
        data = dataset(dates, {"from": "2026-10-03", "since": "2026-10-03", "to": "2026-10-08", "issue": {"no": 2, "prev": 1}})
        pace = [line for line in self.open("stock", data).inner_text("body").splitlines() if "上市节奏" in line]
        self.assertEqual(pace, ["上市节奏：后半段上市 10 只，前半段 8 只"])



class WholeBoard(Browser):
    """The departures board pages through 10 flights at a time; a long image or PDF (VJ.shot) gets all of them."""

    def rows(self, shot):
        data = dataset([f"2026-09-{d:02d}" for d in range(1, 26)], {"from": "2026-09-01", "to": "2026-09-30"})
        f = Path(self.tmp.name) / f"departures-shot-{shot}.html"
        f.write_text(render.render_page("departures", render.clean(data, public=True)), encoding="utf-8")
        pg = self.browser.new_page(viewport={"width": 390, "height": 800}, reduced_motion="reduce")
        self.addCleanup(pg.close)
        if shot:
            pg.add_init_script(render.WHOLE)
        pg.goto(f.as_uri())
        pg.wait_for_timeout(300)
        return pg.locator("#board .row[data-k]").count(), pg.is_visible("#next")

    def test_a_capture_shows_every_flight_without_paging(self):
        self.assertEqual(self.rows(False), (10, True))
        self.assertEqual(self.rows(True), (25, False))

    def test_a_capture_lists_every_stock(self):
        data = dataset([f"2026-09-{d:02d}" for d in range(1, 26)], {"from": "2026-09-01", "to": "2026-09-30"})
        f = Path(self.tmp.name) / "stock-shot.html"
        f.write_text(render.render_page("stock", render.clean(data, public=True)), encoding="utf-8")
        seen = []
        for shot in (False, True):
            pg = self.browser.new_page(viewport={"width": 390, "height": 800})
            self.addCleanup(pg.close)
            if shot:
                pg.add_init_script(render.WHOLE)
            pg.goto(f.as_uri())
            pg.wait_for_timeout(300)
            seen.append((pg.locator("tbody tr[data-i]:visible").count(), pg.locator("button.more").count()))
        self.assertLess(seen[0][0], 25)
        self.assertEqual(seen[1], (25, 0))


class SeveralStyles(unittest.TestCase):
    def test_several_styles_get_a_cover_and_one_preview_image(self):
        import subprocess
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as t:
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "render.py"), "--data", str(ROOT / "examples" / "demo" / "small-zh.json"),
                                "--style", "journal", "stock", "--out", t], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            cover = (Path(t) / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="journal.html"', cover)
            self.assertIn('href="stock.html"', cover)
            self.assertNotIn('href="receipt.html"', cover)
            self.assertTrue((Path(t) / "thumbs" / "_sheet.jpg").exists())


class SaveAsImage(unittest.TestCase):
    """render.py --images: long screenshots next to the page, and a button that saves the one matching the view.
    Served over http because fetch() can't read file:// pages, and the published artifact serves them the same way."""

    @classmethod
    def setUpClass(cls):
        import functools
        import subprocess
        import threading
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        from playwright.sync_api import sync_playwright
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        cls.dir = Path(cls.tmp.name)
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "render.py"), "--data", str(ROOT / "examples" / "demo" / "small-zh.json"),
                            "--style", "stock", "--images", "--out", str(cls.dir)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        handler = functools.partial(type("Quiet", (SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(cls.dir))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/stock.html"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def open(self, width, viewer=False):
        ctx = self.browser.new_context(viewport={"width": width, "height": 800})
        self.addCleanup(ctx.close)
        if viewer:   # what the claude.ai viewer gives a page that declared the downloads capability
            ctx.add_init_script("""window.claude = {use: async n => n !== "downloads" ? null : {save: async r => {
                window.__saved = {filename: r.filename, size: r.data.size}; return {status: "saved"}; }}};""")
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(self.url)
        pg.wait_for_timeout(300)
        self.addCleanup(lambda: self.assertEqual(errors, []))
        return pg

    def test_images_are_written_at_phone_and_desktop_width(self):
        from PIL import Image
        phone = Image.open(self.dir / "share" / "stock-phone.png")
        wide = Image.open(self.dir / "share" / "stock-wide.png")
        self.assertEqual(phone.width, 780)
        self.assertEqual(wide.width, 2400)
        self.assertGreater(phone.height, phone.width)

    def test_the_viewer_saves_the_image_matching_the_view(self):
        for width, variant in ((390, "phone"), (1200, "wide")):
            pg = self.open(width, viewer=True)
            pg.click(".vj-save")
            pg.wait_for_function("window.__saved")
            saved = pg.evaluate("window.__saved")
            self.assertEqual(saved["size"], (self.dir / "share" / f"stock-{variant}.png").stat().st_size)
            self.assertTrue(saved["filename"].endswith(".png"))
            self.assertIn("行情终端", saved["filename"])

    def test_without_the_viewer_the_image_opens_on_the_page(self):
        pg = self.open(390)
        pg.click(".vj-save")
        pg.wait_for_function("document.querySelector('.vj-shot img')?.naturalWidth > 0")
        self.assertEqual(pg.evaluate("document.querySelector('.vj-shot img').naturalWidth"), 780)
        pg.keyboard.press("Escape")
        self.assertFalse(pg.is_visible(".vj-shot"))

    def test_the_button_stays_out_of_pages_rendered_without_images(self):
        f = self.dir / "plain.html"
        f.write_text(render.render_page("stock", render.clean(BASE, public=True)), encoding="utf-8")
        pg = self.browser.new_page()
        self.addCleanup(pg.close)
        pg.goto(f.as_uri())
        pg.wait_for_timeout(300)
        self.assertEqual(pg.locator(".vj-save").count(), 0)


if __name__ == "__main__":
    unittest.main()
