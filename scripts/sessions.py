"""Read Claude Code session transcripts and attribute every turn the user typed to a project.

Used by collect.py (prompt counts, session counts, prompt heatmap, first words) and dialogue.py
(process stories). Standard library only.

A turn starts at each message the user typed. It belongs to the project whose folder appears most
in the paths of that turn's tool calls (file paths, commands), and, only when the user agreed to have
their words read (keep_text), in the message itself. When nothing in the turn names a project, it belongs to the project that contains the
session's cwd, and failing that to the previous turn's project. This handles people who open every
session in one workspace folder (C:\\code with dozens of projects inside) and move between
projects in the same conversation, where the cwd alone says nothing.

Skipped as not typed by the user: subagent transcripts, sessions started with `claude -p`
(entrypoint "sdk-cli"), sessions whose cwd is in a temp or hidden folder (background tools run
there), tool results, slash commands and other <tagged> system messages, the summary written when a
conversation is compacted, and the copy of old messages a resumed session starts with. Messages the user's
own scripts type (a launcher's opening line, say) look typed: list regular expressions for them in
~/.vibe-journal/config.json, "auto" for any message and "auto_first" for the first one of a session.
"""
import datetime as dt
import gzip
import json
import os
import re
from collections import Counter
from pathlib import Path

# tools that change files: a turn that edits one project while reading another belongs to the one it edits
WRITES = {"Edit", "MultiEdit", "Write", "NotebookEdit"}

END = set("/\"'`) \t\r\n,;:]>|")


def _norm_path(p):
    return os.path.normpath(str(p)).replace("\\", "/").rstrip("/").lower()


def _norm_text(s):
    return s.replace("\\\\", "/").replace("\\", "/").lower()


