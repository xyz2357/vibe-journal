---
name: vibe-journal
description: Find every project a person has built with AI coding tools and turn the year into a page that tells it one sentence a screen, like a music app's year-end recap (first message, longest silence, latest night, a poster to save), tell a single week the same way (plain or as a roast), and/or a playful data-driven report in one of 19 styles (mock academic journal, medical check-up, metro map, receipt, almanac, newspaper, award night, stock terminal, court verdict...). Use when the user wants to look back on what they built: a year or month in review, "回顾一下我做过的项目", "做个年度总结 / 年终总结 / 年报 / 月刊", "vibe 学报", "我这一年 vibe coding 都做了啥", "盘点我的点子", "做个周报", "这周我都做了啥", "吐槽版周报", or asks for the next monthly issue. Works across projects scattered over many folders and drives. Not for usage or token statistics alone (ccusage-style tools do that) and not for reviewing code quality.
---

# vibe-journal

Turn "everything I made with AI" into something the user is proud of. The skill finds projects on its own, reads them
cheaply, and makes one of these from a single data file, or both:
- **the yearly page**: the year told one sentence a screen, with the user's own words and a poster (Chinese only);
- **a style report**: one or several of 19 styles, from a mock journal to a receipt.

There is also **the weekly page** (Chinese only), one week in the same form, plain or with jokes. It has its own short path:
**when the user wants a week, follow `references/week.md` and skip the flow below.**

Everything runs locally. Nothing is uploaded except a page the user chooses to publish.

## Layout

```
scripts/discover.py   find projects (history.jsonl, session folders, git, optional Codex/Cursor/extra roots)
scripts/collect.py    stage-A data: names, dates, counts, heatmaps -> data.json (+ private paths.json)
scripts/apply.py      merge scanner summaries and your classification into data.json, with validation
scripts/sessions.py   shared: attributes every turn in Claude Code transcripts to a project (used by collect, dialogue)
scripts/dialogue.py   optional deep read of recent conversations (consent required)
scripts/issues.py     numbered snapshots of past reports: last issue, next issue number, save
scripts/render.py     data.json -> standalone HTML per style, gallery, PDF, share-safe version
scripts/moments.py    yearly page: what the user said, sorted into places where a story hides -> moments.txt
scripts/covers.py     yearly page: one picture per project (optional)
scripts/year.py       yearly page: data.json + your stories.json -> index.html, check.txt
scripts/week.py       weekly page: finds, counts and builds in one go (references/week.md)
scripts/check.py      developer check of all templates against demo data
scripts/open_samples.py  open the bundled sample gallery (examples/gallery/<lang>/, fictional data)
templates/<style>/    one folder per style: index.html + meta.json (slots, stage)
references/           schema.md, questions.md, scanner.md, classify.md, styles.md, year.md (the yearly page), week.md (the weekly page),
                      other-sources.md (other AI tools, projects kept elsewhere)
```

Run scripts with the Python that has `playwright` if PDF or thumbnails are wanted; everything else is standard library.
Work folder: `~/.vibe-journal/runs/<YYYY-MM-DD>/` (create it). Call it WORK below. Final files go to WORK/out/.

## Flow

Talk to the user in their language and pass `--lang zh|en` accordingly. Ask with the question tool,
one box per round, following `references/questions.md`. If the user says "don't ask, just do it",
use the recommended answers and list the defaults at the end.

