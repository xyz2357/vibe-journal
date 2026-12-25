# vibe-journal

A Claude Code skill that goes through what you said to Claude and what you built with it, and turns the year into a
recap: one sentence a screen, and a poster at the end.

[中文](README.md) · [For AI agents](AGENTS.md) · [What personal data it uses](#what-personal-data-it-uses)

[![A 34-second film](examples/year/film.webp)](examples/year/film.mp4)

The author's real 2026, as a short film ([with sound](examples/year/film.mp4)). What the skill makes is a web page:

![Five screens of the yearly page](examples/year/screens.jpg)

Download [`examples/year/index.html`](examples/year/index.html) and open it to page through the whole thing. (The film was
cut separately; the skill does not make videos.)

## What you get

- **The yearly page** (Chinese only for now): your first message of the year, the longest silence, the latest night, the
  ideas you kept coming back to, and a few stories that only make sense for you. Every quote is looked up in your history
  and every number is counted.
- **The weekly page** (Chinese only): one week told the same way, in a plain voice or as a roast.
- **19 report styles** (Chinese and English) from the same data: a mock academic journal, a medical check-up, a receipt, a
  metro map, a court verdict... Open `examples/gallery/en/index.html` to browse them (fictional data).

In English, the `wrapped` style is the closest thing to the yearly page.

## How to use it

You need [Claude Code](https://claude.com/claude-code) and Python 3.9+. Either send this to Claude Code:

> Install this skill: https://github.com/xyz2357/vibe-journal (read its AGENTS.md first), then review everything I built this year.

or install it yourself:

```
git clone https://github.com/xyz2357/vibe-journal ~/.claude/skills/vibe-journal
pip install playwright pillow      # optional: covers, thumbnails, PDF
playwright install chromium        # optional
```

Then start a new session and say "review everything I built this year". It asks a few questions first: what to make, who
will see it, and what it may read.

### Other AI tools, and projects all over the place

On its own the skill reads Claude Code's records only. Your AI asks you for the rest; just tell it, for example "I also use
ChatGPT and Codex" or "my projects aren't all in one place".

- **Codex, Cursor**: their records are on your computer. What you typed in Codex can be read; for Cursor, only the folders it
  opened are certain.
- **ChatGPT, DeepSeek and other web chats**: the records are on their servers. You export them in the settings and hand over the
  file. These chats tend to be more private, so you can have them counted without being read. For a page others
  will see, don't have them quoted at all: leaving out sensitive content works per project and does not cover these.
- **Scattered projects**: anything made with Claude Code or Codex is found on any drive. For the rest, name the folders, or let
  the AI go over the whole computer: it looks at folder and file names, and at the dates and emails of
  git commits, shows you a list, and opens only what you pick. Windows
  needs no administrator rights. macOS asks before Desktop, Documents and Downloads are read; you don't need to give Full Disk
  Access.

Your AI does this by following [a guide](references/other-sources.md). It is not a built-in feature, so results depend on
your AI.

## What personal data it uses

It reads your chat history, so read this before you use it.

### What it reads

| What | Where | What for | When |
|---|---|---|---|
| When you wrote each message, and in which folder | `~/.claude/history.jsonl`, `~/.claude/projects/` | finding projects, counting | always |
| Which files the AI touched (paths only) | `~/.claude/projects/` | telling which project a message was about | always |
| README, design docs and page titles of your projects | your project folders | one line about each project | always |
| Dates and author emails of git commits | your home folder, 4 levels deep, and around known projects | counting your own commits | always |
| **Every message you typed** | the two chat histories above | picking stories, quoting you, counting phrases | for the yearly and weekly pages; for a report only if you tick it |
| Screenshots and web pages in your projects | your project folders | the wall of covers; pages are opened in a browser without network | yearly page only |
| What the AI answered | `~/.claude/projects/` | how a project came about; the weekly page only counts how long its answers are | only if you tick it; counted for the weekly page |
| Folders opened in Codex or Cursor | their own records | finding more projects | only if you tick it |
| What you typed in Codex; ChatGPT or DeepSeek chats you exported | Codex's records; the file you give it | counting and quoting those too | only if you ask for it |
| Names of folders and files on the whole computer, dates and emails of git commits | your drives | finding projects no AI has a record of | only if you ask for it; contents only after you pick |

If you don't allow your messages to be read, the scripts still have to open the history files to get times and paths, but
your words are not stored and not shown to Claude.

### Where it goes

- **Your computer**: everything in between lives in `~/.vibe-journal/`. `runs/<date>/turns.json` holds everything you
  said this year, and a few files next to it hold excerpts; a weekly page's `week.json` holds the quotes on it. **All in plain text, and nothing deletes them**. Claude Code keeps full transcripts for 30 days by default; this file stays.
- **Anthropic**: the scripts run locally and upload nothing. But Claude has to read the project descriptions and a few
  hundred of your messages to write the recap, and those go to the model like anything else in Claude Code, under your
  account's data settings.
- **Google**: 14 of the 19 report styles load web fonts from Google, which sees the IP address of whoever opens them. The
  yearly and weekly pages connect to nothing.
- **claude.ai**: only if you ask to publish the page. It stays private until you share it.

### Before you share a page

- **Quotes** may mention colleagues, family, your employer, or plans that aren't public.
- **Your hours**: the calendar, the 24-hour dial and "the latest night" show when you were working on what, office hours
  included.
- **Project names and covers**: unreleased ideas, client work, chats or accounts caught in a screenshot.
- **Folder names**: reports name the folder a project sits in (the name, not the full path).
- **The page source** can hold data no screen shows, such as the name and date of every project. To share only what is
  visible, send a screenshot or the poster instead of the HTML file.
- **There is no taking it back** once it is on GitHub or in someone's screenshots.

### What it blocks for you

- Messages holding a file path, link, email address, key, password or phone number are never quoted. This goes by pattern
  and **will miss some**.
- Full file paths are never put into a page.
- Adult, work and personal projects (finance, health, named people) are flagged. Ask for a version you can share, and their
  names, quotes and covers are left out. The flags are an AI's judgement and **may miss some**.
- The weekly page has no such step. Before you share one, the AI lists the project names and quotes on it, and leaves out what
  you say.

So the last check is yours: go through every screen before you send it.

### Deleting it

Delete `~/.vibe-journal/` to remove all intermediate files and past reports. The skill itself is in
`~/.claude/skills/vibe-journal/`. Pages you published have to be deleted on claude.ai. Keep `~/.vibe-journal/` out of synced
folders and git repositories.

## Good to know

- Built on Windows; not tested on macOS or Linux. Issues are welcome.
- Message counts can be low: chats older than 30 days are filled in from the prompt history, which misses what you sent from
  a phone.
- Finding and counting costs no tokens. Reading projects takes about one cheap subagent per 20 projects, roughly 90k tokens
  each; the writing is done by the model you are using.

## License

[MIT](LICENSE)
