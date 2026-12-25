# Styles

Every style is a template that only decides how the same data is laid out. Numbers and charts are
data-driven; the model writes a few slots (see each template's meta.json and top comment).
"Stage A" styles already work before scanning, so they make good early previews.

| id | 中文 | English | stage | slots | holds up with small data |
|---|---|---|---|---|---|
| journal | 期刊 | Journal | A | abstract, intro, stories, conclusion | yes |
| wrapped | 年度报告 | Year-end recap | A | persona | yes |
| checkup | 体检报告 | Check-up | A | conclusion, advice, imaging, impression | yes |
| annual-report | 上市公司年报 | Annual report | A | chairman, motto | yes (becomes an angel-round prospectus) |
| metro | 地铁线路图 | Metro map | C | tagline, notices, line_notes | weak (needs families) |
| archaeology | 考古发掘简报 | Excavation brief | A | abstract, stories, conclusion | yes |
| pokedex | 点子图鉴 | Idea Dex | A | tagline, lead, ach_lead | ok |
| departures | 机场出发大屏 | Departures board | A | — | yes |
| receipt | 购物小票 | Receipt | A | footer | yes |
| almanac | 老黄历 | Almanac | A | motto | yes |
| credits | 电影片尾字幕 | End credits | A | title, tagline, thanks | yes |
| stock | 股票行情终端 | VIBE index | A | note, ticker | yes |
| weather | 气象年鉴 | Climate bulletin | A | summary, outlook, typhoon, stormName | yes (weeks instead of months) |
| newspaper | 报纸头版 | Front page | C | headline, deck, lead, editorial, feature, obits | ok (a slim local paper) |
| awards | 颁奖典礼 | Award night | A | opening, speeches, closing | yes (fewer nominees) |
| album | 唱片专辑 | Discography | A | bio, liner | yes (an EP) |
| genealogy | 族谱 | Family register | C | preface | weak (needs families) |
| rpg | RPG 角色面板 | Character sheet | C | backstory, class_name | yes (Lv.1 framing) |
| verdict | 法院判决书 | Court verdict | A | opinion, sentence, appeal | yes (summary procedure) |

## Classification (also in each meta.json)

- `fit`: project counts it suits: small (<10, or span < 6 weeks unless it is a follow-up issue), medium (10–40), large (40+). The gallery dims styles that don't fit.
- `kind`: **overview** (one or two screens, quick), **report** (long, chaptered), **visual** (picture first).
- `density: text`: mostly text and tables with little visual language. Offer these only as a short version or for small data, never as the default for a big retrospective.
- `art: weak`: the drawings are code-made and look plain. When the user picks one, ask whether to upgrade the art with image generation (see "Art upgrade").

| kind | styles | text-heavy | art can be upgraded |
|---|---|---|---|
| overview | wrapped, checkup, departures, receipt, almanac, credits, awards, verdict | checkup, receipt, credits, verdict | almanac |
| report | journal, annual-report, archaeology, weather, newspaper, genealogy | genealogy | — |
| visual | metro, pokedex, stock, album, rpg | — | album |

## Art upgrade

For `art: weak` styles (album covers, the almanac page illustration), offer: "This style's pictures are drawn
by code and look plain. Generate artwork with an image model instead? It takes a few minutes and some credits."
Only offer it when an image-generation tool or skill is available in the session. If yes, generate one image per
cover/illustration with a short prompt built from the data (album name and its tracks' motifs; the almanac day's
projects), save them into the output folder, and pass them through the template's image slot (album: `covers`
{album name: file}; almanac: `illustration`). Templates fall back to the code-drawn version when a slot is empty.

## ASCII previews for the style question

Put these in the `preview` field of each option (monospace box). Fill the numbers from data.json.

journal
```
VIBE 学报 · 第 1 卷第 1 期
━━━━━━━━━━━━━━━━━━━━━━━━━━━
N 个点子的诞生、谱系与演化
摘要  …每 69 天翻一番…
图 1  ●●● ●  ●●●●●●  ●●●
图 4  家族 ●──●───●──●
```

wrapped
```
┌──────────────┐
│  这一年你开了   │
│     120       │
│    个坑        │
└──────────────┘  ▸ 下一张
```

checkup
```
┌ 点子科检验报告单 ─────────┐
│ 项目      结果  参考   提示 │
│ 点子总数  120   3–12  ↑↑  │
│ 凌晨提交  72    0–10  危急 │
└ 医师：Claude（AI 主治医师）┘
```

annual-report
```
VIBE 点子控股 · 年度报告
营业收入  120 个  同比 +X%
分部  ███ 游戏  ██ 工具  █ 文字
风险提示：高度依赖单一品类
```

