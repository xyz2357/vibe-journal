"""End-to-end test of discover.py + collect.py + render.py on a fake home folder.

  python -m unittest tests/test_pipeline.py -v

Builds a throwaway home with Claude Code history, session folders, a workspace, a moved project,
a deleted project, a backup folder, the user's own git repo and a third-party clone.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
ME = "me@example.com"


def enc(p):
    import re
    return re.sub(r"[^A-Za-z0-9]", "-", str(p))


def git(repo, *args, email=ME):
    env = dict(os.environ, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email, GIT_AUTHOR_NAME="t", GIT_COMMITTER_NAME="t")
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # not under the system temp folder: discover.py deliberately ignores projects there
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        t = Path(cls.tmp.name)
        home = t / "home"
        work = t / "projects"                      # a workspace outside home, like C:\code
        (home / ".claude" / "projects").mkdir(parents=True)
        for name, readme in [("alpha", "# Alpha Game\n"), ("beta", "# Installation\nstuff\n"), ("gamma", None)]:
            d = work / name
            d.mkdir(parents=True)
            if readme:
                (d / "README.md").write_text(readme, encoding="utf-8")
            (d / "main.py").write_text("print(1)\n")
        (work / "gamma" / "index.html").write_text("<title>Gamma Tool</title>", encoding="utf-8")
        (work / "alpha" / "sub").mkdir()
        (work / "Archived" / "delta").mkdir(parents=True)          # moved project
        (work / "Archived" / "delta" / "app.py").write_text("x=1\n")
        for n in ("e1", "e2"):
            (work / "Archived" / n).mkdir()
            (work / "Archived" / n / "a.py").write_text("x=1\n")
        (work / "alpha_backup").mkdir()
        (work / "alpha_backup" / "main.py").write_text("print(1)\n")
        (work / "empty").mkdir()
        mine = home / "code" / "mine"
        mine.mkdir(parents=True)
        (mine / "README.md").write_text("# Mine\n", encoding="utf-8")
        git(mine, "init", "-q")
        git(mine, "add", ".")
        git(mine, "commit", "-qm", "init")
        clone = home / "code" / "clone"
        clone.mkdir(parents=True)
        (clone / "README.md").write_text("# Someone else\n", encoding="utf-8")
        git(clone, "init", "-q")
        git(clone, "add", ".")
        git(clone, "commit", "-qm", "init", email="other@example.com")

        now = time.time()
        hist = [
            {"display": "secret prompt text", "project": str(work / "alpha"), "timestamp": int((now - 86400 * 40) * 1000)},
            {"display": "secret", "project": str(work / "alpha" / "sub"), "timestamp": int((now - 86400 * 39) * 1000)},
            {"display": "secret", "project": str(work), "timestamp": int((now - 86400 * 30) * 1000)},
            {"display": "secret", "project": str(work / "delta"), "timestamp": int((now - 86400 * 100) * 1000)},
            {"display": "secret", "project": str(work / "gone"), "timestamp": int((now - 86400 * 20) * 1000)},
        ]
        (home / ".claude" / "history.jsonl").write_text("\n".join(json.dumps(h) for h in hist), encoding="utf-8")
        s = home / ".claude" / "projects" / enc(work / "beta")
        s.mkdir()
        (s / "a.jsonl").write_text(json.dumps({"type": "user", "cwd": str(work / "beta"), "timestamp": "2026-01-02T03:04:05Z"}) + "\n", encoding="utf-8")
        orphan = home / ".claude" / "projects" / enc(work / "old thing")
        (orphan / "memory").mkdir(parents=True)
        (orphan / "memory" / "MEMORY.md").write_text("- note\n", encoding="utf-8")

        cls.home, cls.work, cls.mine, cls.clone = home, work, mine, clone
        cls.out = t / "out"
        r = subprocess.run([PY, str(ROOT / "scripts" / "discover.py"), "--home", str(home), "--email", ME,
                            "--out", str(cls.out / "candidates.json")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.cand = json.loads((cls.out / "candidates.json").read_text(encoding="utf-8"))
        r = subprocess.run([PY, str(ROOT / "scripts" / "collect.py"), "--candidates", str(cls.out / "candidates.json"),
                            "--home", str(home), "--out", str(cls.out / "data.json")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.data = json.loads((cls.out / "data.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def row(self, path):
        for c in self.cand["candidates"]:
            if os.path.normcase(c["path"]) == os.path.normcase(str(path)):
                return c
        return None

    def test_workspace_is_expanded(self):
        self.assertEqual(self.row(self.work)["reason"], "workspace")
        for n in ("alpha", "beta", "gamma"):
            self.assertTrue(self.row(self.work / n)["include"], n)

    def test_nested_workspace_and_moved_project(self):
        delta = self.row(self.work / "Archived" / "delta")
        self.assertTrue(delta["include"])
        self.assertIn("history", delta["sources"])            # history under the old path was merged in
        self.assertTrue(self.row(self.work / "delta")["reason"].startswith("moved-to:"))

    def test_subfolder_merged_into_project(self):
        self.assertTrue(self.row(self.work / "alpha" / "sub")["reason"].startswith("merged-into:"))
        self.assertEqual(self.row(self.work / "alpha")["prompts"], 2)

    def test_exclusions(self):
        self.assertEqual(self.row(self.work / "alpha_backup")["reason"], "looks-like-backup")
        self.assertIsNone(self.row(self.work / "empty"))       # empty sub-folders are not candidates

    def test_git_ownership(self):
        self.assertTrue(self.row(self.mine)["include"])
        self.assertIsNone(self.row(self.clone))
        self.assertIn(str(self.clone), self.cand["third_party_repos"])

    def test_ruins(self):
        names = {r["name"] for r in self.cand["ruins"]}
        self.assertIn("gone", names)
        self.assertTrue(any(r.get("has_memory") for r in self.cand["ruins"]))

    def test_prompt_text_never_stored(self):
        blob = (self.out / "candidates.json").read_text(encoding="utf-8") + (self.out / "data.json").read_text(encoding="utf-8")
        self.assertNotIn("secret", blob)

    def test_collect_names_and_contract(self):
        names = {i["name"] for i in self.data["items"]}
        self.assertIn("Alpha Game", names)
        self.assertIn("Gamma Tool", names)                     # from <title>
        self.assertIn("beta", names)                           # "# Installation" is a section, not a title
        self.assertIn("Mine", names)
        for i in self.data["items"]:
            self.assertIsNone(i["cat"])
            self.assertNotIn("path", i)
        self.assertEqual(sum(i["commits"] for i in self.data["items"]), 1)
        self.assertIsNotNone(self.data["heat"]["prompts"])
        paths = json.loads((self.out / "paths.json").read_text(encoding="utf-8"))
        self.assertEqual(len(paths), len(self.data["items"]))

    def test_render_strips_private_fields(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import render
        d = dict(self.data)
        d["items"] = [dict(i, sensitive="work" if k == 0 else None, path="C:/x") for k, i in enumerate(d["items"])]
        page = render.render_page("journal", render.clean(d, public=True))
        self.assertNotIn('"sensitive"', page)
        self.assertNotIn("C:/x", page)
        self.assertNotIn(d["items"][0]["name"], page.split("window.__VJ__=")[1].split("</script>")[0])


def iso(ts):
    import datetime as dt
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat().replace("+00:00", "Z")


def user(cwd, ts, content, entrypoint="cli"):
    return dict(type="user", cwd=str(cwd), timestamp=iso(ts), entrypoint=entrypoint, message=dict(role="user", content=content))


def assistant(cwd, ts, *parts):
    return dict(type="assistant", cwd=str(cwd), timestamp=iso(ts), message=dict(role="assistant", content=list(parts)))


def write_session(home, folder, name, rows):
    d = home / ".claude" / "projects" / folder
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


class SinceWindow(unittest.TestCase):
    """A report for a recent window ("since the last issue"): only projects touched in the window count,
    sessions opened in the workspace root are attributed turn by turn, automated sessions are ignored,
    and projects born before the window are carried into it."""

    @classmethod
    def setUpClass(cls):
        import datetime as dt
        (ROOT / "out").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "out")
        t = Path(cls.tmp.name)
        home, work = t / "home", t / "projects"
        (home / ".claude" / "projects").mkdir(parents=True)
        now = time.time()
        old, recent = now - 86400 * 200, now - 86400 * 2
        cls.since = dt.date.fromtimestamp(now - 86400 * 10).isoformat()
        old_env = {"GIT_AUTHOR_DATE": f"@{int(old)} +0000", "GIT_COMMITTER_DATE": f"@{int(old)} +0000"}

        def repo(name, title, dated_old):
            d = work / name
            d.mkdir(parents=True)
            (d / "README.md").write_text(f"# {title}\n", encoding="utf-8")
            (d / "main.py").write_text("print(1)\n")
            git(d, "init", "-q")
            git(d, "add", ".")
            env = dict(os.environ, GIT_AUTHOR_EMAIL=ME, GIT_COMMITTER_EMAIL=ME, GIT_AUTHOR_NAME="t", GIT_COMMITTER_NAME="t",
                       **(old_env if dated_old else {}))
            subprocess.run(["git", "-C", str(d), "commit", "-qm", "init"], check=True, capture_output=True, env=env)
            if dated_old:
                for f in d.iterdir():
                    if f.name != ".git":
                        os.utime(f, (old, old))
            return d

        fresh = repo("fresh", "Fresh", False)
        stale = repo("stale", "Stale", True)
        os.utime(stale / ".git", None)                    # a background `git status` touched it today
        carried = repo("carried", "Carried", True)
        (carried / "notes.md").write_text("edited in the window\n", encoding="utf-8")
        (work / ".bot").mkdir()
        (work / ".bot" / "run.py").write_text("x=1\n")

        # the user works from the workspace root and moves between projects inside it
        write_session(home, enc(work), "root.jsonl", [
            user(work, recent, "please fix fresh"),
            assistant(work, recent + 5, {"type": "tool_use", "name": "Edit", "input": {"file_path": str(fresh / "main.py")}},
                      {"type": "text", "text": "Fixed it."}),
            user(work, recent + 6, [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]),
            user(work, recent + 60, "now the other one"),
            assistant(work, recent + 65, {"type": "tool_use", "name": "Bash", "input": {"command": f'ls "{carried}"'}}),
            user(work, recent + 70, "<command-name>/clear</command-name>"),
            user(work, recent + 120, "thanks"),
        ])
        # a design chat that talks for a while before the first tool call
        write_session(home, enc(work), "chat.jsonl", [
            user(work, recent + 3600, "let's think about the next step first"),
            assistant(work, recent + 3605, {"type": "text", "text": "Sure."}),
            user(work, recent + 3660, "ok, go"),
            assistant(work, recent + 3665, {"type": "tool_use", "name": "Write", "input": {"file_path": str(carried / "plan.md")}}),
        ])
        # automation: a background tool in a hidden folder, and a `claude -p` run
        write_session(home, enc(work / ".bot"), "bot.jsonl", [
            user(work / ".bot", recent, f"edit {fresh / 'main.py'}"),
        ])
        write_session(home, enc(fresh) + "-p", "sdk.jsonl", [
            user(fresh, recent, "automated order", entrypoint="sdk-cli"),
        ])
        hist = [
            {"display": "bot", "project": str(work / ".bot"), "timestamp": int(recent * 1000)},
            {"display": "old", "project": str(stale), "timestamp": int(old * 1000)},
        ]
        (home / ".claude" / "history.jsonl").write_text("\n".join(json.dumps(h) for h in hist), encoding="utf-8")
        gone = home / ".claude" / "projects" / enc(work / "long gone")          # a ruin with no date at all
        (gone / "memory").mkdir(parents=True)
        (gone / "memory" / "MEMORY.md").write_text("- note\n", encoding="utf-8")
        os.utime(gone / "memory" / "MEMORY.md", (old, old))

        cls.home, cls.work, cls.fresh, cls.stale, cls.carried = home, work, fresh, stale, carried
        cls.out = t / "out"
        r = subprocess.run([PY, str(ROOT / "scripts" / "discover.py"), "--home", str(home), "--email", ME, "--since", cls.since,
                            "--out", str(cls.out / "candidates.json")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.cand = json.loads((cls.out / "candidates.json").read_text(encoding="utf-8"))
        r = subprocess.run([PY, str(ROOT / "scripts" / "collect.py"), "--candidates", str(cls.out / "candidates.json"),
                            "--home", str(home), "--since", cls.since, "--first-prompt", "--out", str(cls.out / "data.json")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.data = json.loads((cls.out / "data.json").read_text(encoding="utf-8"))
        cls.by_name = {i["name"]: i for i in cls.data["items"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def row(self, path):
        for c in self.cand["candidates"]:
            if os.path.normcase(c["path"]) == os.path.normcase(str(path)):
                return c
        return None

    def test_untouched_projects_are_left_out(self):
        self.assertEqual(self.row(self.stale)["reason"], "inactive")   # old commits, old files, freshly touched .git
        self.assertTrue(self.row(self.fresh)["include"])
        self.assertTrue(self.row(self.carried)["include"])
        self.assertEqual(set(self.by_name), {"Fresh", "Carried"})

    def test_undated_ruins_are_left_out(self):
        self.assertNotIn("gone", {r["name"] for r in self.cand["ruins"]})
        self.assertEqual(self.data["ruins"], [])

    def test_root_sessions_are_attributed_turn_by_turn(self):
        self.assertEqual((self.by_name["Fresh"]["prompts"], self.by_name["Fresh"]["sessions"]), (1, 1))
        self.assertEqual((self.by_name["Carried"]["prompts"], self.by_name["Carried"]["sessions"]), (4, 2))  # chat turns included

    def test_automated_prompts_do_not_count(self):
        heat = self.data["heat"]["prompts"]
        self.assertEqual(sum(map(sum, heat)), 5)                  # the five messages the user typed

    def test_first_words_come_from_the_turns(self):
        firsts = json.loads((self.out / "firsts.json").read_text(encoding="utf-8"))
        ids = {i["name"]: i["id"] for i in self.data["items"]}
        self.assertEqual(firsts[ids["Fresh"]], "please fix fresh")
        self.assertEqual(firsts[ids["Carried"]], "now the other one")

    def test_window_is_recorded(self):
        self.assertEqual(self.data["meta"]["since"], self.since)
        self.assertEqual(self.data["meta"]["from"], self.since)
        self.assertLess(self.by_name["Carried"]["date"], self.since)   # data.json keeps the real birth date

    def test_render_carries_older_projects_into_the_window(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import render
        d = json.loads(json.dumps(self.data))
        for i in d["items"]:
            i["line"] = "one line"
        rows = {i["name"]: i for i in render.clean(d)["items"]}
        self.assertEqual(rows["Carried"]["date"], self.since)
        self.assertTrue(rows["Carried"]["carried"])
        self.assertEqual(rows["Carried"]["line"], "接着做 · one line")
        self.assertFalse(rows["Fresh"].get("carried"))
        self.assertEqual(rows["Fresh"]["line"], "one line")

    def test_follow_up_issue_is_sized_by_project_count(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import render
        d = json.loads(json.dumps(self.data))
        d["items"] = [dict(d["items"][0], id=f"p{k:03d}", date=self.since) for k in range(12)]   # 12 projects, a few days
        journal_dimmed = lambda data: 'class="card dim" href="journal.html"' in render.gallery(render.styles(), "zh", data)
        self.assertTrue(journal_dimmed(d))                       # a first report this short reads as small data
        d["meta"]["issue"] = {"no": 2, "prev": 1}
        self.assertFalse(journal_dimmed(d))                      # a follow-up issue keeps the size of the work

    def test_dialogue_follows_the_turns(self):
        out = self.out / "dialogue"
        r = subprocess.run([PY, str(ROOT / "scripts" / "dialogue.py"), "--paths", str(self.out / "paths.json"), "--home", str(self.home),
                            "--recent", "5", "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        ids = {i["name"]: i["id"] for i in self.data["items"]}
        fresh = (out / f"{ids['Fresh']}.txt").read_text(encoding="utf-8")
        self.assertIn("U: please fix fresh", fresh)
        self.assertIn("A: Fixed it.", fresh)
        self.assertNotIn("now the other one", fresh)
        self.assertNotIn("automated order", fresh)

    def test_issue_snapshots_are_numbered(self):
        issues = [PY, str(ROOT / "scripts" / "issues.py")]
        data = self.out / "issue.json"
        data.write_text(json.dumps(self.data), encoding="utf-8")
        run = lambda *a: subprocess.run(issues + list(a) + ["--home", str(self.home)], capture_output=True, text=True)
        self.assertEqual(json.loads(run("last").stdout), {})
        self.assertEqual(run("save", "--data", str(data)).returncode, 0)
        last = json.loads(run("last").stdout)
        self.assertEqual((last["no"], last["to"]), (1, self.data["meta"]["to"]))
        self.assertEqual(run("start", "--data", str(data)).returncode, 0)
        self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["meta"]["issue"], {"no": 2, "prev": 1})
        run("save", "--data", str(data))
        self.assertEqual(json.loads(run("last").stdout)["no"], 2)
        self.assertTrue((self.home / ".vibe-journal" / "issues" / "002.json").exists())


class Pieces(unittest.TestCase):
    """Small parts checked on their own: where a drive-root project lives, dates fixed by classification,
    and which project a turn belongs to when it reads one project and edits another."""

    def test_drive_root_is_named_as_a_drive(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import collect
        self.assertEqual(collect.place(Path("D:/t2i2026"), True), "D 盘")
        self.assertEqual(collect.place(Path("D:/t2i2026"), False), "drive D")
        self.assertEqual(collect.place(Path("C:/code/atlas"), True), "code")

    def test_classification_can_fix_a_birth_date(self):
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as t:
            data, cls = Path(t) / "data.json", Path(t) / "classify.json"
            d = json.loads((ROOT / "examples" / "demo" / "small-zh.json").read_text(encoding="utf-8"))
            d["meta"]["to"] = "2026-09-30"
            data.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            cls.write_text(json.dumps({"items": {"p002": {"date": "2026-09-12"}, "p003": {"date": "2026-13-01"},
                                                 "p004": {"date": "2026-10-09"}}}), encoding="utf-8")
            r = subprocess.run([PY, str(ROOT / "scripts" / "apply.py"), "--data", str(data), "--classify", str(cls)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = {i["id"]: i for i in json.loads(data.read_text(encoding="utf-8"))["items"]}
            before = {i["id"]: i for i in d["items"]}
            self.assertEqual(out["p002"]["date"], "2026-09-12")               # a copied repo's real start
            self.assertEqual(out["p003"]["date"], before["p003"]["date"])      # not a date
            self.assertEqual(out["p004"]["date"], before["p004"]["date"])      # after the report ends
            self.assertIn("p003", r.stderr)
            self.assertIn("p004", r.stderr)

    def test_a_turn_belongs_to_the_project_it_edits(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import sessions
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as t:
            home, work = Path(t) / "home", Path(t) / "projects"
            mine, other = work / "rpg", work / "marble"
            now = time.time() - 3600
            read = lambda f: {"type": "tool_use", "name": "Read", "input": {"file_path": str(other / f)}}
            write_session(home, enc(work), "s.jsonl", [
                user(work, now, "borrow marble's physics for the rpg"),
                assistant(work, now + 5, read("a.js"), read("b.js"), read("c.js"),
                          {"type": "tool_use", "name": "Edit", "input": {"file_path": str(mine / "game.js")}}),
                user(work, now + 60, "how does marble do bounces?"),
                assistant(work, now + 65, read("bounce.js")),
            ])
            turns = sessions.scan(home, {"r": str(mine), "m": str(other)})["turns"]
            self.assertEqual([x["iid"] for x in turns], ["r", "m"])   # edits win; a turn that only reads goes by what it read

    def test_what_a_script_typed_is_not_counted_from_the_history_file_either(self):
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as t:
            home, proj = Path(t) / "home", Path(t) / "work" / "slime"
            proj.mkdir(parents=True)
            (proj / "README.md").write_text("# Slime\n", encoding="utf-8")
            (home / ".vibe-journal").mkdir(parents=True)
            (home / ".vibe-journal" / "config.json").write_text(json.dumps({"auto": ["^BOT"]}), encoding="utf-8")
            (home / ".claude").mkdir()
            now = time.time()
            (home / ".claude" / "history.jsonl").write_text("".join(json.dumps(dict(display=x, timestamp=int((now - 60 * k) * 1000), project=str(proj), sessionId=f"s{k}")) + "\n"
                                                                    for k, x in [*enumerate(["BOT: patrol", "make a slime", "/compact", "bigger", ""]), (3, "bigger")]), encoding="utf-8")
            cand = Path(t) / "candidates.json"
            cand.write_text(json.dumps(dict(candidates=[dict(path=str(proj), include=True)], ruins=[])), encoding="utf-8")
            r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "collect.py"), "--candidates", str(cand), "--out", str(Path(t) / "data.json"), "--home", str(home)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads((Path(t) / "data.json").read_text(encoding="utf-8"))["items"][0]["prompts"], 2)

    def test_only_what_the_user_typed_is_counted_across_live_and_archive(self):
        import gzip
        sys.path.insert(0, str(ROOT / "scripts"))
        import sessions
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as t:
            home, work, old = Path(t) / "home", Path(t) / "projects", Path(t) / "archive"
            now = time.time() - 86400
            a = dict(user(work, now, "make a slime game"), uuid="u1")
            summary = dict(user(work, now + 10, "This session is being continued from a previous conversation that ran out."), isCompactSummary=True)
            write_session(home, enc(work), "live.jsonl", [a, summary, dict(user(work, now + 20, "bigger slime"), uuid="u2")])
            write_session(home, enc(work), "resumed.jsonl", [a, dict(user(work, now + 30, "again"), uuid="u3")])          # starts with a copy
            write_session(home, enc(work), "launched.jsonl", [user(work, now + 40, "BOT: read the brief"), user(work, now + 50, "BOT is a nice name")])
            (home / ".vibe-journal").mkdir()
            (home / ".vibe-journal" / "config.json").write_text(json.dumps({"auto_first": ["^BOT"]}), encoding="utf-8")
            d = old / "projects" / enc(work)
            d.mkdir(parents=True)
            for name, text in (("gone", "from last month"), ("live", "a stale copy of a live session")):
                with gzip.open(d / f"{name}.jsonl.gz", "wt", encoding="utf-8") as f:
                    f.write(json.dumps(user(work, now - 86400 * 30, text)) + "\n")
            r = sessions.scan(home, {}, keep_text=True, archive=old)
            self.assertEqual([x["text"] for x in r["turns"]], ["from last month", "make a slime game", "bigger slime", "again", "BOT is a nice name"])
            self.assertEqual(r["sessions"], {"live", "resumed", "launched", "gone"})


if __name__ == "__main__":
    unittest.main()
