"""Turn confirmed candidates into stage-A report data (no model involved).

  python scripts/collect.py --candidates work/candidates.json --out work/data.json [--lang en] [--since ...] [--until ...]

Reads, per project: README first heading / index.html <title> / package.json description (for a name),
own git commit timestamps, file counts and modification times. Never reads other file contents.
Prompt and session counts come from Claude Code transcripts, attributed turn by turn by the paths in
each turn's tool calls (scripts/sessions.py), so sessions opened in a workspace folder still count for
the project they worked on; history.jsonl fills in the time before the oldest transcript on disk.
Prompt text is read only with --first-prompt.

Writes:
  data.json    the report data contract (references/schema.md), stage A: line/cat/st/fam are null
  paths.json   private map {item id: absolute path} for the scanning step; never goes into a page
  firsts.json  only with --first-prompt (needs the user's consent): {item id: first prompt typed there}
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path

import sessions

SKIP = {"node_modules", ".git", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next", ".cache",
        "site-packages", ".godot", ".import", "Lib", "Scripts", ".pnpm-store", "vendor", "target", "out"}
CODE = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".html", ".css", ".gd", ".cs", ".rs", ".go", ".java", ".kt",
        ".swift", ".md", ".json", ".toml", ".yaml", ".yml", ".ipynb", ".lua", ".c", ".cpp", ".h"}
GENERIC_DESC = {"", "a vite project", "my app", "description", "todo"}
# first headings that are section names rather than a project's title
SECTION_RE = re.compile(r"^(how to|install|installation|usage|getting started|introduction|overview|features|"
                        r"table of contents|contents|requirements|setup|quick ?start|readme|license|changelog|todo|notes|"
                        r"安装|使用|用法|简介|介绍|目录|说明|快速开始|功能)(?:[^a-z]|$)", re.I)


def title_of(p):
    """Best-effort project name from files a person would read first."""
    def from_dir(d):
        for fn in ("README.md", "readme.md", "README.MD", "Readme.md", "README.txt", "README"):
            f = d / fn
            if f.is_file():
                try:
                    for line in f.open(encoding="utf-8", errors="ignore"):
                        m = re.match(r"\s*#\s+(.+?)\s*#*\s*$", line)
                        if m:
                            if SECTION_RE.match(m.group(1).strip(" 📘🚀📦✨🎨")):
                                break
                            return clean_title(m.group(1))
                except OSError:
                    pass
        f = d / "index.html"
        if f.is_file():
            try:
                m = re.search(r"<title>([^<]+)</title>", f.read_text(encoding="utf-8", errors="ignore")[:20000], re.I)
                if m and m.group(1).strip():
                    return clean_title(m.group(1))
            except OSError:
                pass
        f = d / "package.json"
        if f.is_file():
            try:
                desc = (json.loads(f.read_text(encoding="utf-8")).get("description") or "").strip()
                if desc.lower() not in GENERIC_DESC:
                    return clean_title(desc)
            except Exception:
                pass
        return None

    t = from_dir(p)
    if t:
        return t
    subs = [d for d in p.iterdir() if d.is_dir() and not d.name.startswith(".") and d.name not in SKIP] if p.is_dir() else []
    if len(subs) == 1:  # a wrapper folder around one real project
        return from_dir(subs[0])
    return None


def clean_title(s):
    s = re.sub(r"[`*_]+", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:48] if s else None


def own_commits(p, emails):
    if not (p / ".git").exists():
        return []
    try:
        r = subprocess.run(["git", "-C", str(p), "log", "--all", "--format=%at %ae"], capture_output=True, text=True,
                           timeout=60, encoding="utf-8", errors="ignore")
    except Exception:
        return []
    out = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and (not emails or parts[1].lower() in emails):
            out.append(int(parts[0]))
    return sorted(out)


def place(p, zh):
    """The folder a project sits in, as a reader would say it: a drive root reads "D 盘" / "drive D", not "D:\\"."""
    if p.parent.name:
        return p.parent.name
    drive = (p.drive or "").rstrip(":")
    if not drive:
        return str(p.parent)
    return f"{drive} 盘" if zh else f"drive {drive}"


def walk_stats(p):
    files, mtimes = 0, []
    for dirpath, dirnames, filenames in os.walk(p):
        dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith(".")]
        for fn in filenames:
            files += 1
            if os.path.splitext(fn)[1].lower() in CODE:
                try:
                    mtimes.append(os.stat(os.path.join(dirpath, fn)).st_mtime)
                except OSError:
                    pass
        if files > 50000:
            break
    return files, sorted(mtimes)


def birth_time(p):
    try:
        st = os.stat(p)
    except OSError:
        return None
    return getattr(st, "st_birthtime", None) or (st.st_ctime if os.name == "nt" else None)


def to_ts(day):
    return dt.datetime.fromisoformat(day).timestamp() if day else None


def grid_of(stamps):
    g = [[0] * 24 for _ in range(7)]
    for t in stamps:
        d = dt.datetime.fromtimestamp(t)
        g[d.weekday()][d.hour] += 1
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--projects", help="optional text file, one path per line, overriding the candidate list")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default="zh", choices=["zh", "en"])
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--first-prompt", action="store_true", help="also save each project's first prompt (private)")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--no-chats", action="store_true", help="names and dates only: leave the transcripts alone, count no messages")
    ap.add_argument("--archive", help="folder with saved transcripts (projects/*/*.jsonl.gz) older than Claude Code keeps")
    a = ap.parse_args()

    cand = json.loads(Path(a.candidates).read_text(encoding="utf-8"))
    emails = set(cand.get("git_emails") or [])
    rows = {os.path.normcase(c["path"]): c for c in cand["candidates"]}
    if a.projects:
        paths = [l.strip() for l in Path(a.projects).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    else:
        paths = [c["path"] for c in cand["candidates"] if c["include"]]
    since, until = to_ts(a.since), (to_ts(a.until) + 86399 if a.until else None)

    items, commit_stamps = [], []
    for path in paths:
        p = Path(path)
        if not p.exists():
            continue
        c = rows.get(os.path.normcase(path), {})
        commits = own_commits(p, emails)
        files, mtimes = walk_stats(p)
        evidence = [t for t in (commits[0] if commits else None, to_ts(c.get("first_seen")), birth_time(p)) if t]
        if evidence:
            born = min(evidence)
            sane = [m for m in mtimes if m >= born - 30 * 86400]
            if sane:
                born = min(born, sane[0])
        elif mtimes:
            born = mtimes[max(0, int(len(mtimes) * 0.05) - 1)]  # robust against unzipped files with ancient dates
        else:
            born = os.stat(p).st_mtime
        last = max([born] + ([commits[-1]] if commits else []) + ([to_ts(c["last_seen"])] if c.get("last_seen") else [])
                   + ([mtimes[-1]] if mtimes else []))
        if (since and last < since) or (until and born > until):
            continue
        title = title_of(p)
        in_range = [t for t in commits if (not since or t >= since) and (not until or t <= until)]
        commit_stamps += in_range
        items.append(dict(path=str(p), name=title or p.name, has_title=bool(title), born=born, last=last,
                          commits=len(in_range), files=files, prompts=c.get("prompts", 0), sessions=c.get("sessions", 0),
                          where=place(p, a.lang == "zh")))

    items.sort(key=lambda i: (i["born"], i["name"].lower()))
    day = lambda t: dt.datetime.fromtimestamp(t).strftime("%Y-%m-%d")
    out_items, private = [], {}
    for k, i in enumerate(items):
        iid = f"p{k + 1:03d}"
        private[iid] = i["path"]
        out_items.append(dict(id=iid, name=i["name"], has_title=i["has_title"], date=day(i["born"]), last=day(i["last"]),
                              commits=i["commits"], files=i["files"], prompts=i["prompts"], sessions=i["sessions"],
                              where=i["where"], line=None, cat=None, st=None, fam=None, tags=[], sensitive=None))
    # what the user typed, per project: session transcripts turn by turn (sessions.py), plus history.jsonl
    # for the time before the oldest transcript still on disk (Claude Code deletes transcripts after ~30 days)
    places = sessions.with_aliases(private, cand["candidates"])
    scanned = (dict(turns=[], earliest=None, sessions=set()) if a.no_chats else
               sessions.scan(a.home, places, since, until, keep_text=a.first_prompt, archive=a.archive))
    in_range = lambda t: (not since or t >= since) and (not until or t <= until)
    prompt_stamps, firsts, sess, seen = [], {}, {}, set()
    counts = {iid: 0 for iid in private}
    matcher = sessions.Matcher(places)
    hist = Path(a.home) / ".claude" / "history.jsonl"
    typed_by_script = sessions.auto_rules(a.home)[0]
    if hist.exists() and not a.no_chats:
        for line in hist.open(encoding="utf-8", errors="ignore"):
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = (o.get("timestamp") or 0) / 1000
            if not t or not in_range(t) or (o["sessionId"] in scanned["sessions"] if o.get("sessionId")
                                            else scanned["earliest"] and t >= scanned["earliest"]):
                continue    # already counted from its transcript (records before late 2025 carry no session id)
            said = (o.get("display") or "").strip()
            if not said or said.startswith("/") or sessions.skipped_cwd(o.get("project"), a.home) or (typed_by_script and typed_by_script.search(said)):
                continue    # a command such as /compact is not a message; the transcripts leave them out too
            if (round(t, 3), said[:80]) in seen:
                continue    # the same line written twice (year.py drops them the same way)
            seen.add((round(t, 3), said[:80]))
            prompt_stamps.append(t)
            iid = matcher.owner(o["project"]) if o.get("project") else None
            if iid:
                counts[iid] += 1
                text = said if a.first_prompt else ""
                if text and (iid not in firsts or t < firsts[iid][0]):
                    firsts[iid] = (t, text[:200])
    for turn in scanned["turns"]:
        prompt_stamps.append(turn["t"])
        iid = turn["iid"]
        if not iid:
            continue
        counts[iid] += 1
        sess.setdefault(iid, set()).add(turn["session"])
        if a.first_prompt and (iid not in firsts or turn["t"] < firsts[iid][0]):
            firsts[iid] = (turn["t"], turn["text"][:200])
    last_turn = {}
    for turn in scanned["turns"]:
        if turn["iid"]:
            last_turn[turn["iid"]] = turn["t"]
    for it in out_items:
        it["prompts"], it["sessions"] = counts[it["id"]], len(sess.get(it["id"], ()))
        if it["id"] in last_turn:
            it["last"] = max(it["last"], day(last_turn[it["id"]]))
    roots = {}
    for i in out_items:
        roots[i["where"]] = roots.get(i["where"], 0) + 1
    ruins = []
    for r in cand.get("ruins") or []:
        if (r.get("encoded") and ("Temp" in r["encoded"] or "-burn" in r["encoded"])) or not r.get("name"):
            continue
        if since and (not r.get("last") or to_ts(r["last"]) < since):
            continue  # undated ruins can't be placed in a dated report
        name = r["name"]
        if r.get("encoded"):
            for root_path in {str(Path(x).parent) for x in private.values()}:
                enc = re.sub(r"[^A-Za-z0-9]", "-", root_path)
                if r["encoded"].startswith(enc + "-"):
                    name = r["encoded"][len(enc) + 1:].strip("-") or name
                    break
        if name not in ruins:
            ruins.append(name)
    zh = a.lang == "zh"
    data = dict(
        version=1, lang=a.lang,
        meta=dict(subject="你" if zh else "you", **{"from": a.since or (out_items[0]["date"] if out_items else None)},
                  to=a.until or dt.date.today().isoformat(), since=a.since, roots=sorted(roots, key=lambda r: -roots[r]), issue=None),
        categories=[], status_names=["想法", "原型", "能玩能用", "已上线"] if zh else ["Idea", "Prototype", "Usable", "Shipped"],
        items=out_items,
        heat=dict(commits=grid_of(commit_stamps) if commit_stamps else None, prompts=grid_of(prompt_stamps) if prompt_stamps else None),
        milestones=[], ruins=ruins, texts={},
    )
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (out.parent / "paths.json").write_text(json.dumps(private, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.first_prompt:
        (out.parent / "firsts.json").write_text(json.dumps({k: v[1] for k, v in sorted(firsts.items())}, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    named = sum(i["has_title"] for i in out_items)
    print(f"{len(out_items)} projects, {named} with a readable name, {len(commit_stamps)} own commits, "
          f"{len(prompt_stamps)} prompts, {len(ruins)} ruins -> {out}")


if __name__ == "__main__":
    main()
