# The weekly page

One week told one sentence a screen, ending in a poster: how much was said, the busiest day, the latest night, the project on
repeat, new projects, the words said most, the longest session. In Chinese only. A script does all of it (`scripts/week.py`):
no scanning, no subagents, no writing. This page replaces the flow in SKILL.md; nothing from it is needed first.

It reads Claude Code's records only, not Codex or web chats, and those go back about 30 days (`--archive DIR` for older weeks,
if the user saved their transcripts).

## 1. Ask, in one box

Leave out what the user already said.

| 中文 | options (first = recommended) |
|---|---|
| 哪一周？ | 上一整周（周一到周日）· 这周到今天为止 · (Other: any date in the week they want) |
| 要哪种口气？ | 正经讲 · 带吐槽（加旁白、红头文件、Claude 来讲，在开场那屏切换） |
| 给谁看？ | 只有我自己 · 会发给别人 |

One of the questions has to say: 会原样引用你打给 Claude 的几句话，也会数 Claude 每次回了多少字。 Answering is the consent.
If the user already answered everything, ask just this (可以吗？) and wait for the answer. For a page others will see, ask what
name to put on it (`--who`): the page says "you" all the way through, and a friend would think it means them. "Don't ask, just
do it" means: last full week, 正经讲, just me.

## 2. Build it

```
python scripts/week.py                                          # last full week, plain voice
python scripts/week.py --tones flip,memo,claude,plain           # with the jokes; the first voice is shown first
python scripts/week.py --monday 2026-12-21                      # the week with this day in it, also when it isn't over
```

Two versions of one week (one for friends, one for yourself) need two folders: give the second `--out`.

It takes seconds, or a minute or two for people with gigabytes of records. It writes `week.json` and `index.html` to
`~/.vibe-journal/runs/week-<monday>/` and prints every name and quote on the page.

## 3. Check what it printed

- **0 messages**: nothing was said that week. Say so and offer another one: the current week, or the last full one if this
  was the current week.
- **Names** come from the README or the web page in the project, else from the folder. If one says nothing (`test`, `demo2`),
  look at the project's files and put a readable name into `~/.vibe-journal/config.json` (keep what is in there):
  `{"names": {"my-app-2": "会下雨的窗"}}`. The key is the name of the **folder**, printed under `folder of ...`, or its full path
  when two folders share a name. Then run it again. `"split": ["D:/work/demos"]` makes every sub-folder a project of its own.
- **Lines that start with CHECK**: do what they say.

## 4. If anyone but the user will see it

The script does not know which projects are private: there is no `--public` here. So always:

1. Show the user the names and quotes it printed, and ask which have to go.
2. Leave those out: `--drop "name on the page"` or `--drop /full/path/to/folder`, once for each. The page is then made as if
   that project did not exist: not named, not quoted, not counted. Tell the user the numbers are lower for it. Add it to
   `"drop": [...]` in config.json (full paths) if it should stay out every week.
3. A folder that was not recognised as a project is not in the list, and what was said there counts for the project the same
   session worked on before. If a quote sits under the wrong name, drop that folder by its path.
4. To remove a single quote, set its `said` to null in week.json and build again:
   `python scripts/week.py --data ~/.vibe-journal/runs/week-<monday>/week.json --tones ...` (the same tones as before).
5. Say what is still in there: the days and hours they work, and in the page source the names of all projects of that week,
   also those no screen shows. A screenshot or the saved poster gives away less than the file.

## 5. Hand it over

For a chat group a picture is enough and gives away the least: the poster (存海报 on the last screen), or single screens
(存这页). Otherwise give the path of `index.html`, or publish it as an artifact with `capabilities: {downloads: true}` so that
存这页 and 存海报 can save. It loads nothing from the network. Tell the user that week.json holds the quotes in plain text and stays until they
delete `~/.vibe-journal/`.

Don't set up a weekly schedule unless they ask for one. If they do, the scheduler of their system or of your host only has to
run the command from step 2.
