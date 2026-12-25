# Questions

Three rounds, one question box each, recommended option first. Use the user's language.
Only ask what changes the work and can't be detected. Never ask about categories or families.

## Round 1 — before reading anything

Four questions in one box; leave out what the user already said ("做个年度总结" answers 0 and 1). Samples cost nothing:
they are pre-rendered pages shipped with the skill.
If the host can publish artifacts, publish `examples/gallery/<lang>/` (index.html plus the style pages and thumbs/)
instead of opening a local file, so the user can browse on any device. If a copy was published before, give that
link: publishing again means reading every file first.

The box takes at most 4 options and always adds a free-text "Other". Custom answers (a custom time range, a style
not recommended) go there: say so in the question text.

| # | 中文 | English | options (first = recommended) | changes |
|---|---|---|---|---|
| 0 | 想做哪种？ | What shall I make? | 年度总结：一屏一句讲这一年，最后一张海报，会引用你说过的原话 · 一份报告：19 种样子里挑，比如期刊、体检报告、老黄历 · 上一周的周报：也是一屏一句，可以带吐槽 · 先看看样稿 / A style report: 19 to pick from · Show me samples first (the yearly and weekly pages are Chinese only, leave them out otherwise) | yearly page: `references/year.md`, time range is this year (in January: last year), reading the prompts is included. Weekly page: stop here and go on with `references/week.md`, which has its own questions. Say in the question that the other can be added afterwards. If you skip this question because the user asked for a yearly summary, question 3 has to say that it quotes them. Samples: the bundled gallery (`scripts/open_samples.py`, fictional data, 19 styles). If the user then names a style, remember it and skip the style question in round 3 |
| 1 | 回顾多长时间？（自定义就在 Other 里写，比如「9 月 1 日到 10 月 1 日」） | How far back? (custom: type it in Other) | 全部 · 最近 12 个月 · 今年 / All · Last 12 months · This year; a custom range comes through Other. When `issues.py last` finds a past issue, put 从上一期之后（第 N 期，截至 M 月 D 日）/ Since the last issue (No. N, up to DATE) first and recommend it | `--since/--until`, report title; "since the last issue" makes this the next issue |
| 2 | 报告给谁看？ | Who will see it? | 只有我自己 · 会发给朋友 · 给同事或公开 / Just me · Friends · Colleagues or public | sensitive check strictness, whether the heatmap stays (working hours), default style, PDF |
| 3 | 除了项目文件，还允许读什么？（多选） | Besides project files, what may I read? (multi) | 我打过的原话（找每个项目的第一句话）· 最近的完整对话（补过程故事，多花 token）· Codex 记录 · Cursor 记录 / My prompts (first words per project) · Recent full conversations (process stories, more tokens) · Codex sessions · Cursor workspaces | `--first-prompt`, dialogue.py, `--codex`, `--cursor`. None ticked: paths, times and project files only |

For the yearly page question 3 becomes: 年度总结会原样引用你打给 Claude 的话。除了这些和项目文件，还允许读什么？ with the
first option 就这些 (recommended), and one more: 别读我的原话，改做一份报告. Drop 最近的完整对话 (the yearly page has no use for
it). Leave out Codex and Cursor when the computer has
no data from them. Sending it is not optional: it is how the user learns that their words will be on the page.

If the user mentions another AI tool or projects in other places, or discover.py finds much less than they expect, ask the two
questions in `other-sources.md`.

## Round 2 — after discovery, before scanning

Show first: project count grouped by folder, exclusions with reasons, asset-only folders, cost estimate.

| # | 中文 | English | options |
|---|---|---|---|
| 4 | 清单对吗？ | Is this list right? | 对，开始 · 去掉一些（写名字或目录）· 还漏了目录（写路径）/ Yes, go · Remove some (names or folders) · Add folders (paths) |

Over 40 projects: write `projects.txt` and ask the user to edit it, then say "done".

Ask only when needed:
- several git emails look like the user's (work and personal): which count?
- nothing found: where do you usually keep projects?
- more than 200 projects: narrow the time range or folders?
- a folder holds both code and many sub-projects: one project or expand?

## Round 3 — after classification, before writing prose

Show the preview gallery first (rendered with the user's own data).

| # | 中文 | English | options | when |
|---|---|---|---|---|
| 5 | 要哪几种风格？（可以多选；看过样稿并已经选了就跳过，改成一句确认） | Which styles? (multiSelect; skip if already picked from the samples, just confirm) | three recommendations by audience (each with `preview` ASCII art from styles.md) · 我想自己编一种（写个主题）/ Make up my own (give a theme). Any other gallery style goes through the box's built-in free-text "Other" | always |
| 6 | 这几个项目可能不适合给别人看：A、B、C，怎么处理？ | These may not suit others: A, B, C. What should I do? | 换成普通的名字 · 从报告里删掉 · 保留原样 · 逐个说 / Give them ordinary names · Remove them · Keep as is · Decide one by one | audience ≠ just me and something is flagged |
| 7 | 要不要 PDF？ | Also a PDF? | 只要网页 · 网页 + PDF / Web page only · Web page + PDF | playwright installed |

Recommendations for question 5 (the box holds at most 4 options: 3 recommendations plus "make up my own"):
pick only styles whose meta.json `fit` includes the data's tier, prefer `kind` report or visual for a full
retrospective, and never recommend a `density: text` style as the main report for medium or large data.
- just me: journal, metro (if families exist) or stock, wrapped
- friends: wrapped, pokedex, awards
- colleagues/public: journal, annual-report, weather
- small tier: wrapped, rpg, awards (text-heavy checkup/receipt/verdict are fine here as short versions)
Always mention that the gallery has all 19, grouped by overview / report / visual.

If the chosen style has `art: weak` and an image-generation tool is available, add question 8:
| 8 | 这种风格的图是代码画的，比较朴素。要不要用图像生成重画封面和插图？ | This style's pictures are drawn by code. Generate artwork instead? | 用代码画就好 · 用图像生成（多花几分钟和额度）/ Code drawings are fine · Generate artwork (a few minutes and some credits) |

## After the yearly page

Ask once, when the user has seen the page, with WORK/preview/thumbs/_sheet.jpg (their own data) in the chat:

| # | 中文 | English | options |
|---|---|---|---|
| 9 | 同一份数据还能做成这 19 种样子，要不要挑几种放在最后一页？（可以多选，别的写在 Other 里） | (Chinese only) | three recommendations, each with its `preview` · 不用了，这样就好. Pick ones that say something the yearly page doesn't: almanac, awards, newspaper, journal, or metro when there are 3 families or more. Not wrapped (the same idea again), not stock when most projects have no git. Each pick costs a few minutes of writing, so recommend two or three, not all |

## "Don't ask, just do it"

All time · just me · paths, times and project files only · journal · web page only. If the user asked for a yearly summary:
the yearly page · this year · just me · their prompts for the quotes · no extra styles, but offer them at the end.
List these defaults at the end of the report message.
