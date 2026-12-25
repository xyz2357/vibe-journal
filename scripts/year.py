"""A year told one sentence a screen, the way NetEase Cloud Music's year-end report does it: the first thing you asked
for, the longest silence, every day on one calendar, what you kept coming back to, the latest night, and a closing
poster. No model calls; the model only picks a few moments worth telling (stories.json). How to: references/year.md.

  python scripts/year.py --work WORK [--archive DIR] [--stories FILE] [--extra FILE] [--share FILE | --public]
                         [--styles] [--out DIR] [--rescan]

WORK holds data.json, paths.json and candidates.json of a report on one year (discover.py + collect.py
--since <year>-01-01, then apply.py), and optionally covers/<id>.jpg (covers.py). Writes <out>/index.html (default out:
WORK/year), and into WORK: year.json (the numbers) and check.txt (every quote with what was said around it, and numbers
typed by hand). The page is yearly/year.html, in Chinese only; publish it as an Artifact with capabilities
{downloads: true}. Reading every transcript takes about a minute, so the messages are kept in WORK/turns.json;
--rescan reads them again.

--styles: the report styles rendered into the same out folder (render.py --out <out> --back) are linked from the last
screen. Render them first: render.py writes its own index.html, which this one replaces.

stories.json:
  {"keyword": {"word": "...", "line": "..."}, "front": [...], "hide": [...], "screens": [{"name", "after", "lines"}]}
  screens: after = name of the screen before it; one that carries the name of a screen the page already has replaces it.
  lines: [kind, text]. kind: when, clock, L (a line), sm (small), num, title, huge, A (an aside in brackets), Q (a quote),
  me (a quote as a bubble).
  A quote is never typed by hand (and one that holds a path, an email address or a key is refused): {"at": "05-25 14:50", "has": "part of it", "upto": 40} looks up what was said then.
  For when and clock, {"at": "05-25 14:50"} writes that date and time ("day": true: only the date).
  Numbers are not typed by hand either:
    {n:regex}                         messages that match
    {turns:05-01..05-31}              messages in those days
    {gap:05-25 14:08..05-25 14:50}    time between two messages, in words
    {cat:name}                        projects in a category
    {y:projects}, {y:months.4.born}   anything in year.json
    {x:key}                           a number from extra.json
  <b> and <span class=p> are allowed.
extra.json, all optional: {"note": a line under the total, for a year with known gaps (transcripts lost, another
  computer), "done": {"n", "nights", "empty", "from"}: a nightly done-list, "merge": {folder: name of the
  project folder it is a branch or copy of}, and any number a story uses}.

It quotes the user's own messages: real data. The page is private until the user shares it.
"""
import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessions
from quotes import private, said, short

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "yearly" / "year.html"
WEEKDAY = "一二三四五六日"
SHARDS = 3
_all = sessions.transcripts


def when(t):
    return dt.datetime.fromtimestamp(t["t"])


def stamp(t):
    return when(t).strftime("%m-%d %H:%M")


def day_zh(d):
    return f"{d.month} 月 {d.day} 日"


def clock_zh(d):
    h = d.hour
    part = "凌晨" if h < 5 else "早上" if h < 9 else "上午" if h < 12 else "中午" if h < 14 else "下午" if h < 18 else "晚上"
    return f"{part} {h - 12 if h > 12 else h}:{d.minute:02d}"


def gap_zh(seconds):
    m = round(abs(seconds) / 60)
    if m < 60:
        return f"{m} 分钟"
    if m < 1440:
        return f"{m // 60} 小时" + (f" {m % 60} 分钟" if m % 60 and m < 600 else "")
    return f"{m // 1440} 天"


def first_line(t):
    """What can be quoted of a message: its first line, or None (a paste, a command, a path)."""
    return said(t["text"].strip().split("\n")[0])


# ---------- reading ----------
def _shard(job):
    k, home, archive, places, since, until = job
    files = sorted(_all(home, archive), key=lambda f: -f.stat().st_size)
    sessions.transcripts = lambda *_: files[k::SHARDS]
    r = sessions.scan(home, places, since, until, keep_text=True)
    return [dict(t=t["t"], iid=t["iid"], text=t["text"][:3000], uid=t["session"]) for t in r["turns"]], r["sessions"]


