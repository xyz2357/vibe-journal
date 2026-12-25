"""One week told one sentence a screen, the small sister of year.py: the busiest day, the latest night, the project on
repeat, the words you said most, and a closing poster. In a plain voice, or with a dry sense of humour. No model calls.
How to: references/week.md.

  python scripts/week.py [--monday YYYY-MM-DD] [--tones plain | flip,memo,claude,plain] [--drop NAME_OR_FOLDER ...]
                         [--who NAME] [--archive DIR] [--out DIR]
  python scripts/week.py --data week.json [--tones ...] [--out DIR]      # build the page again from an edited week.json

Default: the last full week (Monday to Sunday). Writes <out>/week.json and <out>/index.html (default out:
~/.vibe-journal/runs/week-<monday>) and prints every name and quote that ends up in them. The page is weekly/week.html, in
Chinese only, one file that loads nothing from the network; publish it as an Artifact with capabilities {downloads: true}.

--tones: which voices the page can tell the week in; with more than one, the opening screen switches between them.
  plain, flip (the plain lines with an aside after them), memo (an official circular on red-letterhead paper), claude
  (Claude talks about you).
--drop: a project by the name it has on the page, or a folder: the page is made as if it did not exist, so nothing
  said in it is quoted or counted.
--who: whose week it is, for a page other people will see (without it the page only says "you").

Optional ~/.vibe-journal/config.json, besides auto and auto_first (see sessions.py):
  {"names": {"folder name or full path": "name to show"}, "drop": [folders to leave out every time],
   "split": [folders whose sub-folders count as separate projects]}

It quotes the user's own messages: real data, never for a repository.
"""
import argparse
import datetime as dt
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessions
from quotes import NOISE, said, short

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "weekly" / "week.html"
TONES = ("plain", "flip", "memo", "claude")
WEEKDAY = "一二三四五六日"
SHARDS = 3
_all = sessions.transcripts
SPLIT_NAME = re.compile(r" —— | — | - |：| · | / | \((?!\d)")


# ---------- which projects ----------
def monday_of(d):
    return d - dt.timedelta(days=d.weekday())


def ts(day, end=False):
    d = dt.datetime.combine(dt.date.fromisoformat(day) + dt.timedelta(days=1 if end else 0), dt.time())
    return d.timestamp() - (1 if end else 0)


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def short_name(title):
    """README titles run long ("Paper boats · a small game (demo)"): keep the part before the first separator."""
    n = SPLIT_NAME.split(title)[0].strip() or title
    if width(n) > 24:
        while width(n) > 22:
            n = n[:-1]
        n = n.rstrip() + "…"
    return n


def key(p):
    return os.path.normcase(os.path.normpath(p))


def load_config(home, path=None):
    c = {}
    folder = Path(home) / ".vibe-journal"
    for f in [Path(path)] if path else [folder / "weekly-config.json", folder / "config.json"]:   # the first is an older name
        try:
            c.update(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return dict(split={key(p) for p in c.get("split", [])}, drop=list(c.get("drop", [])),
                names={k.lower(): v for k, v in (c.get("names") or {}).items()})


def project_list(candidates, cfg):
    out = []
    for c in candidates:
        if not c.get("include"):
            continue
        if key(c["path"]) in cfg["split"] and Path(c["path"]).is_dir():
            out += [str(d) for d in sorted(Path(c["path"]).iterdir()) if d.is_dir() and not d.name.startswith(".")]
        else:
            out.append(c["path"])
    return out


def display(path, title, has_title, cfg):
    p = Path(path)
    for k in (str(p).lower(), p.name.lower()):
        if k in cfg["names"]:
            return cfg["names"][k]
    return short_name(title) if has_title else p.name


def run(script, *args):
    r = subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"{script} failed:\n{r.stderr}")


