"""Layer 3 (optional, needs the user's consent): extract the readable part of recent conversations.

  python scripts/dialogue.py --paths work/paths.json --ids p012 p031 --out work/dialogue/
  python scripts/dialogue.py --paths work/paths.json --recent 10 --out work/dialogue/

For each chosen project, collects the turns that belong to it (scripts/sessions.py attributes every
turn by the paths in its tool calls, so a session opened in a workspace folder that moved between
projects is split between them). Keeps only the user's words and the assistant's text replies (no tool
calls, no tool output, no file contents) and writes <id>.txt capped at --max-kb, newest turns last.
A Haiku scanner then summarizes the process story: where it got stuck, turning points, why it stopped.
Also writes <id>.titles.txt with the titles (aiTitle) of the sessions those turns came from.
"""
import argparse
import json
from pathlib import Path

import sessions


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", required=True, help="paths.json from collect.py")
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--recent", type=int, default=0, help="pick the N projects with the most recent turns")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--max-kb", type=int, default=24)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    paths = json.loads(Path(a.paths).read_text(encoding="utf-8"))
    scanned = sessions.scan(a.home, paths, keep_text=True)
    turns = {}
    for turn in scanned["turns"]:
        if turn["iid"]:
            turns.setdefault(turn["iid"], []).append(turn)

    ids = list(a.ids)
    if a.recent:
        ranked = sorted(turns, key=lambda i: -turns[i][-1]["t"])
        ids += [i for i in ranked[:a.recent] if i not in ids]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for iid in ids:
        mine = turns.get(iid, [])
        chunks, titles, cur = [], [], None
        for turn in mine:
            if turn["session"] != cur:
                cur = turn["session"]
                chunks.append(f"=== session {cur[:8]} ===")
                titles += [x for x in scanned["titles"].get(cur, []) if x not in titles]
            chunks.append(f"U: {turn['text'][:600]}")
            chunks += [f"A: {r[:600]}" for r in turn["replies"]]
        blob = "\n".join(chunks)
        cap = a.max_kb * 1024
        if len(blob.encode("utf-8")) > cap:
            blob = "[earlier turns trimmed]\n" + blob.encode("utf-8")[-cap:].decode("utf-8", errors="ignore")
        (out / f"{iid}.txt").write_text(blob, encoding="utf-8")
        (out / f"{iid}.titles.txt").write_text("\n".join(titles), encoding="utf-8")
        print(f"{iid}: {len(mine)} turns in {len({t['session'] for t in mine})} sessions, {len(blob) // 1024} KB, {len(titles)} titles")
    missing = [i for i in ids if i not in turns]
    if missing:
        print("no transcripts on disk for:", ", ".join(missing))


if __name__ == "__main__":
    main()