def read_turns(home, archive, places, since, until):
    """Everything the user typed in the window: transcripts (live and archived), and history.jsonl for the sessions
    whose transcripts are gone."""
    with Pool(SHARDS) as p:
        parts = p.map(_shard, [(k, home, archive, places, since, until) for k in range(SHARDS)])
    known = set().union(*(s for _, s in parts))
    out = [t for a, _ in parts for t in a]
    m = sessions.Matcher(places)
    hist = Path(home) / ".claude" / "history.jsonl"
    rules = sessions.auto_rules(home)[0]
    for line in hist.open(encoding="utf-8", errors="replace") if hist.exists() else ():
        try:
            h = json.loads(line)
        except ValueError:
            continue
        t, x, cwd = (h.get("timestamp") or 0) / 1000, (h.get("display") or "").strip(), h.get("project")
        if not since <= t <= until or h.get("sessionId") in known or sessions.skipped_cwd(cwd, home) or not x or x.startswith("/") or (rules and rules.search(x)):
            continue
        out.append(dict(t=t, iid=m.owner(cwd) if cwd else None, text=x[:3000], uid=h.get("sessionId")))
    seen, clean = set(), []
    for t in sorted(out, key=lambda t: t["t"]):       # a resumed session split over two shards repeats its opening
        k = (round(t["t"], 3), t["text"][:80])
        if k not in seen:
            seen.add(k)
            clean.append(t)
    return clean


def window(data):
    """First and last day of the year the report covers."""
    return data["meta"].get("since") or data["meta"]["from"], data["meta"]["to"]


def load_turns(work, home=None, archive=None, extra=None, rescan=False):
    """WORK/turns.json, read from the transcripts the first time."""
    load = lambda n: json.loads((work / n).read_text(encoding="utf-8"))
    cache = work / "turns.json"
    if rescan or not cache.exists():
        paths = load("paths.json")
        places = sessions.with_aliases(paths, load("candidates.json")["candidates"])
        at = {Path(p).name: i for i, p in paths.items()}
        for k, (src, into) in enumerate((extra or {}).get("merge", {}).items()):
            if into in at:
                places[f"{at[into]}@x{k}"] = src
        lo, hi = window(load("data.json"))
        lo, hi = dt.datetime.fromisoformat(lo).timestamp(), dt.datetime.fromisoformat(hi).timestamp() + 86399
        cache.write_text(json.dumps(read_turns(home or Path.home(), archive, places, lo, hi), ensure_ascii=False), encoding="utf-8")
    return load("turns.json")


def decide(data, share=None, public=False):
    """(data, ids not to name) for a page others will see. share.json as in render.py: id -> keep, drop or {name}; a
    flagged project without a decision is dropped. The totals still count everything."""
    if not (share or public):
        return data, frozenset()
    items, out = [], set()
    for i in data["items"]:
        d = (share or {}).get(i["id"]) or ("drop" if i.get("sensitive") else None)
        if d == "drop":
            out.add(i["id"])
        items.append(dict(i, name=d.get("name", i["name"])) if isinstance(d, dict) else i)
    return dict(data, items=items), frozenset(out)


# ---------- the year's numbers ----------
def moment(t, name, n=64):
    d = when(t)
    return dict(day=day_zh(d), weekday="周" + WEEKDAY[d.weekday()], time=d.strftime("%H:%M"), project=name(t["iid"]), said=short(first_line(t), n))


def longest_streak(days):
    best = run = [days[0], days[0]]
    for a, b in zip(days, days[1:]):
        run = [run[0], b] if (b - a).days == 1 else [b, b]
        if run[1] - run[0] >= best[1] - best[0]:
            best = run
    return best


def persona(late, turns, born, days, ok):
    """At most two adjectives and a noun, each with the number behind it: nothing is said without one."""
    tags = []
    if late / turns >= .1:
        tags.append(("夜班", f"凌晨 {late:,} 句"))
    if born >= 10:
        tags.append(("开坑", f"新开 {born} 个项目"))
    if days >= 200:
        tags.append(("全勤", f"来了 {days} 天"))
    if late / turns < .03:
        tags.append(("早睡", f"凌晨只有 {late} 句" if late else "凌晨一句没有"))
    noun = ("甲方", f"「{ok[0]}」{ok[1]} 次") if ok and ok[1] >= 30 else ("话痨", f"{turns:,} 句话") if turns >= 1000 else ("手艺人", f"来了 {days} 天")
    two = [t for t in tags if t[1] != noun[1]][:2]
    return dict(name=("".join(t[0] for t in two) + "型" if two else "") + noun[0], why=" · ".join([t[1] for t in two] + [noun[1]]))


