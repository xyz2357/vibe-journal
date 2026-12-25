"""Find every project a person has worked on with AI tools, without reading any file contents.

  python scripts/discover.py --out work/candidates.json
  python scripts/discover.py --since 2026-09-01 --codex --root D:\\work --out work/candidates.json

Sources:
  ~/.claude/history.jsonl      every prompt's project path + timestamp (prompt text is never read)
  ~/.claude/projects/*/        session transcripts: only the `cwd` field and timestamps are read
  ~/.codex/sessions/           with --codex: session_meta.cwd
  Cursor / VS Code storage     with --cursor: workspace.json folder
  git repositories             found under the scan roots; kept only if they have commits by the user
  --root DIR                   extra folders whose sub-folders are projects

Writes candidates.json with included candidates, excluded ones (with a reason), workspaces
that were expanded into sub-projects, and "ruins" (paths that only survive in AI tool records).
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next", ".cache",
             "site-packages", "AppData", "Library", "Application Data", "Program Files", "Program Files (x86)",
             "Windows", "$Recycle.Bin", "System Volume Information", ".Trash", "OneDriveTemp", ".npm", ".cargo",
             ".rustup", ".gradle", ".m2", ".nuget", "go", "scoop", "miniconda3", "anaconda3", ".pyenv", ".nvm",
             ".vscode", ".cursor", ".claude", ".codex", "ProgramData", "Recovery", "PerfLogs"}
MARKERS = ("README.md", "readme.md", "README", "package.json", "pyproject.toml", "requirements.txt", "index.html",
           "Cargo.toml", "go.mod", "project.godot", "CLAUDE.md", "AGENTS.md", "main.py", "app.py", "pom.xml")
RANGED = {"history", "session", "codex"}
BACKUP_RE = re.compile(r"(^|[-_ .])(backup|bak|old|copy|副本|备份)([-_ .]|$)|[_-]v\d+[_-]\d{4}-\d{2}-\d{2}$", re.I)


def encode_claude(path):
    """Claude Code names a project folder by replacing every non-alphanumeric character with '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def norm(p):
    return os.path.normcase(os.path.normpath(str(p)))


