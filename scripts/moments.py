"""What the user said over the year, sorted into places where a story usually hides, for the model to pick the
hand-written screens of the yearly page from (references/year.md). No model calls.

  python scripts/moments.py --work WORK [--archive DIR] [--public]

Writes WORK/moments.txt (about 300 lines, one message a line: MM-DD HH:MM [project] text). It quotes the user, so it
needs the round-1 consent. The first run reads every transcript (about a minute) and keeps WORK/turns.json for year.py.
"""
import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from year import decide, first_line, gap_zh, load_turns, stamp, when, window

LEAVING = re.compile(r"睡|晚安|下班|先这样|不做了|不玩了|最后一[次个遍]|明天再|休息|吃饭|到此为止|收工")
FEELING = re.compile(r"好玩|无聊|好看|丑|牛|厉害|哈哈|hhh|可爱|累|困|喜欢|讨厌|谢谢|感谢|卖|贵|不想|算了|随便|怎么又|终于|救命|崩|坏了|离谱|奇怪|完美|天才|挺好|太棒|绝了|烦|后悔|不对劲|\?\?|！！|🤔")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--archive")
    ap.add_argument("--public", action="store_true", help="leave out projects flagged sensitive")
    ap.add_argument("--rescan", action="store_true")
    ap.add_argument("--project", help="print everything said about one project (its name or id) instead: to follow up on a find")
    a = ap.parse_args()
    work = Path(a.work)
    extra = json.loads((work / "extra.json").read_text(encoding="utf-8")) if (work / "extra.json").exists() else {}
    turns = load_turns(work, a.home, a.archive, extra, a.rescan)
    data, unnamed = decide(json.loads((work / "data.json").read_text(encoding="utf-8")), None, a.public)
    turns = [t for t in turns if t["iid"] not in unnamed]
    names = {i["id"]: i["name"] for i in data["items"]}
    flags = {i["id"]: f" !{i['sensitive']}" for i in data["items"] if i.get("sensitive")}
    out = []

    def row(t, note=""):
        s = first_line(t) or "(a paste, a command or a path: cannot be quoted)"
        return f"{stamp(t)} [{names.get(t['iid'], '?')}{flags.get(t['iid'], '')}] {s[:110]}{'  ' + note if note else ''}"

    if a.project:
        for t in turns:
            if first_line(t) and a.project in (t["iid"], names.get(t["iid"])):
                print(row(t))
        return

    def part(title, rows):
        out.append(f"\n## {title}")
        out.extend(rows or ["(none)"])

    lo, hi = window(data)
    words = [t for t in turns if first_line(t)]
    out.append(f"{lo} to {hi}: {len(turns)} messages, {len(words)} quotable")

    heads = defaultdict(list)
    for t in turns:
        if len(t["text"]) > 100:
            heads[t["text"].strip()[:16]].append(t)
    part("Long openings that repeat: did a script type these? If so add a pattern to auto / auto_first in ~/.vibe-journal/config.json and --rescan",
         [f"{len(v)} times: {h!r}" for h, v in sorted(heads.items(), key=lambda x: -len(x[1])) if len(v) >= 5][:10])
    part("The first messages of the year", [row(t) for t in turns[:8]])
    part("The last messages", [row(t) for t in turns[-8:]])
    part("Back after a silence of a week or more", [row(b, f"<- after {(when(b).date() - when(x).date()).days - 1} days of nothing") for x, b in zip(turns, turns[1:]) if (when(b).date() - when(x).date()).days > 7][:12])

    per_day = defaultdict(list)
    for t in turns:
        per_day[when(t).date()].append(t)
    rows = []
    for d in sorted(sorted(per_day, key=lambda d: -len(per_day[d]))[:4]):
        v = [t for t in per_day[d] if first_line(t)]
        rows += [f"-- {d}: {len(per_day[d])} messages"] + [row(v[k]) for k in sorted({*range(3), len(v) // 2, len(v) // 2 + 1, *range(len(v) - 3, len(v))} & set(range(len(v))))]
    part("The busiest days: start, middle, end", rows)
    new = Counter(i["date"] for i in data["items"] if i["date"] >= lo and i["id"] not in unnamed)
    part("Days with several new projects", [f"{d}: {n} new: " + "、".join(i["name"] for i in data["items"] if i["date"] == d and i["id"] not in unnamed) for d, n in new.most_common(6) if n > 1])

    per = defaultdict(list)
    for t in turns:
        if t["iid"] in names:
            per[t["iid"]].append(t)
    top = sorted(per, key=lambda i: -len(per[i]))[:14]
    rows = []
    for i in top:
        v = [t for t in per[i] if first_line(t)]
        rows.append(f"-- {names[i]}: {len(per[i])} messages on {len({when(t).date() for t in per[i]})} days")
        rows += [row(t) for t in v[:5]]
    part("How the most talked-about projects began (the first idea and the first reactions often make a pair)", rows)
    rows = []
    for i, v in per.items():
        g = max(((b["t"] - x["t"], x, b) for x, b in zip(v, v[1:])), default=None, key=lambda g: g[0])
        if g and g[0] > 30 * 86400:
            rows += [row(g[1]), row(g[2], f"<- {round(g[0] / 86400)} days later")]
    part("Projects picked up again after a month or more", rows[:24])

    rows = []
    for x, b in zip(turns, turns[1:]):
        if len(x["text"]) < 60 and LEAVING.search(x["text"]) and first_line(x):
            rows += [row(x), "    " + row(b, f"<- the next message, {gap_zh(b['t'] - x['t'])} later")]
    part("Said they were leaving, and what came next", rows[:36])
    night = sorted((t for t in words if when(t).hour < 5), key=lambda t: when(t).time())[-10:]
    part("The latest at night", [row(t) for t in night])

    felt = [t for t in words if 4 <= len(t["text"].strip()) <= 34 and FEELING.search(t["text"])]
    step = max(1, len(felt) / 90)
    part(f"Short and human ({len(felt)} in all, spread over the year)", [row(felt[int(k * step)]) for k in range(min(90, len(felt)))])

    often = Counter(first_line(t) for t in words)
    once = [t for t in words if often[first_line(t)] == 1]
    if len(once) <= 500:
        part("Everything that was said only once, in order: with a year this size, read all of it", [row(t) for t in once])

    texts = [re.sub(r"https?://\S+|[A-Za-z]:[\\/]\S+", " ", t["text"]) for t in turns if len(t["text"]) < 400]
    pairs = Counter()
    for x in texts:
        pairs.update({x[i:i + 2] for i in range(len(x) - 1) if re.fullmatch(r"[一-鿿]{2}", x[i:i + 2])})
    part("Two-character words by how many messages hold them (for the word of the year: take one with some character, not 可以 or 这个)",
         ["  ".join(f"{w} {n}" for w, n in pairs.most_common(80))])
    (work / "moments.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(work / "moments.txt", len(out), "lines")


if __name__ == "__main__":
    main()