def kept_ideas(fams):
    """The families the user kept coming back to: enough members, spread over more than a few weeks. Only these go into
    the page. With fewer projects the bar is lower, down to two families of two."""
    day = dt.date.fromisoformat
    wide = [[f, v] for f, v in sorted(fams.items(), key=lambda f: -len(f[1])) if (day(v[-1][0]) - day(v[0][0])).days > 25]
    for least, families in ((4, 3), (3, 3), (2, 3), (2, 2)):
        some = [x for x in wide if len(x[1]) >= least]
        if len(some) >= families:
            return some[:9]
    return []


def tell(data, turns, extra=None, keyword=None, unnamed=frozenset()):
    """The year's numbers and moments. data: report data (schema.md); turns: read_turns(); unnamed: ids of projects that
    must not be named or quoted."""
    if not turns:
        raise SystemExit("nothing said in this window: no transcripts and no history.jsonl entries")
    items = {i["id"]: i for i in data["items"]}
    shown = {k: i for k, i in items.items() if k not in unnamed}
    lo, hi = window(data)
    name = lambda i: shown[i]["name"] if i in shown else None
    first_day = dt.date.fromisoformat(lo)
    n_days = (dt.date.fromisoformat(hi) - first_day).days + 1
    per_day = [0] * n_days
    hours, months = [0] * 24, [dict(turns=0, born=0) for _ in range(12)]
    for t in turns:
        d = when(t)
        per_day[(d.date() - first_day).days] += 1
        hours[d.hour] += 1
        months[d.month - 1]["turns"] += 1
    new = [i for i in items.values() if i["date"] >= lo]
    for i in new:
        months[int(i["date"][5:7]) - 1]["born"] += 1
    active = [first_day + dt.timedelta(days=k) for k, n in enumerate(per_day) if n]
    words = [(t, s) for t in turns if t["iid"] not in unnamed and (s := first_line(t))]
    long = [t for t, s in words if len(s) >= 8] or [t for t, _ in words]
    if not long:
        raise SystemExit("no message in this window can be quoted")

    silence = None
    if len(active) > 1:
        a, b = max(zip(active, active[1:]), key=lambda p: p[1] - p[0])
        back = next((t for t in long if when(t).date() >= b), None)
        if back:
            silence = dict(days=(b - a).days - 1, a=day_zh(a), b=day_zh(b), back=moment(back, name))
    s0, s1 = longest_streak(active)
    k = per_day.index(max(per_day))
    top_day = first_day + dt.timedelta(days=k)
    per = defaultdict(list)
    for t in turns:
        if t["iid"] in shown:
            per[t["iid"]].append(t)
    rank = sorted(per, key=lambda i: -len(per[i]))
    song = lambda i: dict(id=i, name=name(i), turns=len(per[i]), days=len({when(t).date() for t in per[i]}))
    fav = next((dict(song(i), first=moment(q, name)) for i in rank[:1] for q in per[i] if len(first_line(q) or "") >= 8), None)
    births = None
    if new:
        bday, bn = Counter(i["date"] for i in new).most_common(1)[0]
        bd = dt.date.fromisoformat(bday)
        births = dict(day=day_zh(bd), weekday="周" + WEEKDAY[bd.weekday()], n=bn, names=[i["name"] for i in new if i["date"] == bday and i["id"] in shown][:12],
                      month=max(range(12), key=lambda m: months[m]["born"]) + 1)
    night = [t for t, _ in words if when(t).hour < 5]
    fams = defaultdict(list)
    for i in shown.values():
        if i.get("fam"):
            fams[i["fam"]].append([max(i["date"], lo), i["name"]])
    phr = Counter(re.sub(r"[。！!～~\s]+$", "", s) for t, s in words if len(t["text"].strip()) <= 7)
    phrases = [[w, n] for w, n in phr.most_common(40) if w and n > 2 and not re.search(r"[0-9A-Za-z/？?]", w)][:6]
    late = sum(hours[:5])
    cats = [[c["name"], sum(i.get("cat") == c["id"] for i in items.values())] for c in data["categories"]]
    if keyword:
        keyword = dict(keyword, n=sum(keyword["word"] in t["text"] for t in turns if len(t["text"]) < 400))
    year = dict(
        keyword=keyword, year=int(lo[:4]), **{"from": lo, "to": hi}, turns=len(turns), days=len(active), per_day=per_day, hours=hours, months=months,
        projects=len(items), born=len(new), cats=sorted((c for c in cats if c[1]), key=lambda c: -c[1]), shipped=sum(i.get("st") == 3 for i in items.values()),
        first=moment(long[0], name), last=moment(words[-1][0], name), silence=silence,
        streak=dict(days=(s1 - s0).days + 1, a=day_zh(s0), open=s1.isoformat() == hi),
        top_day=dict(day=day_zh(top_day), weekday="周" + WEEKDAY[top_day.weekday()], turns=per_day[k]),
        births=births, songs=[song(i) for i in rank[:7]], fav=fav,
        late=late, latest=moment(max(night, key=lambda t: (when(t).strftime('%H:%M'), len(first_line(t)))), name) if night else None,
        phrases=phrases, families=kept_ideas({f: sorted(v) for f, v in fams.items()}),
        persona=persona(late, len(turns), len(new), len(active), phrases[0] if phrases else None))
    for k in ("done", "note"):
        if (extra or {}).get(k):
            year[k] = extra[k]
    return year