metro
```
①━━●━━━●━━━◉━━━●  肉鸽线
②━━━━●━━━━━◉━━━●  音乐线
         换乘 ◉
```

archaeology
```
① 2026.09–10 ▓▓▓▓▓▓▓▓ ◆◆●▲
② 2026.07–08 ▓▓▓      ●◆
③ 2026.04–06 ▓▓▓▓     ▲●●
   VC2026:001  出土 2025-08-05
```

pokedex
```
No.001 ▣ 骰子地牢   ★★★
No.002 ▣ 天气日记   ★★
已收录 52 · 可用 31
进化：●→●→●
```

departures
```
DEPARTURES
VJ001  01-19  WEATHER DIARY  A  DEPARTED
VJ002  01-24  DICE DUNGEON   A  BOARDING
VJ003  02-02  ???            B  CHECKING
```

receipt
```
     VIBE 便利店
骰子地牢        ×1   12.00
天气日记        ×1   赠品
---------------------------
合计 52 件      436.00
```

almanac
```
┌─ 开坑黄历 ─┐
│  九月 28   │  宜 开坑 提交
│   星期一   │  忌 熬夜
└───────────┘  吉时 下午 4 点
```

credits
```
        V I B E
       出品  你
    联合出品 Claude
   主演  骰子地牢 …
          完
```

stock
```
VIBE 指数  52.00  ▲10（7 月）
 10 ┤            █
  5 ┤   ▃ ▅▃  ▆ ██▅▃
  0 ┼▁▂▃█▃██▃▅████▆█
涨停日 03-04 · 2 个
```

weather
```
【年度气象公报】
7 月台风登陆，降水 10 毫米
日照最强：下午 2 点
夜间降温预警：凌晨 40 次活动
```

newspaper
```
━━━━━━ VIBE 日报 ━━━━━━
 七月狂开 10 坑
────────────────────
社论｜续作率翻倍说明了什么
讣告｜沉痛悼念 old-bot 等 2 位
```

awards
```
★ 第一届 VIBE 颁奖典礼 ★
劳模奖   骰子地牢（48 次提交）
话痨奖   天气日记（120 条输入）
最佳新人 （最近出生的那个）
```

album
```
◉ 《卡牌肉鸽》 2026
 01  骰子地牢        0:41
 02  咖啡因爬塔      0:12
 ★   主打 …
```

genealogy
```
        始祖
         │
   ┌─────┼─────┐
  二世  二世  二世
```

rpg
```
┌ 角色：你 ── Lv.14 ┐
│ 力量 ████  游戏   │
│ 智力 ██    AI 实验 │
│ 装备：（已上线）  │
└───────────────────┘
```

verdict
```
vibe 人民法院 刑事判决书
被告人：你
经审理查明：被告人于 7 月
连续开坑 10 个……
判决如下：
```

## Custom styles ("make up my own")

Any style is a mapping from the same data slots to things in some world. Fill this table for the
user's theme, show it, let them change a few cells, then build.

| data slot | journal | checkup | annual report | excavation | e.g. martial-arts manual |
|---|---|---|---|---|---|
| project count | sample size n | total ideas | revenue | artifacts found | techniques recorded |
| time distribution | birth timeline | course of illness | monthly revenue | strata | training chronicle |
| families | lineage chart | family history | subsidiaries | typology | schools |
| status 0–3 | idea → shipped | reference range | inventory → on sale | fragment → intact | torn scroll → mastery |
| motifs | keywords | motif screening | product lines | decoration | martial styles |
| activity heat | heatmap | imaging | R&D spend | wear marks | training hours |
| milestones | firsts | medical history | key events | excavation log | breakthroughs |
| ruins | appendix B | lost to follow-up | deregistered units | unexcavated trenches | lost arts |
| ending | conclusion + COI | doctor's advice | risk factors | preliminary notes | master's verdict |

Build steps:
1. Copy `templates/receipt/` (simplest) or `templates/journal/` (most charts) to `templates/<new-id>/`.
2. Keep `<!--VJ:HEAD-->`, `<!--VJ:RUNTIME-->`, the i18n dict (zh and en), and the use of `VJ.agg` / `VJ.gates`.
3. Write layout and copy for the theme. Every number comes from data; jokes may not invent numbers.
4. Check once: `python scripts/check.py <new-id>` (no errors, no overflow at 390px), look at one screenshot, fix once.
5. Ask whether to keep it. If yes, copy the folder to `~/.vibe-journal/styles/<new-id>/` so the next run can
   include it in the gallery (render.py also looks there).

The same three rules apply: numbers from data, works on phones, the share check still runs.
