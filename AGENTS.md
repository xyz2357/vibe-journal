# For AI agents

This repository is a Claude Code skill. It finds the projects a person built with AI coding tools and makes a yearly recap
(Chinese) or a report in one of 19 styles (Chinese or English). People read `README.md`; you read this file, then `SKILL.md`.

## A user sent you this repository and wants to use it

1. Before installing, tell the user in two or three sentences what it reads and where that goes (README.md, section
   会用到哪些个人信息, or README.en.md, "What personal data it uses"): their chat history with Claude Code (a yearly
   page quotes it word for word), project descriptions, git dates, and screenshots of the projects' own web pages, opened
   without network; intermediate files with their messages in plain text stay in `~/.vibe-journal/`; what you read
   goes to the model as in any conversation. Go on when they agree.
2. Install it: `git clone https://github.com/xyz2357/vibe-journal ~/.claude/skills/vibe-journal`
   (Windows: `%USERPROFILE%\.claude\skills\vibe-journal`). If the folder exists, `git pull` in it instead.
3. Check Python 3.9+. Playwright with Chromium and Pillow are optional (covers, thumbnails, PDF): offer them, and don't
   install them without asking.
4. You don't need a new session: open `SKILL.md` in the installed folder and follow it from "Flow". Later sessions find the
   skill by themselves.

If you are not Claude Code: the scripts only need Python and the user's `~/.claude` folder, plus `--codex` and `--cursor` for
folders those tools opened. Without a question tool, ask in the chat. Without subagents, read the projects yourself. Without
artifacts, hand over the HTML files.

## Rules that hold everywhere

- Ask before reading the user's words. Choosing the yearly page counts, as long as the question said it quotes them.
- Quotes and numbers are looked up by the scripts, never typed from memory.
- Never open `.env` files, keys or credentials while reading projects.
- Work files belong in `~/.vibe-journal/runs/<date>/`, never inside a repository.
- Don't publish, push or share a page unless the user asked for that. Before anyone else sees it, build it with `--public` or
  `--share` and tell the user what it still gives away: quotes, hours, project names, covers, and the data in the page source.

## Files

| Path | What |
|---|---|
| `SKILL.md` | the flow, step by step |
| `references/year.md` | the yearly page |
| `references/questions.md` | what to ask, and when |
| `references/styles.md`, `schema.md` | the 19 styles, adding one, the data format |
| `references/scanner.md`, `classify.md` | reading and sorting the projects |
| `scripts/` | Python, standard library only unless noted in the file |
| `templates/<style>/`, `yearly/year.html` | the pages |
| `examples/year/` | the author's own 2026, published on purpose: the page, stills, and a film cut from it by hand |
| `examples/demo`, `gallery`, `screens` | fictional data |

## Changing the code

```
python -m unittest discover -s tests   # some need Playwright
python scripts/check.py                # every style with every demo data set; several minutes
python scripts/demo_home.py            # builds a fictional computer in out/stranger; run scripts through its py.sh
```

- Test with fictional data (`scripts/demo_data.py`, `scripts/demo_home.py`), never with the user's own. `work/`, `out/` and
  `mock/` are ignored by git because real data ends up there.
- A sentence on a page must be true for everybody. If it depends on the person, let a number or a condition decide it.
- After changing a template, rebuild `examples/gallery/zh` and `en` with `render.py --all`.