def inventory(a, cfg, tmp, since=None, until=None, drop=()):
    """Projects for a window (or all time): {id: path} for sessions.scan, {id: (name, birth date)} for the page.

    A dropped project stays in the first and is missing from the second: visible() then takes its messages out. Were it
    missing from both, what was said there would go to the project the same session worked on before it, and be quoted
    under that name."""
    window = (["--since", since] if since else []) + (["--until", until] if until else [])
    emails = sum((["--email", e] for e in a.email), [])
    run("discover.py", "--home", a.home, "--out", str(tmp / "candidates.json"), *window, *emails)
    cand = json.loads((tmp / "candidates.json").read_text(encoding="utf-8"))["candidates"]
    (tmp / "projects.txt").write_text("\n".join(project_list(cand, cfg)) + "\n", encoding="utf-8")
    run("collect.py", "--candidates", str(tmp / "candidates.json"), "--projects", str(tmp / "projects.txt"),
        "--home", a.home, "--out", str(tmp / "data.json"), "--no-chats", *window)
    data = json.loads((tmp / "data.json").read_text(encoding="utf-8"))
    paths = json.loads((tmp / "paths.json").read_text(encoding="utf-8"))
    info = {i["id"]: (display(paths[i["id"]], i["name"], i["has_title"], cfg), i["date"]) for i in data["items"]}
    places = sessions.with_aliases(paths, cand)
    for n, d in enumerate([*cfg["drop"], *drop]):
        inside = lambda p: key(p) == key(d) or key(p).startswith(key(d) + os.sep)
        folder = Path(d).is_absolute()
        gone = [i for i in info if (inside(paths[i]) if folder else d.lower() in (info[i][0].lower(), Path(paths[i]).name.lower()))]
        if folder:
            places.setdefault(f"!{n}", d)
        elif not gone and d in drop:
            sys.exit(f"--drop {d}: no project has this name. This week: {', '.join(sorted(x[0] for x in info.values()))}")
        for i in gone:
            del info[i]
    return places, info


def horizon(home):
    """First Monday whose whole week still has its transcripts on disk (Claude Code deletes them after about 30 days)."""
    files = list((Path(home) / ".claude" / "projects").glob("*/*.jsonl"))
    if not files:
        return monday_of(dt.date.today()) + dt.timedelta(days=7)
    oldest = dt.date.fromtimestamp(min(f.stat().st_mtime for f in files)) + dt.timedelta(days=1)
    return oldest + dt.timedelta(days=(7 - oldest.weekday()) % 7)


def _shard(job):
    files, home, places, since, until = job
    sessions.transcripts = lambda *_: files
    try:
        return sessions.scan(home, places, since, until, keep_text=True)["turns"]
    finally:
        sessions.transcripts = _all


def read_turns(home, archive, places, since, until):
    """What the user typed, from the transcripts written to since the week began. They can add up to gigabytes (pictures
    and tool output are in there too), so big ones are read by three processes."""
    size = {f: f.stat() for f in _all(home, archive)}
    files = sorted((f for f in size if size[f].st_mtime >= since), key=lambda f: -size[f].st_size)
    if sum(size[f].st_size for f in files) < 200e6:
        return _shard((files, home, places, since, until))
    with Pool(SHARDS) as p:
        parts = p.map(_shard, [(files[k::SHARDS], home, places, since, until) for k in range(SHARDS)])
    seen, out = set(), []
    for t in sorted((t for x in parts for t in x), key=lambda t: t["t"]):      # a resumed session repeats its opening
        k = (round(t["t"], 3), t["text"][:80])
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out


def visible(turns, info):
    """Without what was said in dropped projects. Messages outside any project (iid None) stay: counted, never quoted."""
    return [t for t in turns if t["iid"] is None or t["iid"] in info]


# ---------- numbers ----------
def hours(times):
    """Wall-clock hours with a session going: each turn counts until the next turn of its session,
    at most 20 minutes; parallel sessions overlap, so take the union."""
    spans = []
    for t in times.values():
        t = sorted(t)
        spans += [(x, x + min(y - x, 1200)) for x, y in zip(t, t[1:] + [t[-1] + 300])]
    secs, end = 0, 0
    for x, y in sorted(spans):
        if y > end:
            secs += y - max(x, end)
            end = y
    return round(secs / 3600)


def record(monday, events, info, est=False):
    """events: (epoch, project id or None, session id or None). est: counted from an incomplete source."""
    per_day, late, sess = [0] * 7, 0, defaultdict(list)
    days = defaultdict(lambda: [0] * 7)
    for t, iid, sid in events:
        d = dt.datetime.fromtimestamp(t)
        k = (d.date() - monday).days
        if not 0 <= k < 7:
            continue
        per_day[k] += 1
        late += d.hour < 5
        if iid in info:
            days[iid][k] += 1
        if sid:
            sess[sid].append(t)
    projects = []
    for iid, ds in sorted(days.items(), key=lambda kv: (-sum(kv[1]), info[kv[0]][0].lower())):
        name, born = info[iid]
        b = (dt.date.fromisoformat(born) - monday).days if born else None
        projects.append(dict(name=name, turns=sum(ds), days=ds, born=b if b is not None and 0 <= b < 7 else None))
    turns = sum(per_day)
    return dict(week=monday.isoformat(), est=est and turns > 0, turns=turns, late=late, per_day=per_day,
                sessions=None if est else len(sess), hours=None if est else hours(sess),
                new=sum(p["born"] is not None for p in projects), projects=projects,
                made=dt.datetime.now().isoformat(timespec="seconds"))