def ts_from_iso(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


class Cands:
    def __init__(self):
        self.by = {}

    def add(self, path, source, t=None, prompts=0, sessions=0):
        if not path:
            return
        path = os.path.normpath(str(path))
        k = norm(path)
        c = self.by.setdefault(k, dict(path=path, sources=set(), first=None, last=None, prompts=0, sessions=0, recent=False))
        c["sources"].add(source)
        if source in RANGED:  # these readers already drop activity outside --since/--until
            c["recent"] = True
        c["prompts"] += prompts
        c["sessions"] += sessions
        if t:
            c["first"] = t if c["first"] is None else min(c["first"], t)
            c["last"] = t if c["last"] is None else max(c["last"], t)


def read_history(home, cands, since, until):
    f = home / ".claude" / "history.jsonl"
    stamps = []
    if not f.exists():
        return stamps
    with open(f, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = (o.get("timestamp") or 0) / 1000
            if not t or (since and t < since) or (until and t > until):
                continue
            stamps.append(t)
            cands.add(o.get("project"), "history", t, prompts=1)
    return stamps


def read_sessions(home, cands, since, until):
    """Return encoded names of session folders whose transcripts are gone (for ruin matching)."""
    root = home / ".claude" / "projects"
    orphans = []
    if not root.exists():
        return orphans
    for d in root.iterdir():
        if not d.is_dir():
            continue
        files = sorted(d.glob("*.jsonl"))
        cwd = None
        for f in files:
            first_t = None
            try:
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    for i, line in enumerate(fh):
                        if i > 80:
                            break
                        if '"cwd"' not in line and '"timestamp"' not in line:
                            continue
                        try:
                            o = json.loads(line)
                        except Exception:
                            continue
                        cwd = cwd or o.get("cwd")
                        first_t = first_t or ts_from_iso(o.get("timestamp") or "")
                        if cwd and first_t:
                            break
            except OSError:
                continue
            t = first_t or f.stat().st_mtime
            if (since and t < since) or (until and t > until):
                continue
            if cwd:
                cands.add(cwd, "session", t, sessions=1)
                cands.add(cwd, "session", f.stat().st_mtime)
        if not files or not cwd:
            orphans.append(dict(encoded=d.name, has_memory=(d / "memory").exists(),
                                last=max((p.stat().st_mtime for p in d.rglob("*") if p.is_file()), default=None)))
    return orphans


def read_codex(home, cands, since, until):
    root = home / ".codex" / "sessions"
    if not root.exists():
        return
    for f in root.rglob("*.jsonl"):
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                o = json.loads(fh.readline())
        except Exception:
            continue
        p = (o.get("payload") or {}).get("cwd")
        t = ts_from_iso(o.get("timestamp") or "") or f.stat().st_mtime
        if p and not ((since and t < since) or (until and t > until)):
            cands.add(p, "codex", t, sessions=1)


def read_cursor(home, cands):
    bases = [home / "AppData" / "Roaming" / n / "User" / "workspaceStorage" for n in ("Cursor", "Code")]
    bases += [home / "Library" / "Application Support" / n / "User" / "workspaceStorage" for n in ("Cursor", "Code")]
    bases += [home / ".config" / n / "User" / "workspaceStorage" for n in ("Cursor", "Code")]
    for b in bases:
        if not b.exists():
            continue
        for ws in b.glob("*/workspace.json"):
            try:
                folder = json.loads(ws.read_text(encoding="utf-8")).get("folder")
            except Exception:
                continue
            if folder and folder.startswith("file://"):
                p = urllib.parse.unquote(urllib.parse.urlparse(folder).path)
                if re.match(r"^/[A-Za-z]:", p):
                    p = p[1:]
                cands.add(p, "cursor" if "Cursor" in str(b) else "vscode", ws.stat().st_mtime)


def git_emails(extra):
    emails = set(e.lower() for e in extra)
    try:
        r = subprocess.run(["git", "config", "--global", "user.email"], capture_output=True, text=True, timeout=10)
        if r.stdout.strip():
            emails.add(r.stdout.strip().lower())
    except Exception:
        pass
    return emails


def own_commit_times(repo, emails):
    """Timestamps of the user's own commits; None when git or the user's email is unknown."""
    if not emails:
        return None
    try:
        r = subprocess.run(["git", "-C", str(repo), "log", "--all", "--format=%at %ae"], capture_output=True, text=True,
                           timeout=30, encoding="utf-8", errors="ignore")
    except Exception:
        return None
    out = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].lower() in emails:
            out.append(int(parts[0]))
    return out


CODE_EXT = (".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".html", ".css", ".gd", ".cs", ".rs", ".go", ".java", ".kt",
            ".swift", ".md", ".json", ".toml", ".yaml", ".yml", ".ipynb", ".lua", ".c", ".cpp", ".h", ".txt")


def touched_in(p, since, until, emails):
    """Did the user work on this folder in the window? Own commits or a source file changed in it.
    The .git folder's own timestamp is not evidence: background tools refresh it."""
    if (p / ".git").exists():
        times = own_commit_times(p, emails) or []
        if any(t >= since and (not until or t <= until) for t in times):
            return True
    for dirpath, dirnames, filenames in os.walk(p):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.lower().endswith(CODE_EXT):
                try:
                    t = os.stat(os.path.join(dirpath, fn)).st_mtime
                except OSError:
                    continue
                if t >= since and (not until or t <= until):
                    return True
    return False


def scan_git(roots, depth_for, cands, emails, since, until):
    """Walk scan roots looking for .git; add repos that have the user's own commits."""
    third_party = []
    seen = set()
    for root in roots:
        root = Path(root)
        if not root.exists():
            continue
        max_depth = depth_for(root)
        base_depth = len(root.parts)
        for dirpath, dirnames, _ in os.walk(root):
            d = Path(dirpath)
            if len(d.parts) - base_depth >= max_depth:
                dirnames[:] = []
            if ".git" in dirnames:
                k = norm(d)
                if k not in seen:
                    seen.add(k)
                    times = own_commit_times(d, emails)
                    if times:
                        cands.add(d, "git", min(times))
                        cands.add(d, "git", max(times))
                    elif times is not None:
                        third_party.append(str(d))
                dirnames[:] = []  # don't descend into a repo
                continue
            dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS and not x.startswith(".")]
    return third_party


def has_markers(p, strong=False):
    """strong: README / manifest / .git only; weak also accepts loose source files."""
    try:
        names = set(os.listdir(p))
    except OSError:
        return False
    if any(m in names for m in MARKERS) or ".git" in names:
        return True
    return not strong and (any(n.endswith((".py", ".html", ".gd", ".js", ".ts", ".md", ".ipynb")) for n in names)
                           or bool({"src", "docs"} & names))


