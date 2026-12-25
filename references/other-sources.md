# Other AI tools, and projects kept elsewhere

The scripts read Claude Code's records by themselves. Everything on this page is your job: ask the user, get the data, put it
where the scripts look. Nothing here is automatic, so do it only for what the user says they use.

## Ask in round 1

Two short questions, in the user's language. Skip one if the user has already answered it. Where other questions or this
skill's fixed wording say Claude ("打给 Claude 的话"), name the tools the user really uses.

1. 除了 Claude Code，你还用哪些 AI 做东西或聊天？ (multi) 只用 Claude Code · Codex 或 Cursor · ChatGPT、DeepSeek 这类网页版
2. 你的项目都放在哪？ 只看 AI 干过活的文件夹 (recommended) · 再加几个我指定的文件夹 · 扫一遍整台电脑

Say with the second: Claude Code and Codex note the folder they worked in, so those projects are found on any drive. Only
projects made without them can be missing.

## Projects kept elsewhere

**Folders the user names**: `discover.py --root DIR` takes DIR's sub-folders as projects. Repeat it for more folders.

**The whole computer**: only if the user picked it. Tell them first: you look at the names of folders and files and, in git
repositories, at the dates and author emails of commits; you open no file, and they choose from the list before anything
is read.

- Write a small script for it. Skip system folders, installed programs, `AppData`, `Library`, `node_modules`, virtual
  environments and hidden folders. Don't follow links. Don't go into folders the user said are off limits.
- A folder is a candidate when it holds `.git`, `package.json`, `pyproject.toml`, `project.godot`, `index.html` or the like.
  Don't look for more projects inside a git repository.
- Expect far too many: one Windows drive gave 740 candidates out of 71,000 folders in 40 seconds, most of them not the
  user's own work. List first those with commits by the user or traces of an AI tool (`CLAUDE.md`, `AGENTS.md`, `.cursor/`).
  Then list the others by parent folder, by name when there are few: a project made with a web chat has neither git nor
  traces, and only the user can tell. Leave out what is clearly downloaded.
- Show the list grouped by parent folder and let the user pick. Then run discover.py again with `--root` for the parent folder
  of each pick (without this, collect.py takes the day the folder was created on this disk as the project's date). Write the
  final list to WORK/projects.txt, one path per line, and pass it as `collect.py --projects WORK/projects.txt`. That file
  replaces the list from discover.py, so it has to hold those projects too.
- Never ask for administrator rights. macOS asks the user before a program may read Desktop, Documents or Downloads: tell
  them the question is coming, and don't tell them to turn on Full Disk Access. Skip what can't be read, and say what you
  skipped.

## What the user said to other tools

The yearly page takes every message from WORK/turns.json, a list sorted by `t`:

```json
[{"t": 1772433000.0, "iid": "p012", "text": "what the user typed", "uid": "chatgpt:<id of the conversation>"}]
```

`t` is in seconds since 1970. `iid` is the project's id in WORK/paths.json, or null when it belongs to none. Start
`uid` with the tool's name, so you can tell later where a quote came from. Cut `text` at 3000 characters.

This is for the yearly page. The weekly page (`week.md`) reads Claude Code only; say so if the user asks for a week.

1. Run discover.py (with `--codex` for Codex, `--cursor` for Cursor), collect.py, then moments.py once: it writes turns.json
   from Claude Code, `[]` if there is nothing.
2. Write a small script WORK/add_turns.py that reads the other tool's records and adds its messages. Keep only what the user
   typed, inside the dates of the report. Make it safe to run twice. Drop a message only when the same one (same id or same
   exact time) is in two files; two short messages that look alike, such as 好 and 好, are both real.
3. Run moments.py again, then year.py, both **without** `--rescan`, whatever another page of this skill says. `--rescan`
   rebuilds turns.json from Claude Code only and throws the rest away; if it happened, run add_turns.py again.
4. Tell the user how many messages came from each tool, and check one or two against the source.

The message counts and the hours in the 19 report styles come from data.json, which knows Claude Code only. Don't quote them
as totals when other tools were added. With `--codex`, a project's session count and last day also include sessions a script
started.

**Codex** keeps its records on this computer: `~/.codex/sessions/**/*.jsonl`. The first line is `session_meta` with
`payload.cwd`: match it to paths.json. The user's messages are lines of type `response_item` whose payload has type `message`
and role `user`. Leave out sessions whose `originator` is `codex_exec` (a script or another AI started them) and texts Codex
adds itself, which start with `<environment_context`, `<image` or `# AGENTS.md instructions`. Never open `~/.codex/auth.json`.

**Cursor**: `--cursor` finds the folders it opened. Its chats sit in an SQLite file, `globalStorage/state.vscdb` in Cursor's
user folder. Nobody has checked its layout for this skill: work on a copy, and if you can't make sense of it, say so and go
on with the folders only.

**ChatGPT, DeepSeek and other web chats** are not on the computer. The user has to export them and give you the file:

- ChatGPT: Settings → Data controls → Export data. A link comes by email and works for 24 hours.
- DeepSeek: profile picture → 设置 → 数据管理 → 导出所有历史对话 (from an article, not checked).
- Others: look for an export in the settings. If there is none, leave that tool out. Don't scrape the site, and don't ask for
  a password or a cookie.

Unpack the file into WORK/import/. Look at the structure first, keys only, because these formats change and differ. Take the
messages written by the user, with their own time; the model's answers are not needed. `iid` is null at first. If titles
point to a project, show the user those titles and ask: 这几段聊天要算到「…」名下吗？

People tell a web chat things they would never put into code: health, money, relationships. So:

- Ask separately: 这些聊天的内容我可以看吗？还是只数句数和时间？ For the second, write `"text": ""`: such messages are counted
  and never shown.
- Show the user every quote from a web chat before it goes on a page, also on a page only they will see. year.py picks some
  quotes by itself (first and last message, after a silence, the latest night, the most talked-about project): after each
  build, take every `said` in WORK/year.json and every quote in stories.json and look up its `uid` in turns.json. To keep a
  message off the page, give it `"text": ""` in add_turns.py.
- **`--public` and `--share` don't protect web chats.** They leave out flagged projects, and these messages belong to none. For
  a page others will see, set `"text": ""` for all of them.
- When the user is happy with the page, delete WORK/import/. Tell them that the file they downloaded is still there, and that
  what they said stays in turns.json and moments.txt until `~/.vibe-journal/` is deleted.

## The word "Claude" on the page

Three screens and the page's description name Claude. If other tools were added, or Claude was never used, replace these in
WORK/year/index.html after every build, for example with AI:

- 这一年，你和 Claude 一起做的事
- 今年你跟 Claude 说的第一件事
- 这一年，你对 Claude 说了
- 一年用 Claude 做东西的回顾 (in the `<meta>` tag at the top)

## Running this skill with another AI

The scripts are plain Python; any assistant that can run commands and read files on this computer can follow SKILL.md. A chat
in a browser cannot. Many tools read skills in this same format, but the folder differs: check your own documentation. Only
Claude Code has been tested.
