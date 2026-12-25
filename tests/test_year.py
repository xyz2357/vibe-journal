"""scripts/year.py and yearly/year.html, on made-up data. The page part needs Playwright."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import year


def at(s, iid, text):
    return dict(t=dt.datetime.fromisoformat(s).timestamp(), iid=iid, text=text)


def demo():
    items = [dict(id=f"p{k}", name=n, date=d, cat=c, st=st, fam=f) for k, (n, d, c, st, f) in enumerate([
        ("纸船", "2025-11-02", "game", 2, "boats"), ("木船", "2026-02-10", "game", 3, "boats"), ("铁船", "2026-05-05", "tool", 1, "boats"),
        ("飞船", "2026-05-05", "game", 0, "boats"), ("闹钟", "2026-05-05", "tool", 2, None)])]
    data = dict(meta={"from": "2026-01-01", "to": "2026-06-30"}, items=items, categories=[dict(id="game", name="游戏"), dict(id="tool", name="工具")])
    turns = [at("2026-01-03T10:00", "p0", "给纸船加一面会飘的帆\n这一行不该出现"), at("2026-02-10T11:00", "p1", "做一条木头的船"),
             at("2026-05-05T03:20", "p1", "船底好像漏水了，补一下"), at("2026-05-05T21:00", "p1", "好"), at("2026-05-05T21:01", "p2", "好。"),
             at("2026-05-06T21:00", "p1", "好"), at("2026-06-30T09:00", None, "收工，看看今年做了什么")]
    return data, turns


class TellTest(unittest.TestCase):
    def test_numbers_and_moments_of_the_year(self):
        y = year.tell(*demo(), {"done": {"n": 3, "nights": 2, "from": "6 月 1 日"}})
        self.assertEqual((y["turns"], y["days"], y["projects"], y["born"], y["shipped"], y["late"]), (7, 5, 5, 4, 1, 1))
        self.assertEqual((y["first"]["said"], y["first"]["project"]), ("给纸船加一面会飘的帆", "纸船"))
        self.assertEqual((y["silence"]["days"], y["silence"]["back"]["said"]), (83, "船底好像漏水了，补一下"))
        self.assertEqual((y["top_day"]["day"], y["births"]["n"], y["fav"]["name"], y["fav"]["turns"]), ("5 月 5 日", 3, "木船", 4))
        self.assertEqual((y["latest"]["time"], y["phrases"][0]), ("03:20", ["好", 3]))
        self.assertEqual(y["families"], [])                                   # one family is not a screen
        self.assertEqual((sum(y["per_day"]), y["streak"]["open"], y["done"]["n"]), (7, False, 3))

    def test_a_person_with_one_day_and_no_new_projects_still_gets_a_year(self):
        data, _ = demo()
        data["items"] = [dict(id="p0", name="纸船", date="2025-11-02")]
        y = year.tell(data, [at("2026-01-03T10:00", "p0", "好")])
        self.assertEqual((y["days"], y["born"], y["silence"], y["births"], y["fav"], y["latest"], y["families"], y["cats"]), (1, 0, None, None, None, None, [], []))
        with self.assertRaises(SystemExit):
            year.tell(data, [])

    def test_the_last_and_the_latest_are_really_that_even_when_short(self):
        data, turns = demo()
        y = year.tell(data, sorted(turns + [at("2026-05-06T04:10", "p2", "嗯"), at("2026-06-30T23:00", "p0", "好看")], key=lambda t: t["t"]))
        self.assertEqual((y["latest"]["time"], y["latest"]["said"], y["last"]["said"]), ("04:10", "嗯", "好看"))

    def test_nobody_is_called_something_without_a_number_behind_it(self):
        self.assertEqual(year.persona(40, 369, 13, 75, ("好", 46)), dict(name="夜班开坑型甲方", why="凌晨 40 句 · 新开 13 个项目 · 「好」46 次"))
        self.assertEqual(year.persona(0, 50, 2, 9, None), dict(name="早睡型手艺人", why="凌晨一句没有 · 来了 9 天"))
        self.assertEqual(year.persona(3, 60, 2, 9, None), dict(name="手艺人", why="来了 9 天"))
        self.assertNotIn("note", year.tell(*demo()))

    def test_ideas_kept_coming_back_to(self):
        long, brief = [["2026-01-01", "a"], ["2026-03-01", "b"]], [["2026-01-01", "c"], ["2026-01-09", "d"], ["2026-01-10", "e"], ["2026-01-11", "f"]]
        self.assertEqual(year.kept_ideas({"x": long, "z": brief}), [])
        self.assertEqual([f for f, _ in year.kept_ideas({"x": long, "y": long, "z": brief})], ["x", "y"])
        self.assertEqual([f for f, _ in year.kept_ideas({"x": long, "y": long, "z": brief, "w": long})], ["x", "y", "w"])

    def test_quotes_dates_and_numbers_are_looked_up(self):
        data, turns = demo()
        y = year.tell(data, turns)
        lines = [["when", {"at": "05-05 03:20"}], ["when", {"at": "05-05 03:20", "day": True}], ["clock", {"at": "05-05 21:00"}],
                 ["L", "说了 {n:^好} 次，{x:tried} 个，{turns:05-01..05-31} 句，{cat:游戏} 个游戏，{y:projects} 个，{y:months.4.born} 个"],
                 ["L", "{gap:05-05 03:20..05-05 21:00}后"], ["Q", {"at": "05-05 03:20", "has": "漏水", "upto": 6}]]
        s = dict(screens=[dict(name="x", after="总量", lines=lines)])
        screens, _, check = year.fill(s, y, turns, {"tried": 9})
        self.assertEqual([v for _, v in screens[0]["lines"]], ["5 月 5 日 · 凌晨 3:20", "5 月 5 日", "晚上 9:00", "说了 3 次，9 个，4 句，3 个游戏，5 个，3 个", "17 小时后", "船底好像漏水…"])
        self.assertIn("QUOTE 05-05 03:20", check)
        self.assertNotIn("!", check)
        for bad in ({"at": "05-05 03:20", "has": "没说过"}, "{cat:没有这类}", "{x:nothing}", "{gap:01-01 00:00..05-05 03:20}"):
            with self.assertRaises(SystemExit):
                year.fill(dict(screens=[dict(name="x", lines=[["L", bad]])]), y, turns, {"tried": 9})
        self.assertIn("! number typed by hand", year.fill(dict(screens=[dict(name="x", lines=[["L", "说了 88 句"]])]), y, turns)[2])

    def test_a_public_page_neither_names_nor_quotes_what_is_left_out(self):
        data, turns = demo()
        data["items"][1]["sensitive"] = "money"
        same, nobody = year.decide(data)
        self.assertEqual((same, nobody), (data, frozenset()))
        public, out = year.decide(data, {"p2": {"name": "某条船"}}, public=True)
        self.assertEqual((out, public["items"][2]["name"]), (frozenset({"p1"}), "某条船"))
        self.assertEqual(year.decide(data, {"p1": "keep", "p0": "drop"})[1], frozenset({"p0"}))
        y = year.tell(public, turns, unnamed=out)
        text = json.dumps(y, ensure_ascii=False)
        self.assertEqual((y["turns"], y["projects"]), (7, 5))              # the totals still count it
        for secret in ("木船", "漏水", "木头的船"):
            self.assertNotIn(secret, text)
        with self.assertRaises(SystemExit):
            year.fill(dict(screens=[dict(name="x", lines=[["Q", {"at": "05-05 03:20"}]])]), y, turns, unnamed=out)

    def test_paths_addresses_keys_and_numbers_are_never_quoted(self):
        data, turns = demo()
        secrets = ["把 me@example.com 加进去", "key 用 sk-abcdef1234567890", "密码是 hunter2", "打 13812345678 找我", "看 D:/work/secret 里的", "token: abc", "call 206-555-0199 please"]
        for k, x in enumerate(secrets):
            self.assertIsNone(year.said(x), x)
            with self.assertRaises(SystemExit):
                year.fill(dict(screens=[dict(name="x", lines=[["Q", {"at": "03-01 10:00"}]])]), {}, [at("2026-03-01T10:00", None, x)])
        self.assertNotIn("@", json.dumps(year.tell(data, turns + [at(f"2026-06-30T1{k}:00", "p0", x) for k, x in enumerate(secrets)])))
        for x in ("做一个 token 计数器", "2026 年 12 月 24 日", "261 个项目，7314 句", "这个 key 按了没反应"):
            self.assertEqual(year.said(x), x)

    def test_covers_leave_out_hidden_and_unnamed_projects(self):
        data, _ = demo()
        with tempfile.TemporaryDirectory() as d:
            for k in range(4):
                (Path(d) / f"p{k}.jpg").write_bytes(b"x")
            self.assertEqual([w["name"] for w in year.wall(data, d, {"飞船"}, {"p1"})], ["纸船", "铁船"])


class PageTest(unittest.TestCase):
    def test_page_opens_without_stories_covers_or_extra_numbers(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is not installed")
        y = dict(year.tell(*demo(), {}), stories=[dict(name="插一屏", after="总量", lines=[["L", "你好"]])], front=[], wall=[],
                 styles=[dict(name="老黄历", href="almanac.html", src=None)])
        y["first"]["said"] = "</script><b>"
        with tempfile.TemporaryDirectory() as d, sync_playwright() as p:
            f = year.build(y, Path(d) / "index.html")
            b = p.chromium.launch()
            pg = b.new_page(viewport=dict(width=360, height=640))
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f.as_uri())
            names = pg.evaluate("VY.pages")
            self.assertEqual(names[names.index("总量") + 1], "插一屏")
            self.assertNotIn("封面墙", names)
            for i in range(len(names)):
                pg.evaluate("i => VY.go(i)", i)
                self.assertLessEqual(pg.evaluate("document.querySelector('.pg.on').scrollWidth"), 360, names[i])
            self.assertGreater(pg.evaluate("VY.snap(VY.last).then(b => b.size)"), 20000)
            pg.evaluate("i => VY.go(i)", names.index("总量"))
            pg.wait_for_timeout(500)
            pg.mouse.click(180, 400)                                        # a tap brings out the lines still to come
            pg.wait_for_timeout(120)
            self.assertEqual(pg.evaluate("[VY.pages[VY.cur], Math.min(...[...document.querySelectorAll('.pg.on .ln')].map(e => +getComputedStyle(e).opacity))]"), ["总量", 1])
            pg.goto("about:blank")
            pg.goto(f.as_uri() + "#styles")                                 # where the back button of a style page lands
            self.assertTrue(pg.evaluate("document.querySelector('.pg.on').contains(document.getElementById('styles'))"))
            self.assertEqual(pg.get_attribute("#styles a", "href"), "almanac.html")
            data, _ = demo()                                                # the smallest year there can be
            data["items"] = data["items"][:1]
            small = dict(year.tell(data, [at("2026-01-03T10:00", "p0", "好")]), stories=[], front=[], wall=[], styles=[])
            pg.goto(year.build(small, Path(d) / "small.html").as_uri())
            for i in range(len(pg.evaluate("VY.pages"))):
                pg.evaluate("i => VY.go(i)", i)
            self.assertEqual(errs, [])
            b.close()


if __name__ == "__main__":
    unittest.main()
