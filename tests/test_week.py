"""scripts/week.py and weekly/week.html, on made-up data: which moments it picks, what stays out, and the page in a browser
(that part needs Playwright)."""
import base64
import datetime as dt
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import week as wk  # noqa: E402
from test_pipeline import ME, PY, assistant, enc, git, user, write_session  # noqa: E402

MONDAY = dt.date(2026, 10, 5)
INFO = {"a": ("纸船", "2026-10-09"), "b": ("闹钟", None), "c": ("菜谱", None)}


def at(day, hm):
    h, m = map(int, hm.split(":"))
    return dt.datetime.combine(MONDAY + dt.timedelta(days=day), dt.time(h, m)).timestamp()


def busy_week():
    """A made-up week: Monday is busy, a quiet Saturday night, 纸船 starts on Friday and is the most-talked-to."""
    turns = []
    add = lambda day, hm, iid, text, s="s1": turns.append(dict(t=at(day, hm), iid=iid, session=s, text=text, replies=[]))
    for k in range(30):
        add(0, f"{10 + k // 6}:{k % 6 * 10:02d}", "c", "好" if k % 3 == 0 else f"菜谱第 {k} 道写错了，看一下", s="s2")
    add(4, "14:27", "a", "先让纸船能浮起来", s="s3")
    for k in range(40):
        add(4 + k // 20, f"{15 + k % 20 // 4}:{k % 4 * 10:02d}", "a", "1 e4e5" if k % 4 == 0 else "好" if k % 5 == 0 else "船帆再大一点，风再小一点", s="s3")
    add(5, "03:53", "b", "闹钟响的时候能不能温柔一点")
    add(5, "04:30", "b", "D:\\work\\alarm 打开看看")
    add(5, "04:59", "b", "<command-name>/clear</command-name>")
    add(6, "22:43", "b", "收工")
    add(2, "09:00", None, "不在任何项目里的一句", s="s9")
    return turns


class Picks(unittest.TestCase):
    def setUp(self):
        self.d = wk.moments(MONDAY, busy_week(), INFO)

    def test_the_latest_night_moment_is_one_with_words(self):
        # 4:30 is a path and 4:59 a command: neither is quoted, so 3:53 is the moment
        self.assertEqual((self.d["latest"]["time"], self.d["latest"]["said"]), ("03:53", "闹钟响的时候能不能温柔一点"))
        self.assertFalse(self.d["latest"]["last"])   # something was said later, so the page must not call it the latest
        turns = [t for t in busy_week() if "闹钟响" in t["text"] or t["t"] < at(5, "00:00")]
        self.assertTrue(wk.moments(MONDAY, turns, INFO)["latest"]["last"])

    def test_game_moves_are_not_catchphrases(self):
        self.assertEqual(self.d["phrases"][0][0], "好")
        self.assertNotIn("1 e4e5", [p for p, _ in self.d["phrases"]])
        self.assertNotIn("收工", [p for p, _ in self.d["phrases"]])   # said once is not a habit

    def test_the_favourite_and_its_first_words(self):
        top = self.d["top"]
        self.assertEqual((top["name"], top["turns"], top["new"]), ("纸船", 41, True))
        self.assertEqual(top["first"]["said"], "先让纸船能浮起来")

    def test_totals_count_every_turn_and_the_busiest_day_matches_them(self):
        self.assertEqual(self.d["turns"], len(busy_week()))
        self.assertEqual(self.d["top_day"]["turns"], max(self.d["per_day"]))
        self.assertEqual(self.d["top_day"]["day"], "10月5日")

    def test_the_longest_session_is_the_longest_in_time(self):
        # s1 runs Saturday 3:53 to Sunday 22:43 with 4 turns; s3 has more turns but lasts about a day
        self.assertEqual((self.d["longest"]["turns"], self.d["longest"]["hours"]), (4, 43))
        self.assertEqual(self.d["weekno"], 41)

    def test_message_lengths_are_medians_so_one_paste_does_not_count(self):
        self.assertIsNone(self.d["talk"])   # no replies in the made-up week: nothing to compare
        turns = [dict(t=at(1, f"10:0{k}"), iid="c", session="s", text=text, replies=[reply])
                 for k, (text, reply) in enumerate([("好", "改好了" * 100), ("再改改", "x" * 500), ("日志\n" * 5000, "看到了")])]
        self.assertEqual(wk.moments(MONDAY, turns, INFO)["talk"], dict(you=3, claude=300))


    def test_a_week_that_is_not_over_ends_today(self):
        now = dt.date.today()
        monday = wk.monday_of(now)
        d = wk.moments(monday, [dict(t=dt.datetime.combine(now, dt.time()).timestamp(), iid="c", session="s", text="早", replies=[])], INFO)
        self.assertEqual((d["until"], self.d["until"]), (now.isoformat(), "2026-10-11"))

    def test_what_the_page_gives_away_is_listed(self):
        said = "\n".join(wk.contents(self.d))
        quotes = [q for q in re.findall(r'"said": "([^"]+)"', json.dumps(self.d, ensure_ascii=False))]
        self.assertGreater(len(quotes), 2)
        for x in quotes + [p["name"] for p in self.d["projects"]]:
            self.assertIn(x, said)

    def test_a_script_that_types_the_same_thing_is_pointed_out(self):
        self.assertEqual(wk.scripted([dict(text="【巡检】请逐项检查。" * 20)] * 3 + [dict(text="好")] * 9), ["3 times: '【巡检】请逐项检查。【巡检】请逐'"])


    def test_a_day_with_one_project_is_only_rare_when_other_days_had_more(self):
        one = [dict(t=at(k, "21:00"), iid="ab"[k], session="s", text="好", replies=[]) for k in (0, 1)]
        self.assertFalse(wk.moments(MONDAY, one, INFO)["top_day"]["rare"])
        self.assertTrue(wk.moments(MONDAY, one + [dict(one[0], iid="c")], INFO)["top_day"]["rare"])


class Drop(unittest.TestCase):
    """One session works on the boats, then on a salary sheet, then on the boats again."""

    @classmethod
    def setUpClass(cls):
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        cls.home, cls.work = Path(cls.tmp.name) / "home", Path(cls.tmp.name) / "projects"
        monday = wk.monday_of(dt.date.today()) - dt.timedelta(days=7)
        when = lambda h, m=0: dt.datetime.combine(monday + dt.timedelta(days=1), dt.time(h, m)).timestamp()
        for path, title in (("boats", "Boats"), ("salary", "Salary"), ("kites", "Kites"), ("drums", "Drums")):
            d = cls.work / path
            d.mkdir(parents=True)
            (d / "README.md").write_text(f"# {title}\n", encoding="utf-8")
            (d / "main.py").write_text("print(1)\n")
            git(d, "init", "-q")
            git(d, "add", ".")
            at = f"@{int(when(9))} +0000"
            subprocess.run(["git", "-C", str(d), "commit", "-qm", "init"], check=True, capture_output=True, env=dict(
                os.environ, GIT_AUTHOR_EMAIL=ME, GIT_COMMITTER_EMAIL=ME, GIT_AUTHOR_NAME="t", GIT_COMMITTER_NAME="t", GIT_AUTHOR_DATE=at, GIT_COMMITTER_DATE=at))
        edit = lambda t, p: assistant(cls.work, t + 5, {"type": "tool_use", "name": "Edit", "input": {"file_path": str(cls.work / p / "main.py")}})
        write_session(cls.home, enc(cls.work), "s.jsonl", [
            user(cls.work, when(14), "make the boats float"), edit(when(14), "boats"),
            user(cls.work, when(15), "add my new salary of 12 to the sheet"), edit(when(15), "salary"),
            user(cls.work, when(15, 30), "salary again, no tool this time"),
            user(cls.work, when(3), "salary at night"), edit(when(3), "salary"),
            user(cls.work, when(16), "boats once more"), edit(when(16), "boats"),
            user(cls.work, when(17), "salary is the last word"), edit(when(17), "salary"),
            user(cls.work, when(18), "dear diary"), edit(when(18), "private/diary")])   # a folder nobody recognised as a project

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_week(self, *args):
        out = Path(self.tmp.name) / "page"
        r = subprocess.run([PY, str(ROOT / "scripts" / "week.py"), "--home", str(self.home), "--email", ME, "--out", str(out), *args],
                           capture_output=True, text=True, encoding="utf-8")
        return r, (out / "index.html").read_text(encoding="utf-8") if r.returncode == 0 else ""

    def test_everything_is_there_without_drop(self):
        r, page = self.run_week()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("salary at night", page)
        self.assertIn("salary at night", r.stdout)

    def test_a_dropped_project_is_not_named_and_not_quoted_under_another_name(self):
        for what in ("Salary", str(self.work / "salary")):
            r, page = self.run_week("--drop", what)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("salary", (page + r.stdout).lower().replace(str(self.work).lower(), ""), what)
            data = json.loads((Path(self.tmp.name) / "page" / "week.json").read_text(encoding="utf-8"))
            self.assertEqual((data["turns"], [(p["name"], p["turns"]) for p in data["projects"]]), (2, [("Boats", 2)]), what)

    def test_a_dropped_folder_need_not_be_a_project(self):
        self.assertIn("dear diary", self.run_week()[1])
        self.assertNotIn("dear diary", self.run_week("--drop", str(self.work / "private"))[1])

    def test_a_name_that_does_not_exist_is_an_error_not_silence(self):
        r, _ = self.run_week("--drop", "Salaries")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Boats, Drums, Kites, Salary", r.stderr)

    def test_the_page_is_built_again_from_an_edited_file(self):
        self.run_week()
        f = Path(self.tmp.name) / "page" / "week.json"
        data = json.loads(f.read_text(encoding="utf-8"))
        data["latest"]["said"] = data["top"]["first"]["said"] = None
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([PY, str(ROOT / "scripts" / "week.py"), "--data", str(f), "--tones", "flip,plain"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        page = f.with_name("index.html").read_text(encoding="utf-8")
        self.assertNotIn("salary at night", page)
        self.assertIn('const TONES = ["flip", "plain"];', page)


class Page(unittest.TestCase):
    """The page draws each screen (and the closing poster) as a PNG; WebKit too, the Claude iPhone app renders with it."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise unittest.SkipTest("Playwright is not installed")
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        cls.page = Path(cls.tmp.name) / "week.html"
        wk.build(wk.moments(MONDAY, busy_week(), INFO), cls.page)
        cls.pw = sync_playwright().start()

    @classmethod
    def tearDownClass(cls):
        cls.pw.stop()
        cls.tmp.cleanup()

    def open(self, engine="chromium", viewer=True):
        b = getattr(self.pw, engine).launch()
        self.addCleanup(b.close)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True)
        if viewer:   # what the claude.ai viewer gives a page that declared the downloads capability
            ctx.add_init_script("""window.claude = {use: async n => n !== "downloads" ? null : {save: async r => {
                const url = await new Promise(ok => { const f = new FileReader(); f.onload = () => ok(f.result); f.readAsDataURL(r.data); });
                window.__saved = {filename: r.filename, url}; return {status: "saved"}; }}};""")
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(self.page.as_uri())
        pg.wait_for_timeout(300)
        self.addCleanup(lambda: self.assertEqual(errors, []))
        return pg

    def saved(self, pg):
        from PIL import Image
        pg.wait_for_function("window.__saved", timeout=15000)
        s = pg.evaluate("window.__saved")
        return s["filename"], Image.open(io.BytesIO(base64.b64decode(s["url"].split(",", 1)[1]))).convert("RGB")

    def go(self, pg, name):
        pg.evaluate(f"VN.go(VN.pages.indexOf({name!r}))")
        pg.wait_for_timeout(600)

    def busy(self, im):
        """Share of rows with something drawn on them (the background is dark and nearly flat)."""
        w, h = im.size
        ink = lambda y: any(sum(im.getpixel((x, y))) > 200 for x in range(0, w, 3))
        return sum(ink(y) for y in range(0, h, 10)) / (h // 10)

    def test_tapping_goes_through_every_screen_to_the_poster(self):
        pg = self.open()
        n = pg.evaluate("VN.pages.length")
        self.assertEqual(pg.evaluate("VN.pages[VN.pages.length - 1]"), "海报")
        for _ in range(n * 2):   # a tap first finishes the lines still fading in, the next one turns the page
            pg.tap(".stage")
            pg.wait_for_timeout(80)
        self.assertEqual(pg.evaluate("VN.cur"), n - 1)
        self.assertTrue(pg.is_visible("[data-save-poster]"))

    def test_a_tap_brings_out_all_lines_at_once(self):
        pg = self.open()
        self.go(pg, "那一天")
        pg.tap(".stage")
        pg.wait_for_timeout(120)
        self.assertEqual(pg.evaluate("[VN.pages[VN.cur], Math.min(...[...document.querySelectorAll('.pg.on .ln')].map(e => +getComputedStyle(e).opacity))]"), ["那一天", 1])

    def test_a_screen_saves_as_a_phone_sized_png(self):
        pg = self.open()
        self.go(pg, "深夜")
        pg.click("[data-save]")
        name, im = self.saved(pg)
        self.assertEqual(name, "vibe 周报 2026-10-05 深夜.png")
        self.assertEqual(im.size, (780, 1560))
        self.assertGreater(self.busy(im), 0.08)
        self.assertLess(sum(im.getpixel((4, 4))), 150)   # dark like the page

    def test_the_poster_saves_whole(self):
        pg = self.open()
        self.go(pg, "海报")
        pg.click("[data-save-poster]")
        name, im = self.saved(pg)
        self.assertEqual(name, "vibe 周报 2026-10-05 海报.png")
        self.assertEqual(im.width, 780)
        self.assertGreater(im.height, 1800)
        self.assertGreater(self.busy(im), 0.3)

    def test_webkit_draws_it_too(self):
        pg = self.open("webkit")
        self.go(pg, "单曲循环")
        pg.click("[data-save]")
        _, im = self.saved(pg)
        self.assertEqual(im.size, (780, 1560))
        self.assertGreater(self.busy(im), 0.08)

    def test_without_the_viewer_the_image_opens_on_the_page(self):
        pg = self.open(viewer=False)
        self.go(pg, "那一天")
        pg.click("[data-save]")
        pg.wait_for_function("document.querySelector('.shotview img')?.naturalWidth > 0", timeout=15000)
        self.assertEqual(pg.evaluate("document.querySelector('.shotview img').naturalWidth"), 780)
        pg.keyboard.press("Escape")
        self.assertFalse(pg.is_visible(".shotview"))
        self.assertEqual(pg.evaluate("VN.pages[VN.cur]"), "那一天")   # Esc closed the image, the page stayed

    def test_the_opening_screen_has_nothing_to_save(self):
        pg = self.open()
        self.assertFalse(pg.is_visible("[data-save]"))
        self.assertFalse(pg.is_visible(".tones"))   # one tone: no switch


class Tones(Page):
    """The same week told in the other voices: the dry aside (flip), the red-letterhead circular (memo), Claude talking."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        wk.build(wk.moments(MONDAY, busy_week(), INFO), cls.page, ["flip", "memo", "claude", "plain"])

    def test_the_first_tone_shows_first_and_the_switch_changes_it(self):
        pg = self.open()
        self.assertEqual(pg.evaluate("VN.tone"), "flip")
        pg.tap("[data-tone=memo]")
        self.assertEqual(pg.evaluate("[VN.tone, VN.cur]"), ["memo", 0])
        self.assertIn("memo", pg.get_attribute(".stage", "class"))
        self.assertIn("周报办公室", pg.inner_text(".pg.on"))

    def test_every_tone_reaches_its_poster_by_tapping(self):
        pg = self.open()
        for tone in ["flip", "memo", "claude"]:
            pg.evaluate(f"VN.setTone({tone!r})")
            names = pg.evaluate("VN.pages")
            self.assertEqual(names[-2:], ["人格", "海报"], tone)
            for _ in range(len(names) * 2):
                pg.tap(".stage")
                pg.wait_for_timeout(80)
            self.assertEqual(pg.evaluate("VN.cur"), len(names) - 1, tone)

    def test_the_asides_and_the_bubbles_carry_the_jokes(self):
        pg = self.open()
        self.go(pg, "深夜")   # 4:30 is a path, 4:59 a command: the quoted moment is 3:53, too early for "再撑几分钟"
        self.assertIn("Claude 不用睡觉，你需要", pg.inner_text(".pg.on .aside"))
        pg.evaluate("VN.setTone('claude')")
        self.go(pg, "深夜")
        self.assertEqual(pg.inner_text(".pg.on .me"), "闹钟响的时候能不能温柔一点")

    def test_a_memo_screen_saves_on_paper_with_its_name(self):
        pg = self.open()
        pg.evaluate("VN.setTone('memo')")
        self.go(pg, "深夜")
        pg.click("[data-save]")
        name, im = self.saved(pg)
        self.assertEqual(name, "vibe 周报 2026-10-05 红头文件 深夜.png")
        self.assertEqual(im.size, (780, 1560))
        self.assertGreater(sum(im.getpixel((4, 4))), 600)   # paper, not the night sky

    def test_the_memo_poster_saves_whole(self):
        pg = self.open()
        pg.evaluate("VN.setTone('memo')")
        self.go(pg, "海报")
        pg.click("[data-save-poster]")
        name, im = self.saved(pg)
        self.assertEqual(name, "vibe 周报 2026-10-05 红头文件 海报.png")
        self.assertGreater(im.height, 1600)

    # the plain-tone checks from Page that do not hold here
    test_tapping_goes_through_every_screen_to_the_poster = None
    test_a_screen_saves_as_a_phone_sized_png = None
    test_the_poster_saves_whole = None
    test_the_opening_screen_has_nothing_to_save = None


class Small(Page):
    """A person who said three things all week: every voice still has to make sense."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        turns = [dict(t=at(2, f"21:0{k}"), iid="a", session="s", text=text, replies=["好"]) for k, text in enumerate(["帮我把纸船的帆画得大一点点", "再大一点", "可以了"])]
        wk.build(wk.moments(MONDAY, turns, INFO), cls.page, ["plain", "flip", "memo", "claude"])

    def test_no_zeros_no_ratios_upside_down_and_no_claims_without_numbers(self):
        pg = self.open()
        for tone in ["plain", "flip", "memo", "claude"]:
            pg.evaluate(f"VN.setTone({tone!r})")
            text = " ".join(pg.evaluate("[...document.querySelectorAll('.pg')].map(p => p.textContent)"))
            for wrong in (r"(?<!\d)0 个", r"(?<!\d)0 小时", r"1 : 0", "undefined", "null", "NaN", "聊了几十句", "还在问"):
                self.assertIsNone(re.search(wrong, text), (tone, wrong))
            self.assertIn("作息规律型", text, tone) if tone != "plain" else None
        self.assertNotIn("深夜", pg.evaluate("VN.pages"))

    def say(self, turns, tone, who=None, until=None):
        d = wk.moments(MONDAY, turns, INFO)
        d.update(who=who, **({"until": until} if until else {}))
        wk.build(d, self.page.with_name("say.html"), [tone])
        b = self.pw.chromium.launch()
        self.addCleanup(b.close)
        pg = b.new_page()
        pg.goto(self.page.with_name("say.html").as_uri())
        return " ".join(pg.evaluate("[...document.querySelectorAll('.pg')].map(p => p.textContent)"))

    def test_one_late_night_is_not_called_regular_hours(self):
        turns = [dict(t=at(2, f"00:0{k}"), iid="a", session="s", text=x, replies=[]) for k, x in enumerate(["好", "好", "再来", "再来"])]
        text = self.say(turns, "memo")
        self.assertIn("偶尔熬夜型", text)
        self.assertNotIn("作息规律", text)
        self.assertIn("并列的还有", text)

    def test_a_name_and_an_empty_week_that_is_not_over(self):
        turns = [dict(t=at(2, "21:00"), iid="a", session="s", text="好", replies=[])]
        for tone in wk.TONES:
            self.assertIn("小满", self.say(turns, tone, who="小满"), tone)
            self.assertRegex(self.say([], tone, until="2026-10-08"), "到今天|截至今日", tone)
            self.assertNotRegex(self.say([], tone), "到今天|截至今日", tone)

    test_tapping_goes_through_every_screen_to_the_poster = None
    test_a_tap_brings_out_all_lines_at_once = None
    test_a_screen_saves_as_a_phone_sized_png = None
    test_the_poster_saves_whole = None
    test_webkit_draws_it_too = None
    test_without_the_viewer_the_image_opens_on_the_page = None
    test_the_opening_screen_has_nothing_to_save = None


class Build(unittest.TestCase):
    def test_the_week_goes_into_the_script_only(self):
        # the header comment names the placeholder too: a quote with "-->" filled in there would end the comment early
        d = wk.moments(MONDAY, busy_week(), INFO)
        d["latest"]["said"] = "箭头写成 --> 就行"
        with tempfile.TemporaryDirectory() as tmp:
            html = wk.build(d, Path(tmp) / "w.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("箭头写成 --> 就行"), 1)
        self.assertGreater(html.index("箭头写成"), html.index("<script>"))
        self.assertEqual(html.count("-->"), 2)   # the header comment's own end, and the quote inside the script

    def test_an_unknown_tone_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                wk.build(wk.moments(MONDAY, busy_week(), INFO), Path(d) / "w.html", ["plain", "roast"])


if __name__ == "__main__":
    unittest.main()