def _ts(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def skipped_cwd(cwd, home):
    """Folders where background tools, not the user, run sessions: temp folders and hidden folders."""
    if not cwd:
        return False
    k = _norm_path(cwd)
    temps = [os.environ.get("TEMP"), os.environ.get("TMP"), "/tmp", "/var/folders", str(Path(home) / "AppData" / "Local" / "Temp")]
    if any(t and (k == _norm_path(t) or k.startswith(_norm_path(t) + "/")) for t in temps):
        return True
    return any(part.startswith(".") for part in Path(cwd).parts[1:])


def with_aliases(paths, candidates):
    """paths plus the folders discover.py folded into them (moved-to:, merged-into:), as "<id>@<n>": what was said in
    the old place still belongs to the project."""
    at = {_norm_path(p): iid for iid, p in paths.items()}
    out = dict(paths)
    for k, c in enumerate(candidates):
        kind, _, dst = (c.get("reason") or "").partition(":")
        iid = at.get(_norm_path(dst)) if kind in ("moved-to", "merged-into") and dst else None
        if iid and _norm_path(c["path"]) not in at:
            out[f"{iid}@{k}"] = c["path"]
    return out


class Matcher:
    """Finds which projects a piece of text names, by folder path. An id may carry an "@n" suffix: one more folder
    of the same project (see with_aliases)."""

    def __init__(self, paths):
        self.items = sorted(((_norm_path(p), iid.split("@")[0]) for iid, p in paths.items()), key=lambda x: -len(x[0]))
        self.roots = {p.rsplit("/", 1)[0] for p, _ in self.items}

    def count(self, text, into):
        t = _norm_text(text)
        if not any(r in t for r in self.roots):
            return
        taken = set()
        for p, iid in self.items:                 # longest first, so a sub-project wins over its parent
            k = t.find(p)
            while k >= 0:
                end = k + len(p)
                if k not in taken and (end == len(t) or t[end] in END):
                    into[iid] += 1
                    taken.add(k)
                k = t.find(p, end)

    def owner(self, cwd):
        k = _norm_path(cwd)
        for p, iid in self.items:
            if k == p or k.startswith(p + "/"):
                return iid
        return None


def auto_rules(home):
    """(any message, first message of a session): regular expressions from ~/.vibe-journal/config.json, or None."""
    c = {}
    for name in ("weekly-config.json", "config.json"):       # the first one is an older name
        try:
            c.update(json.loads((Path(home) / ".vibe-journal" / name).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return tuple(re.compile("|".join(f"(?:{r})" for r in c[k]), re.S) if c.get(k) else None for k in ("auto", "auto_first"))


def _text(content):
    if isinstance(content, str):
        return content
    return "\n".join(p.get("text", "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")


def _is_tool_result(content):
    return isinstance(content, list) and any(isinstance(p, dict) and p.get("type") == "tool_result" for p in content)


def transcripts(home, archive=None):
    """Every top-level transcript: the ones Claude Code still keeps, plus older ones from an archive folder laid out
    the same way (<archive>/projects/<folder>/<session>.jsonl.gz). A session in both is read from the live copy."""
    live = Path(home) / ".claude" / "projects"
    files = sorted(live.glob("*/*.jsonl")) if live.exists() else []
    seen = {f.stem for f in files}
    old = Path(archive) / "projects" if archive else None
    if old and old.exists():
        files += [f for f in sorted(old.glob("*/*.jsonl.gz")) if f.name[:-9] not in seen]
    return files


def scan(home, paths, since=None, until=None, keep_text=False, archive=None):
    """Read every top-level transcript and return the user's turns.

    paths: {item id: folder}. since/until: epoch seconds or None.
    archive: a folder of saved transcripts for the time Claude Code has already deleted (see transcripts()).
    keep_text: the user agreed to have their words read. Their messages then also count toward
    attribution, and each turn carries "text" (the message) and "replies" (the assistant's text replies).
    Without it the message text is only checked for being a system or command message, never kept.
    Returns dict(turns=[{"t", "iid" (or None), "session", "text"?, "replies"?}], earliest=<epoch of the
    oldest turn read, in range or not; None if there are none>, titles={session: [aiTitle, ...]},
    sessions=<ids of every transcript read>).
    """
    m = Matcher(paths)
    auto_any, auto_first = auto_rules(home)
    seen, read = set(), set()
    turns, titles, earliest = [], {}, None
    for f in transcripts(home, archive):
        if since:
            try:
                if f.stat().st_mtime < since:
                    continue                    # nothing in this file can be newer than its last write
            except OSError:
                continue
        session = f.name[:-9] if f.name.endswith(".jsonl.gz") else f.stem
        read.add(session)
        cur, last_iid, rows, auto, opened = None, None, [], False, False
        try:
            fh = (gzip.open if f.suffix == ".gz" else open)(f, "rt", encoding="utf-8", errors="ignore")
        except OSError:
            continue
        with fh:
            for raw in fh:
                try:
                    o = json.loads(raw)
                except Exception:
                    continue
                if o.get("aiTitle"):
                    titles.setdefault(session, [])
                    if o["aiTitle"] not in titles[session]:
                        titles[session].append(o["aiTitle"])
                if o.get("isSidechain"):
                    continue
                if o.get("entrypoint") == "sdk-cli":
                    auto = True
                    break
                kind, msg = o.get("type"), o.get("message") or {}
                if kind == "user" and not o.get("isMeta"):
                    c = msg.get("content")
                    if _is_tool_result(c):
                        continue
                    body = _text(c).strip()
                    if not body or body.startswith("<") or body.startswith("[Request interrupted"):
                        continue
                    first, opened = not opened, True
                    if (o.get("isCompactSummary") or body.startswith("This session is being continued from a previous conversation")
                            or (o.get("uuid") and o["uuid"] in seen) or (auto_any and auto_any.search(body))
                            or (first and auto_first and auto_first.search(body))):
                        cur = None
                        continue
                    seen.add(o.get("uuid"))
                    t = _ts(o.get("timestamp"))
                    if t is None or skipped_cwd(o.get("cwd"), home):
                        cur = None
                        continue
                    cur = dict(t=t, body=body if keep_text else "", cwd=o.get("cwd"), hits=Counter(), writes=Counter(), replies=[])
                    if keep_text:
                        m.count(body, cur["hits"])
                    rows.append(cur)
                elif kind == "assistant" and cur is not None:
                    for p in msg.get("content") or []:
                        if not isinstance(p, dict):
                            continue
                        if p.get("type") == "tool_use":
                            m.count(json.dumps(p.get("input"), ensure_ascii=False), cur["writes" if p.get("name") in WRITES else "hits"])
                        elif p.get("type") == "text" and keep_text and p.get("text", "").strip():
                            cur["replies"].append(p["text"].strip())
        if auto:
            continue
        for r in rows:
            named = r["writes"] or r["hits"]
            r["iid"] = named.most_common(1)[0][0] if named else (m.owner(r["cwd"]) if r["cwd"] else None) or last_iid
            last_iid = r["iid"]
        # a conversation often talks for a while before the first tool call names a folder:
        # those opening turns belong to the project the session then works on
        first_iid = next((r["iid"] for r in rows if r["iid"]), None)
        for r in rows:
            if r["iid"]:
                break
            r["iid"] = first_iid
        for r in rows:
            earliest = r["t"] if earliest is None else min(earliest, r["t"])
            iid = r["iid"]
            if (since and r["t"] < since) or (until and r["t"] > until):
                continue
            turn = dict(t=r["t"], iid=iid, session=session)
            if keep_text:
                turn["text"], turn["replies"] = r["body"], r["replies"]
            turns.append(turn)
    turns.sort(key=lambda x: x["t"])
    return dict(turns=turns, earliest=earliest, titles=titles, sessions=read)
