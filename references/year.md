# The yearly page (一屏一句的年度总结)

One sentence a screen, tap to turn, a poster at the end that can be saved as a picture. Chinese only: for a report in
another language offer the `wrapped` style instead, and say why.

The scripts do the counting and most of the screens. Your part is two things: pick the pictures, and write 4 to 6 screens
that only make sense for this one person. Those screens are what people remember, so don't skip them.

It quotes the user's own messages. Choosing it in round 1 is the consent for that; without it, make a style report.

Use `--since <year>-01-01` for `discover.py` and `collect.py` (in January: last year, and `--until <year>-12-31`).
The order is: SKILL.md steps 1 to 4, step 1 below, SKILL.md steps 5 and 6 (scan, classify), then the rest of this file.
WORK is the folder with data.json.

## 1. Right after collect: did the user type all of it?

```
python scripts/moments.py --work WORK [--archive DIR]
```
Look only at the first section of WORK/moments.txt for now: long openings that repeat many times were typed by a script, not
by the user. Add a pattern for each to `~/.vibe-journal/config.json` (`{"auto": ["regex", ...]}`; keep what is already
in the file), then run `collect.py` again and `moments.py --rescan`. Every number depends on this, so do it before scanning.

## 2. Covers (optional, about a minute)

```
python scripts/covers.py --work WORK
```
Needs Pillow; with Playwright it also opens each project's own page. Look at WORK/covers_sheet.jpg. Put blank, broken or
private-looking ones into `hide`, and the 15 to 20 prettiest into `front` (they go on the opening screen and the poster).
Fewer than 9 covers: the wall is left out by itself.

## 3. Pick the moments

Run `moments.py --work WORK` again (quick now: the messages are cached, and the projects have their final names). Read
WORK/moments.txt to the end, 300 to 700 lines. It only shows where stories hide. When a line looks promising, read
everything around it: `moments.py --work WORK --project NAME` prints all that was said about one project. The best screens
usually come from there: the third complaint about the same sound, a fish that got a name and came back in another project.

What tends to make a good screen:
- **Two messages that answer each other.** The first idea of a project, and "looks done, can we sell it?" 42 minutes later.
- **Said one thing, did another.** "Going to sleep", then a message 26 minutes later.
- **The same complaint all year**, three quotes from three months.
- **The first message of the year** and what came of it; the last one, if it closes the circle.
- **The day something changed**: a new way of working, the first shipped thing.

What to leave out: anything that needs explaining, what other people said, did or earn ("a friend liked it" is fine), health,
money, work secrets, lines marked `!work`, `!personal` or `!adult` in moments.txt unless the user agrees, jokes at the
user's expense about things they never finished. Tease gently, the way a friend would; end each jab on something they did.

## 4. Write WORK/stories.json

```json
{
  "keyword": {"word": "一下", "line": "试一下，看一下，改一下。\n{y:projects} 个项目就是这么一下一下做出来的"},
  "front": ["项目名", "..."],
  "hide": ["项目名"],
  "screens": [
    {"name": "可以卖了吧", "after": "沉默", "lines": [
      ["when", {"at": "05-25 14:08"}],
      ["me", {"at": "05-25 14:08", "has": "不可思议迷宫"}],
      ["L", "{gap:05-25 14:08..05-25 14:50}后，你说"],
      ["me", {"at": "05-25 14:50", "has": "可以卖了吧"}],
      ["sm", "这个月你说了 {turns:05-01..05-31} 句。前四个月加起来才 {turns:01-01..04-30} 句"]
    ]}
  ]
}
```
- `after` is the screen it follows: 开场, 第一句, 沉默, 那一天, 总量, 日历, 项目, 开坑, 老念头, 单曲循环, 深夜, 时段, 口头禅, 关键词,
  封面墙, 做完的, 人格, 最后一句. Some only appear when the data is there; if the named one is missing, the screen goes to the
  end, just before the poster. Use the name of an existing screen to replace it. Do that for 第一句 (it shows the first message
  of 8 characters or more, often not the interesting one) and for 最后一句 when the last message means nothing. These two don't
  count towards the 4 to 6.
- Kinds of line and all `{tokens}` are listed at the top of `scripts/year.py`. Quotes, dates, times and numbers are always
  looked up, never typed. At most 7 lines a screen.
- `keyword`: from the word list at the end of moments.txt, one with some character that is not already in 口头禅
  (known after the first run of year.py: `phrases` in WORK/year.json, the page shows the first three). The page
  calls it 今年的关键词 and counts it; it doesn't have to be the most frequent. Leave it out if none has character.
- If you know that part of the year is missing (transcripts deleted, another computer), say so in WORK/extra.json:
  `{"note": "有些旧记录没留下来，真实的只会更多"}`. Don't claim it otherwise.
- Short plain sentences. No "however", no summing up, no praise.

## 5. Build and check

```
python scripts/year.py --work WORK [--archive DIR]
```
Then read WORK/check.txt. Each quote is printed with what was said just before and after it. For every sentence you wrote
around a quote, find the line that proves it; if there is none, change the sentence. The smoothest line is usually the
invented one: "you slept, it didn't" was wrong, the user had written again 26 minutes later. `!` marks a number typed by hand.

Look at the page at phone size (390x844) and page through all of it: nothing may touch the top bar or the page number.
`VY.go(i)` in the console jumps to a screen, `VY.pages` lists them. With Playwright, take one screenshot a screen and look at
each; without it, ask the user to page through and tell you what looks wrong.

If others will see it, build it with `--public` (leaves out every project flagged sensitive) or `--share share.json`, and
tell the user which screens quote them word for word.

Show it to the user now: WORK/year/index.html, or publish it (see below). Save a snapshot for next time:
`python scripts/issues.py save --data WORK/data.json`. Say that the messages it used stay in `~/.vibe-journal/` until deleted.

## 6. Offer the other styles

When the user has seen the page, the data for all 19 report styles is already there. Render the gallery with their own data
(`render.py --data WORK/data.json --all --out WORK/preview`), send WORK/preview/thumbs/_sheet.jpg, and ask question 9 in
`references/questions.md`. For the picked ones write the prose (SKILL.md step 8), then:

```
python scripts/render.py --data WORK/data.json --style STYLE ... --texts WORK/texts.json --back --images --out WORK/year
python scripts/year.py --work WORK --styles
```
In this order. The last screen of the yearly page now shows them under the poster (同一年，换个样子看), and each has a button
back. They all live in WORK/year.

Then save a snapshot as in SKILL.md step 9. Mention once that a week can be told the same way (「做个上周的周报」), also as a roast.

## Publishing

As an artifact: the page is WORK/year/index.html; `files` carries each STYLE.html next to it and its two
`share/STYLE-*.png`; declare `capabilities: {downloads: true}` for the save buttons. Without that capability the picture is
shown on the page instead, to long-press. The page is private until the user shares it.

Adding days later (say, the last week of December): run discover and collect again with the new end date, classify the new
projects, then `year.py --rescan`. The stories stay, their numbers are counted again. If messages from other AI tools were
added (`other-sources.md`), `--rescan` throws them away: run `moments.py --rescan`, then add_turns.py, then `year.py` without it.