def child_dirs(p):
    try:
        return [Path(p) / n for n in os.listdir(p) if (Path(p) / n).is_dir() and n not in SKIP_DIRS and not n.startswith(".")]
    except OSError:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--since", help="YYYY-MM-DD: only activity on or after this day")
    ap.add_argument("--until", help="YYYY-MM-DD: only activity on or before this day")
    ap.add_argument("--root", action="append", default=[], help="extra folder whose sub-folders are projects")
    ap.add_argument("--codex", action="store_true")
    ap.add_argument("--cursor", action="store_true")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--email", action="append", default=[], help="extra git author emails that count as the user")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    home = Path(a.home)
    since = dt.datetime.fromisoformat(a.since).timestamp() if a.since else None
    until = (dt.datetime.fromisoformat(a.until) + dt.timedelta(days=1)).timestamp() if a.until else None
    cands = Cands()
    history_stamps = read_history(home, cands, since, until)
    orphans = read_sessions(home, cands, since, until)
    if a.codex:
        read_codex(home, cands, since, until)
    if a.cursor:
        read_cursor(home, cands)
    for r in a.root:
        for c in child_dirs(r):
            cands.add(c, "root", c.stat().st_mtime)

    emails = git_emails(a.email)
    third_party = []
    if not a.no_git:
        # scan the home folder deeply, and the parents of every known project shallowly
        parents = {norm(home): home}
        for c in list(cands.by.values()):
            p = Path(c["path"])
            for anc in (p.parent, p.parent.parent):
                if anc and len(anc.parts) > 1:
                    parents.setdefault(norm(anc), anc)
        for r in a.root:
            parents.setdefault(norm(r), Path(r))
        homek = norm(home)
        third_party = scan_git(list(parents.values()), lambda r: 4 if norm(r) == homek else 2, cands, emails, since, until)

    # classify candidates
    temp_markers = [norm(Path(os.environ.get("TEMP", "/tmp"))), norm("/tmp"), norm(home / "AppData" / "Local" / "Temp"), "/var/folders"]
    special = {norm(home), norm(home / ".claude"), norm(home / ".codex"), norm(home / "Desktop"), norm(home / "Downloads"),
               norm(home / "Documents"), norm(Path(home.anchor))}
    def classify(k, p):
        reason = None
        if k in special:
            reason = "home-or-system-folder"
        elif any(k.startswith(t) for t in temp_markers if t):
            reason = "temp-folder"
        elif not p.exists():
            reason = "missing"
        elif not any(p.iterdir()):
            reason = "empty"
        elif BACKUP_RE.search(p.name):
            reason = "looks-like-backup"
        elif any(part.startswith(".") for part in p.parts[1:]):
            reason = "hidden-folder"
        return reason

    entries = {k: dict(c, reason=classify(k, Path(c["path"]))) for k, c in cands.by.items()}

    # workspaces: a folder that is not itself a project (no README, manifest, .git or loose source files)
    # but holds 3+ project-like sub-folders is expanded into them; expansion recurses (e.g. an Archived/ folder)
    def project_like(d):
        return norm(d) in entries or has_markers(d) or any(has_markers(c) for c in child_dirs(d)[:40])

    workspaces = []
    queue = [k for k, e in entries.items() if e["reason"] is None]  # never expand home or system folders
    done = set()
    while queue:
        k = queue.pop(0)
        if k in done:
            continue
        done.add(k)
        e = entries[k]
        p = Path(e["path"])
        if has_markers(p):
            continue
        if sum(1 for d in child_dirs(p) if project_like(d)) < 3:
            continue
        # every non-empty sub-folder becomes a candidate; asset-only ones are flagged for the user to decide
        kids = [d for d in child_dirs(p) if any(True for _ in d.iterdir())]
        workspaces.append(dict(path=e["path"], children=len(kids), prompts=e["prompts"], sessions=e["sessions"]))
        if e["reason"] is None:
            e["reason"] = "workspace"
        for d in kids:
            dk = norm(d)
            if dk not in entries:
                cands.add(d, "workspace", d.stat().st_mtime)
                entries[dk] = dict(cands.by[dk], reason=classify(dk, d))
            if entries[dk]["reason"] is None:
                queue.append(dk)

    # nested: merge a candidate into its nearest included ancestor project
    keys = sorted(entries, key=len)
    for k in keys:
        e = entries[k]
        if e["reason"] not in (None, "empty", "missing"):  # activity in an empty or deleted sub-folder still counts
            continue
        p = Path(e["path"])
        for anc in p.parents:
            ak = norm(anc)
            if ak in entries and entries[ak]["reason"] is None:
                a_e = entries[ak]
                a_e["sources"] |= e["sources"]
                a_e["prompts"] += e["prompts"]
                a_e["sessions"] += e["sessions"]
                a_e["recent"] = a_e["recent"] or e["recent"]
                for f in ("first", "last"):
                    if e[f]:
                        a_e[f] = e[f] if a_e[f] is None else (min if f == "first" else max)(a_e[f], e[f])
                e["reason"] = f"merged-into:{a_e['path']}"
                break

    # moved projects: a missing path whose folder name matches exactly one included project elsewhere
    # (e.g. a project later moved into Archived/) is merged into it instead of becoming a ruin
    by_name = {}
    for k2, e2 in entries.items():
        if e2["reason"] is None:
            by_name.setdefault(Path(e2["path"]).name.lower(), []).append(e2)

    def merge(dst, src):
        dst["sources"] |= src["sources"]
        dst["prompts"] += src["prompts"]
        dst["sessions"] += src["sessions"]
        dst["recent"] = dst["recent"] or src["recent"]
        for f in ("first", "last"):
            if src[f]:
                dst[f] = src[f] if dst[f] is None else (min if f == "first" else max)(dst[f], src[f])

    for e in entries.values():
        if e["reason"] == "missing":
            hits = by_name.get(Path(e["path"]).name.lower(), [])
            if len(hits) == 1:
                merge(hits[0], e)
                e["reason"] = f"moved-to:{hits[0]['path']}"
    # a dated report keeps only projects the user worked on in the window
    if since:
        for e in entries.values():
            if e["reason"] is None and not e["recent"] and not touched_in(Path(e["path"]), since, until, emails):
                e["reason"] = "inactive"

    for o in orphans:
        tail = o["encoded"].rsplit("-", 1)[-1].lower()
        hits = [h for n, hs in by_name.items() for h in hs if re.sub(r"[^a-z0-9]", "-", n) and o["encoded"].lower().endswith("-" + re.sub(r"[^a-z0-9]", "-", n))]
        if len(hits) == 1:
            o["moved"] = hits[0]["path"]

    # ruins: missing paths and session folders that match nothing on disk
    known_encoded = {encode_claude(e["path"]) for e in entries.values() if Path(e["path"]).exists()}
    ruins = []
    missing = [e for e in entries.values() if e["reason"] == "missing"]
    missing_keys = {norm(e["path"]) for e in missing}
    for e in missing:
        if any(norm(anc) in missing_keys for anc in Path(e["path"]).parents):
            continue  # a sub-folder of a ruin is part of that ruin
        ruins.append(dict(name=Path(e["path"]).name, path=e["path"], last=e["last"], via="history/session"))
    moved_encoded = {encode_claude(e["path"]) for e in entries.values() if str(e["reason"]).startswith("moved-to:")}
    for o in orphans:
        if o.get("moved") or o["encoded"] in moved_encoded:
            continue
        if o["encoded"] not in known_encoded and not any(r.get("path") and encode_claude(r["path"]) == o["encoded"] for r in ruins):
            ruins.append(dict(name=o["encoded"].split("-")[-1] or o["encoded"], encoded=o["encoded"], last=o["last"],
                              has_memory=o["has_memory"], via="session-folder"))
    if since:  # a dated report only lists ruins last seen in the window; undated ones are left out
        ruins = [r for r in ruins if r["last"] and r["last"] >= since and (not until or r["last"] <= until)]

    iso = lambda t: dt.datetime.fromtimestamp(t).strftime("%Y-%m-%d") if t else None
    rows = []
    for e in sorted(entries.values(), key=lambda e: (e["reason"] is not None, e["path"].lower())):
        rows.append(dict(path=e["path"], name=Path(e["path"]).name, include=e["reason"] is None, reason=e["reason"],
                         has_code=has_markers(e["path"]) if Path(e["path"]).exists() else False,
                         sources=sorted(e["sources"]), first_seen=iso(e["first"]), last_seen=iso(e["last"]),
                         prompts=e["prompts"], sessions=e["sessions"]))
    out = dict(
        generated=dt.datetime.now().isoformat(timespec="seconds"), home=str(home),
        range={"since": a.since, "until": a.until}, git_emails=sorted(emails),
        sources=sorted({s for e in entries.values() for s in e["sources"]}),
        candidates=rows, workspaces=workspaces, third_party_repos=third_party,
        ruins=[dict(r, last=iso(r.get("last"))) for r in ruins],
        history_prompt_times=[int(t) for t in history_stamps],
    )
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    inc = [r for r in rows if r["include"]]
    groups = {}
    for r in inc:
        groups.setdefault(str(Path(r["path"]).parent), []).append(r["name"])
    print(f"{len(inc)} projects found, {len(rows) - len(inc)} excluded, {len(ruins)} ruins, {len(workspaces)} workspaces expanded")
    for g, names in sorted(groups.items(), key=lambda x: -len(x[1])):
        print(f"  {g}  ({len(names)})")
    reasons = {}
    for r in rows:
        if not r["include"]:
            reasons[r["reason"].split(":")[0]] = reasons.get(r["reason"].split(":")[0], 0) + 1
    if reasons:
        print("  excluded:", ", ".join(f"{k} {v}" for k, v in sorted(reasons.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
