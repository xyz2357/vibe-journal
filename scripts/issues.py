"""Numbered snapshots of past reports, for "since the last issue" reports and issue numbers.

  python scripts/issues.py last                      # {"no": 2, "to": "2026-10-08", "since": ..., "file": ...} or {}
  python scripts/issues.py start --data WORK/data.json   # set meta.issue = {"no": last + 1, "prev": last} when a past issue exists
  python scripts/issues.py save --data WORK/data.json    # copy data.json to ~/.vibe-journal/issues/<no>.json (001.json, 002.json ...)

Snapshots are named by issue number, not by month, so two issues in one month don't overwrite each
other. The next issue's --since is the last issue's `to` date: the overlap is at most one day, and
nothing done after the last report was published goes missing.
"""
import argparse
import json
import re
import sys
from pathlib import Path


def folder(home):
    return Path(home) / ".vibe-journal" / "issues"


def last_issue(home):
    best = None
    for f in folder(home).glob("*.json"):
        if not re.fullmatch(r"\d{3,}", f.stem):
            continue
        try:
            meta = json.loads(f.read_text(encoding="utf-8")).get("meta") or {}
        except Exception:
            continue
        no = int(f.stem)
        if best is None or no > best["no"]:
            best = dict(no=no, to=meta.get("to"), since=meta.get("since"), file=str(f))
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["last", "start", "save"])
    ap.add_argument("--data")
    ap.add_argument("--home", default=str(Path.home()))
    a = ap.parse_args()
    prev = last_issue(a.home)

    if a.action == "last":
        print(json.dumps(prev or {}, ensure_ascii=False))
        return
    if not a.data:
        sys.exit("--data is required")
    path = Path(a.data)
    data = json.loads(path.read_text(encoding="utf-8"))
    meta = data.setdefault("meta", {})
    if a.action == "start":
        if prev:
            meta["issue"] = {"no": prev["no"] + 1, "prev": prev["no"]}
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(meta.get("issue"), ensure_ascii=False))
        return
    no = (meta.get("issue") or {}).get("no") or 1
    dst = folder(a.home) / f"{no:03d}.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