# ---------- moments ----------
def moment(t, name, quote=True):
    d = dt.datetime.fromtimestamp(t["t"])
    return dict(day=f"{d.month}月{d.day}日", weekday="周" + WEEKDAY[d.weekday()], time=d.strftime("%H:%M"),
                project=name, said=short(t["said"]) if quote and t["said"] else None)


def moments(monday, turns, info):
    """turns: sessions.scan turns with text ({t, iid, session, text}); info: {iid: (name, birth date)}."""
    rec = record(monday, [(t["t"], t["iid"], t["session"]) for t in turns], info)
    sunday = monday + dt.timedelta(days=6)
    lo, hi = ts(monday.isoformat()), ts(sunday.isoformat(), True)
    turns = sorted((t for t in turns if lo <= t["t"] <= hi), key=lambda t: t["t"])
    own = [dict(t, said=said(t.get("text"))) for t in turns if t["iid"] in info]
    name = lambda t: info[t["iid"]][0]
    hour = lambda t: dt.datetime.fromtimestamp(t["t"]).hour
    out = dict(week=rec["week"], until=min(sunday, max(monday, dt.date.today())).isoformat(), weekno=monday.isocalendar()[1],
               turns=rec["turns"], sessions=rec["sessions"], hours=rec["hours"], late=rec["late"], new=rec["new"],
               per_day=rec["per_day"], projects=[dict(name=p["name"], turns=p["turns"], born=p["born"]) for p in rec["projects"]],
               by_hour=[0] * 24, latest=None, top_day=None, top=None, phrases=[], longest=None, talk=None)
    for t in turns:
        out["by_hour"][hour(t)] += 1
    if not own:
        return out

    # the latest moment before 5 a.m. that has words to quote (a paste or a command at 4:59 says nothing); "last": nothing
    # at all was said later at night, so the page may call it the latest
    clock = lambda t: dt.datetime.fromtimestamp(t["t"]).time()
    night = [t for t in own if hour(t) < 5]
    if night:
        t = max(night, key=lambda t: (bool(t["said"]), clock(t)))
        out["latest"] = dict(moment(t, name(t)), last=clock(t) == max(clock(x) for x in turns if hour(x) < 5))

    k = rec["per_day"].index(max(rec["per_day"]))
    that = [t for t in own if (dt.date.fromtimestamp(t["t"]) - monday).days == k]
    top_day = monday + dt.timedelta(days=k)
    out["top_day"] = dict(day=f"{top_day.month}月{top_day.day}日", weekday="周" + WEEKDAY[k], turns=rec["per_day"][k],
                          projects=[p for p, _ in Counter(name(t) for t in that).most_common(3)],
                          rare=any(len({t["iid"] for t in own if (dt.date.fromtimestamp(t["t"]) - monday).days == d}) > 1 for d in range(7)))

    per = defaultdict(list)
    for t in own:
        per[t["iid"]].append(t)
    fav = max(per, key=lambda i: len(per[i]))
    first = next((t for t in per[fav] if t["said"]), per[fav][0])
    born = info[fav][1]
    out["top"] = dict(name=info[fav][0], turns=len(per[fav]), days=len({dt.date.fromtimestamp(t["t"]) for t in per[fav]}),
                      new=bool(born) and monday.isoformat() <= born <= sunday.isoformat(), first=moment(first, info[fav][0]))

    # short things said more than once; strings with digits or letters are game moves and codes ("1 e4e5")
    words = Counter(t["said"].rstrip("。！!～~ ") for t in own if t["said"] and len(t["said"]) <= 6)
    out["phrases"] = [[w, n] for w, n in words.most_common() if n > 1 and not re.search(r"[0-9A-Za-z]", w)][:5]

    sess = defaultdict(list)
    for t in own:
        sess[t["session"]].append(t)
    long = max(sess.values(), key=lambda s: (s[-1]["t"] - s[0]["t"], len(s)))
    out["longest"] = dict(turns=len(long), hours=round((long[-1]["t"] - long[0]["t"]) / 3600),
                          start=moment(long[0], name(long[0]), quote=False), end=moment(long[-1], name(long[-1])))

    # how long a message usually is, yours and Claude's reply to it (medians: one long paste would swamp a mean)
    you = [len(t["text"].strip()) for t in own if (t.get("text") or "").strip() and not NOISE.match(t["text"].strip())]
    back = [sum(map(len, t["replies"])) for t in own if t.get("replies")]
    if you and back:
        out["talk"] = dict(you=round(statistics.median(you)), claude=round(statistics.median(back)))
    return out