# ---------- the hand-picked screens ----------
TOKEN = r"\{(n|turns|gap|cat|y|x):((?:[^{}]|\{[^{}]*\})+)\}"


def fill(stories, year, turns, extra=None, unnamed=frozenset()):
    """(screens, keyword line, text for check.txt). Quotes, dates and numbers are looked up; one that finds nothing
    stops the run instead of leaving a blank."""
    check = []

    def find(q, where):
        hit = [t for t in turns if stamp(t) == q["at"] and q.get("has", "") in t["text"]]
        if not hit:
            raise SystemExit(f"stories.json, {where}: nothing said at {q['at']}" + (f" with {q['has']!r}" if q.get("has") else ""))
        if hit[0]["iid"] in unnamed:
            raise SystemExit(f"stories.json, {where}: {q['at']} is about a project that is left out of this version")
        return hit[0]

    def token(kind, arg, where):
        if kind == "n":
            return f"{sum(bool(re.search(arg, t['text'])) for t in turns if len(t['text']) < 400):,}"
        if kind == "turns":
            a, b = arg.split("..")
            return f"{sum(a <= stamp(t)[:5] <= b for t in turns):,}"
        if kind == "gap":
            a, b = (find({"at": x}, where)["t"] for x in arg.split(".."))
            return gap_zh(b // 60 * 60 - a // 60 * 60)       # to the minute, so it matches the times on the screen
        if kind == "cat":
            return str({c: n for c, n in year["cats"]}[arg])
        if kind == "x":
            return str((extra or {})[arg])
        v = year
        for p in arg.split("."):
            v = v[int(p)] if isinstance(v, list) else v[p]
        return f"{v:,}" if isinstance(v, int) else str(v)

    def say(text, where):
        try:
            out = re.sub(TOKEN, lambda m: token(m.group(1), m.group(2), where), text)
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise SystemExit(f"stories.json, {where}: cannot fill {text!r} ({type(e).__name__}: {e})")
        if re.search(r"\d", re.sub(TOKEN, "", text)):
            check.append(f"  ! number typed by hand, let a {{token}} count it: {text}")
        return out

    def line(k, v, where):
        if not isinstance(v, dict):
            v = say(v, where)
            check.append(f"  {k}: {v}")
            return v
        t = find(v, where)
        if k in ("when", "clock"):
            return clock_zh(when(t)) if k == "clock" else day_zh(when(t)) + ("" if v.get("day") else f" · {clock_zh(when(t))}")
        x = t["text"].strip().replace("\n", " ")
        if private(x[: v.get("upto") or None]):
            raise SystemExit(f"stories.json, {where}: the message at {v['at']} holds a path, a link, an email address, a number or a key; quote another one, or cut it with upto")
        if v.get("upto") and len(x) > v["upto"]:
            x = x[: v["upto"]].rstrip("，。、 ") + "…"
        i = turns.index(t)
        for j in range(max(0, i - 2), min(len(turns), i + 4)):
            u = turns[j]
            if j == i or abs(u["t"] - t["t"]) < 6 * 3600:
                check.append(f"  {'QUOTE ' if j == i else '      '}{stamp(u)}  {u['text'].strip()[:90]!r}")
        return x

    screens = []
    for s in stories.get("screens", []):
        check.append(f"[{s['name']}]")
        screens.append(dict(name=s["name"], after=s.get("after"), lines=[[k, line(k, v, s["name"])] for k, v in s["lines"]]))
    kw = (stories.get("keyword") or {}).get("line")
    if kw:
        check.append("[keyword]")
        kw = line("sm", kw, "keyword")
    return screens, kw, "\n".join(check)


# ---------- the page ----------
def picture(f):
    return "data:image/jpeg;base64," + base64.b64encode(Path(f).read_bytes()).decode()


def wall(data, covers, hide=(), unnamed=frozenset()):
    """[{id, name, src}] for the projects that have covers/<id>.jpg, oldest first."""
    return [dict(id=i["id"], name=i["name"], src=picture(f)) for i in data["items"]
            if i["id"] not in unnamed and i["name"] not in hide and (f := Path(covers) / f"{i['id']}.jpg").exists()]


def other_styles(out):
    """The report styles rendered into the out folder, to link from the last screen."""
    import render
    r = []
    for m in render.styles():
        if (out / f"{m['id']}.html").exists():
            t = out / "thumbs" / f"{m['id']}.jpg"
            r.append(dict(name=(m.get("name") or {}).get("zh") or m["id"], href=f"{m['id']}.html", src=picture(t) if t.exists() else None))
    return r


def build(year, dst):
    page = PAGE.read_text(encoding="utf-8")
    mark = "const D = __DATA__;"
    assert page.count(mark) == 1
    page = page.replace(mark, "const D = " + json.dumps(year, ensure_ascii=False).replace("</", r"<\/") + ";", 1)
    page = page.replace("<title>年度报告</title>", f"<title>{year['year']} 年度报告 · vibe 学报</title>", 1)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp")
    tmp.write_bytes(page.encode("utf-8"))
    os.replace(tmp, dst)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True, help="folder with data.json, paths.json, candidates.json")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--archive", help="folder with saved transcripts (projects/*/*.jsonl.gz)")
    ap.add_argument("--covers", help="folder with <id>.jpg pictures (default WORK/covers)")
    ap.add_argument("--stories", help="default WORK/stories.json if it exists")
    ap.add_argument("--extra", help="default WORK/extra.json if it exists")
    ap.add_argument("--share", help="share.json: id -> keep, drop or {name}")
    ap.add_argument("--public", action="store_true", help="leave out every project flagged sensitive")
    ap.add_argument("--styles", action="store_true", help="link the report styles found in the out folder")
    ap.add_argument("--out")
    ap.add_argument("--rescan", action="store_true")
    a = ap.parse_args()
    work = Path(a.work)

    def load(given, default, empty=None):
        p = Path(given) if given else work / default
        if not p.exists():
            if given or empty is None:
                raise SystemExit(f"no such file: {p}")
            return empty
        return json.loads(p.read_text(encoding="utf-8"))

    extra, stories = load(a.extra, "extra.json", {}), load(a.stories, "stories.json", {})
    turns = load_turns(work, a.home, a.archive, extra, a.rescan)
    data, unnamed = decide(load(None, "data.json"), load(a.share, "") if a.share else None, a.public)
    out = Path(a.out or work / "year")
    out.mkdir(parents=True, exist_ok=True)
    year = tell(data, turns, extra, stories.get("keyword"), unnamed)
    screens, kw, check = fill(stories, year, turns, extra, unnamed)
    (work / "year.json").write_text(json.dumps(year, ensure_ascii=False, indent=1), encoding="utf-8")
    (work / "check.txt").write_text(check + "\n", encoding="utf-8")
    if kw:
        year["keyword"]["line"] = kw
    year.update(stories=screens, front=stories.get("front", []), styles=other_styles(out) if a.styles else [],
                wall=wall(data, a.covers or work / "covers", set(stories.get("hide", [])), unnamed))
    if any(x["name"] == "最后一句" for x in screens):
        year["last"] = None          # replaced by a written screen: don't leave the message in the page's source
    print(build(year, out / "index.html"), f"{len(turns)} messages, {len(screens)} written screens, {len(year['wall'])} covers, {len(year['styles'])} styles linked")
    for w in check.splitlines():
        if w.startswith("  !"):
            print(w.strip())


if __name__ == "__main__":
    main()