### 1. Round 1 (before reading anything)
First run `python scripts/issues.py last`. If it prints a past issue, the time question gets a first option
"since the last issue" (see `references/questions.md`) and the report becomes the next issue (see "Small data and
monthly issues").
Ask: what to make (the yearly page, a style report, or samples first), time range, audience, what else may be read (their
prompts for "first words", recent full conversations, Codex, Cursor). Skip what the user already said: "年度总结" means the
yearly page and this year. The yearly page quotes the user: the box must say so in one of its questions (see
`references/questions.md`, also when you skip "what to make"), and going on from there is the consent. Prompt text and conversations are private: read them
only if ticked here. If they want samples of the styles, run `python scripts/open_samples.py --lang zh|en` (it opens the
pre-rendered gallery made from fictional data), or publish `examples/gallery/<lang>/` as an artifact when the host
supports it. Publishing means reading all ~20 files first, so look for a copy published earlier (the user's artifact
list) and give that link instead. If they pick a style from the samples, remember it: in round 3 just confirm
instead of asking again. The question box holds at most 4 options plus its own free-text "Other": a custom time
range goes in Other (say so in the question, e.g. "type 2026-09-01 to 2026-10-01").

If the user also works with other AIs (ChatGPT, DeepSeek, Codex, Cursor...), has no `~/.claude` at all, or keeps projects in
many places, follow `references/other-sources.md`: the scripts can't do that part, you ask for the data and bring it in.

### 2. Discover
```
python scripts/discover.py --out WORK/candidates.json [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--codex] [--cursor] [--root DIR ...]
```
It prints a summary. Read candidates.json for details (include flag, reason, has_code, sources, ruins).
With `--since`, folders the user didn't touch in the window are excluded with reason `inactive`: no own commit,
no changed source file and no session in range (a `.git` folder's timestamp doesn't count; background tools
refresh it). Undated ruins are left out of a dated report.

### 3. Round 2 (confirm the list)
Show in chat: number of projects grouped by parent folder; what was excluded and why
(backup, empty, temp, workspace expanded, moved, merged, inactive); asset-only folders (has_code false) to
double-check; and the cost estimate: about one Haiku scanner per 20 projects, roughly 90k Haiku
tokens each (under 20 projects you read them yourself: no estimate needed). If nothing was found, look at the reasons first:
all `temp-folder` means the home folder itself sits in a temp folder. Ask whether the list is right. For more than 40 projects, write WORK/projects.txt
(one path per line, `#` to skip) and let the user edit it. Ask about multiple git emails only if
discover found commits under more than one plausible address.

### 4. Collect and show an early preview
```
python scripts/collect.py --candidates WORK/candidates.json --out WORK/data.json --lang zh [--projects WORK/projects.txt] [--since ...] [--until ...] [--first-prompt]
python scripts/render.py --data WORK/data.json --all --out WORK/preview
```
Prompt and session counts come from the transcripts, attributed turn by turn by the paths in each turn's tool
calls (`scripts/sessions.py`), so a session opened in a workspace folder counts for the projects it worked on.
A turn that edits one project while reading another belongs to the one it edits.
Messages from `claude -p` runs and from sessions in temp or hidden folders are not counted as the user's.
`history.jsonl` only fills in the sessions whose transcripts are gone. `--archive DIR` also reads transcripts the user saved
(`DIR/projects/*/*.jsonl.gz`). Context summaries, repeated openings of resumed sessions and openings typed by the user's own
scripts (`auto`, `auto_first` in `~/.vibe-journal/config.json`) are not the user's words.
Styles whose meta.json says `"stage": "A"` already look good with script data only (names, dates,
counts, heat). Show the gallery: give the path WORK/preview/index.html and send
WORK/preview/thumbs/_sheet.jpg (every style on one image). Publish the whole set as an artifact only if
the user asks: every page must be read before publishing. Say scanning continues in the background.
**Making the yearly page?** Skip the gallery here and do step 1 of `references/year.md` before scanning.

### 5. Scan (layer 2, and layer 3 if allowed)
With fewer than 20 projects, or when you can't launch subagents, read them yourself the way `references/scanner.md` says
and write the same lines. Otherwise split `paths.json` into batches of about 20 and launch one subagent per batch **in parallel** with the
cheapest model (Haiku), using the prompt in `references/scanner.md`. Each returns JSON lines; append them
to WORK/scan.jsonl and merge:
```
python scripts/apply.py --data WORK/data.json --scan WORK/scan.jsonl
```
Optionally re-render the gallery after half the batches. If the user allowed full conversations,
run `scripts/dialogue.py --recent 10` (or the small-tier projects) and give each txt to a Haiku scanner
with the process-story prompt in `references/scanner.md`. Use process stories only for projects that
still have transcripts; never invent them for older ones.

### 6. Classify (you, the main model)
Follow `references/classify.md`: pick at most 5 categories, give each project a status (0–3), group
families, assign motifs, flag sensitive projects, give readable names to untitled folders, and pick
milestones ("firsts"). Do not ask the user to confirm categories or families. Write WORK/classify.json and run:
```
python scripts/apply.py --data WORK/data.json --classify WORK/classify.json
```

**Making the yearly page? Go on with step 2 of `references/year.md` now**; it comes back to step 8 if the user also wants
some of the styles.

### 7. Round 3 (pick a style)
Render every style with the full data and show the gallery (path + `thumbs/_sheet.jpg`, as in step 4):
```
python scripts/render.py --data WORK/data.json --all --out WORK/preview
```
Then ask, per `references/questions.md`: which style (recommend by audience; each option carries the
ASCII preview from `references/styles.md`; "make up my own" is always an option; multiSelect, since people
often want several), how to handle
sensitive projects (only if the audience is not just the user and something is flagged), and PDF
(only if playwright is installed).
If the user wants their own style, follow "Custom styles" in `references/styles.md`.
Styles are tagged in meta.json with `fit` (small/medium/large), `kind` (overview/report/visual), `density`
and `art`. Text-heavy styles are short versions, not the main report for big data. For `art: weak` styles,
offer the art upgrade described in `references/styles.md` when an image tool is available.

### 8. Write the prose and render
Read the chosen template's meta.json `slots` and the comment at the top of its index.html. Write
WORK/texts.json in the report language. Rules: every number must be derivable from data.json; short,
plain sentences; warm, a little tongue-in-cheek; never belittle small numbers. Then:
```
python scripts/render.py --data WORK/data.json --style STYLE [STYLE ...] --texts WORK/texts.json --out WORK/out --images [--share WORK/share.json] [--pdf]
```
--images writes WORK/out/share/STYLE-phone.png and STYLE-wide.png (the whole page at phone and desktop width) and
puts a 存图 / Save image button on each page.
With several styles, texts.json holds the slots of all of them, and WORK/out/index.html is a cover page linking
them (plus thumbs/_sheet.jpg for the chat).
share.json maps item id to "drop", "keep" or {"name": ..., "line": ...}. Never label renamed items
"unpublished": a neutral ordinary name reads better. Without --share, a public render drops every
item flagged sensitive.

### 9. Deliver
Publish or hand over WORK/out/STYLE.html (and the PDF). When publishing as an artifact:
- the page (`file_path`) is STYLE.html, or with several styles the cover WORK/out/index.html;
- `files` carries everything else the page links to, at the same relative path it has under WORK/out: with several
  styles each `STYLE.html` and `thumbs/STYLE.jpg`, and always `share/STYLE-phone.png` and `share/STYLE-wide.png`
  (`thumbs/_sheet.jpg` is only for the chat, leave it out);
- declare `capabilities: {downloads: true}` so the 存图 button can save; without it the button still shows the image
  to long-press or right-click.
Remind the user a published page is private
until they share it. Save a snapshot for the next issue: `python scripts/issues.py save --data WORK/data.json`
(writes `~/.vibe-journal/issues/<number>.json`).

## Small data and monthly issues

`VJ.agg.tier` is "small" with fewer than 10 projects or a span under 6 weeks; a follow-up issue
(`meta.issue.prev` set) ignores the span, so a returning user's short issue keeps the size of their work. Templates adapt on their
own (per-project depth, prompt-based heat, startup framing). In the prose, celebrate depth
("5 projects, about 16 conversations each"), never write "only".

For the next issue ("since the last issue", or a month): run discover/collect with `--since` = the last issue's
`to` date from `issues.py last` (or the first day of the month), then `python scripts/issues.py start --data
WORK/data.json` to set `meta.issue = {"no": N, "prev": N-1}`. collect writes `meta.since`. When rendering, projects
born before `meta.since` are carried into the window: their date becomes the window's first day and their one-line
summary starts with 接着做 / Continued, so every template measures the window instead of the projects' whole lives
(data.json keeps the real birth dates). In the prose, new = `date >= meta.since`, continued = `date < meta.since`;
compare with the previous snapshot (new / progressed / dormant for 30 days / revived). Families carry over:
a new project that continues an older family counts as a sequel.

## Privacy rules

- Never read prompt text or conversations without the round-1 consent. Without it, `sessions.py` looks only at the
  paths in tool calls to attribute turns; the user's words are checked for being a system message, never kept.
- Never put file paths, folder names of untitled projects that the user excluded, or `sensitive` flags into a page.
  render.py whitelists fields; keep it that way.
- Ruins (projects that only survive in session records) are listed by name only.
- Before anyone but the user sees a page: build it with `--public` or `--share` (the weekly page: `references/week.md`, part 4), then tell the user what it gives away: the
  words quoted from them, project names and pictures, the days and hours they work. The data sits in the page's source,
  also what no screen shows. README.md (会用到哪些个人信息) and README.en.md (What personal data it uses) list all of it.
- WORK holds the user's messages in plain text (all of them in `turns.json`; some in `moments.txt`, `firsts.json`,
  `check.txt`, `year/`; for a week `week.json`). Never commit it, and say when you deliver that deleting `~/.vibe-journal/` removes all of it.