# ---------- page ----------
def build(data, dst, tones=("plain",)):
    """Inline the week into weekly/week.html. tones: the voices it can be told in, the first one is shown first."""
    bad = [t for t in tones if t not in TONES]
    if bad or not tones:
        raise ValueError(f"tones must be some of {', '.join(TONES)}: {bad or 'none given'}")
    # only the two lines in the script: the header comment names the placeholders too, and a quote with "-->" in it
    # would end that comment early
    page = (PAGE.read_text(encoding="utf-8").replace("const TONES = __TONES__;", f"const TONES = {json.dumps(list(tones))};", 1)
            .replace("const D = __DATA__;", "const D = " + json.dumps(data, ensure_ascii=False).replace("</", r"<\/") + ";", 1))
    span = " — ".join(data[k][5:].replace("-", ".") for k in ("week", "until"))
    page = page.replace("<title>vibe 周报</title>", f"<title>vibe 周报{'' if tones[0] == 'plain' else '（吐槽版）'} {span}</title>", 1)
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp")
    tmp.write_bytes(page.encode("utf-8"))
    os.replace(tmp, dst)
    return dst


def contents(data):
    """What the page gives away, for whoever has to look before it goes out."""
    out = [f"{data['week']} to {data['until']}: {data['turns']} messages, {data['sessions']} sessions, {len(data['projects'])} projects, {data['new']} new"]
    if data["projects"]:
        out.append("names: " + " · ".join(f"{p['name']} ({p['turns']})" for p in data["projects"]))
    for what, m in (("latest night", data["latest"]), ("most talked-about project", (data["top"] or {}).get("first")),
                    ("end of the longest session", (data["longest"] or {}).get("end"))):
        if m and m["said"]:
            out.append(f"quote, {what}: {m['day']} {m['time']} [{m['project']}] {m['said']}")
    if data["phrases"]:
        out.append("said most: " + " · ".join(f"{w} x{n}" for w, n in data["phrases"]))
    return out


def scripted(turns):
    """Long openings that repeat: probably typed by a script, not by the user."""
    heads = Counter(t["text"].strip()[:16] for t in turns if len(t["text"]) > 100)
    return [f"{n} times: {h!r}" for h, n in heads.most_common(5) if n >= 3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--monday", help="YYYY-MM-DD, any day of the week you want (default: last full week)")
    ap.add_argument("--tones", default="plain", help=f"comma-separated, some of {','.join(TONES)}; the first shows first")
    ap.add_argument("--drop", action="append", default=[], help="a project name or folder to leave out")
    ap.add_argument("--who", help="whose week it is, for a page other people will see")
    ap.add_argument("--data", help="an edited week.json: build the page from it, read nothing else")
    ap.add_argument("--out", help="default ~/.vibe-journal/runs/week-<monday>")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--archive", help="folder with saved transcripts (projects/*/*.jsonl.gz)")
    ap.add_argument("--config", help="default ~/.vibe-journal/config.json")
    ap.add_argument("--email", action="append", default=[], help="extra git author emails that count as the user")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tones = [t.strip() for t in a.tones.split(",") if t.strip()]
    if a.data:
        data, notes = json.loads(Path(a.data).read_text(encoding="utf-8")), []
        out = Path(a.out or Path(a.data).parent)
        out.mkdir(parents=True, exist_ok=True)
    else:
        this = monday_of(dt.date.today())
        monday = monday_of(dt.date.fromisoformat(a.monday)) if a.monday else this - dt.timedelta(days=7)
        if monday > this:
            sys.exit(f"the week of {monday} has not started")
        since, until = monday.isoformat(), (monday + dt.timedelta(days=6)).isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            places, info = inventory(a, load_config(a.home, a.config), Path(tmp), since, until, a.drop)
        turns = visible(read_turns(Path(a.home), a.archive, places, ts(since), ts(until, True)), info)
        data = moments(monday, turns, info)
        here = {info[t["iid"]][0]: places[t["iid"]] for t in turns if t["iid"]}
        notes = [f"folder of {n}: {p}" for n, p in here.items()] + [f"CHECK, a long opening that repeats, {s}: if a script types it, add a pattern to auto in ~/.vibe-journal/config.json and run again" for s in scripted(turns)]
        if monday < horizon(a.home) and not a.archive:
            notes.append("CHECK, Claude Code has already deleted some of its records from that week: every number may be too low, tell the user")
        out = Path(a.out or Path(a.home) / ".vibe-journal" / "runs" / f"week-{since}")
        out.mkdir(parents=True, exist_ok=True)
    if a.who:
        data["who"] = a.who
    (out / "week.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    page = build(data, out / "index.html", tones)
    print("\n".join([*contents(data), *notes, str(page)]))


if __name__ == "__main__":
    main()
