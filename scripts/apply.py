"""Merge scanner results and the model's classification into data.json, with validation.

  python scripts/apply.py --data work/data.json --scan work/scan.jsonl
  python scripts/apply.py --data work/data.json --classify work/classify.json

scan.jsonl: one JSON object per line from the scanners:
  {"id": "p001", "line": "one-line summary", "status": 2, "tags": ["roguelite"], "sensitive": null, "highlight": "..."}
  Only `line` is written into data.json here; the rest is advice for classification.

classify.json (written by the main model):
  {"categories": [{"id": "game", "name": "游戏"}, ...],          # at most 5
   "items": {"p001": {"name": "...", "cat": "game", "st": 2, "fam": "Space", "tags": ["space"], "sensitive": null,
                      "date": "2026-09-12"}},             # date: only to fix a birth date, e.g. a repo copied from another
   "milestones": [["2026-01-04", "第一个肉鸽", "背包肉鸽"]]}
Any item field may be omitted. Unknown ids, categories or values are reported and skipped.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

SENS = {None, "adult", "work", "personal"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--scan")
    ap.add_argument("--classify")
    a = ap.parse_args()
    path = Path(a.data)
    data = json.loads(path.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in data["items"]}
    problems = []

    if a.scan:
        n = 0
        for k, line in enumerate(Path(a.scan).read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                problems.append(f"scan line {k}: not JSON")
                continue
            it = by_id.get(o.get("id"))
            if not it:
                problems.append(f"scan line {k}: unknown id {o.get('id')!r}")
                continue
            if o.get("line"):
                it["line"] = str(o["line"]).strip()[:80]
                n += 1
        print(f"scan: {n} summaries merged")

    if a.classify:
        c = json.loads(Path(a.classify).read_text(encoding="utf-8"))
        if "categories" in c:
            cats = c["categories"][:5]
            if len(c["categories"]) > 5:
                problems.append("more than 5 categories; kept the first 5")
            data["categories"] = [{"id": str(x["id"]), "name": str(x["name"])} for x in cats]
        cat_ids = {x["id"] for x in data["categories"]}
        n = 0
        for iid, f in (c.get("items") or {}).items():
            it = by_id.get(iid)
            if not it:
                problems.append(f"classify: unknown id {iid!r}")
                continue
            if f.get("name"):
                it["name"] = str(f["name"]).strip()[:48]
            if "cat" in f:
                if f["cat"] in cat_ids or f["cat"] is None:
                    it["cat"] = f["cat"]
                else:
                    problems.append(f"{iid}: category {f['cat']!r} not defined")
            if "st" in f:
                if f["st"] in (0, 1, 2, 3, None):
                    it["st"] = f["st"]
                else:
                    problems.append(f"{iid}: status {f['st']!r} must be 0-3")
            if "date" in f:
                try:
                    day = dt.date.fromisoformat(str(f["date"])).isoformat()
                except ValueError:
                    problems.append(f"{iid}: date {f['date']!r} must be YYYY-MM-DD")
                else:
                    to = (data.get("meta") or {}).get("to")
                    if to and day > to:
                        problems.append(f"{iid}: date {day} is after the report ends ({to})")
                    else:
                        it["date"] = day
                        if not it.get("last") or it["last"] < day:
                            it["last"] = day
            if "fam" in f:
                it["fam"] = str(f["fam"]).strip() if f["fam"] else None
            if "tags" in f:
                it["tags"] = [str(t).strip() for t in (f["tags"] or []) if str(t).strip()][:6]
            if "sensitive" in f:
                if f["sensitive"] in SENS:
                    it["sensitive"] = f["sensitive"]
                else:
                    problems.append(f"{iid}: sensitive {f['sensitive']!r} must be adult/work/personal/null")
            n += 1
        if "milestones" in c:
            data["milestones"] = sorted([list(m)[:3] for m in c["milestones"] if len(m) >= 2], key=lambda m: m[0])
        # families with a single member are not families
        counts = {}
        for it in data["items"]:
            if it.get("fam"):
                counts[it["fam"]] = counts.get(it["fam"], 0) + 1
        lonely = [f for f, k in counts.items() if k < 2]
        for it in data["items"]:
            if it.get("fam") in lonely:
                it["fam"] = None
        if lonely:
            problems.append(f"single-member families dropped: {', '.join(lonely)}")
        print(f"classify: {n} items updated, {len(data['categories'])} categories, {len(counts) - len(lonely)} families")

    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in problems:
        print("warning:", p, file=sys.stderr)


if __name__ == "__main__":
    main()
