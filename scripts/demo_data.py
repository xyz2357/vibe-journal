"""Generate fictional demo data for templates, tests and README screenshots.

Nothing here comes from a real person's projects. Writes into examples/demo/:
  full-zh.json  full-en.json    stage C: categories, families, statuses, lines
  stageA-zh.json stageA-en.json stage A: only script data (names, dates, counts)
  small-zh.json small-en.json   5 projects in 5 weeks, for the small-data tier

Usage: python scripts/demo_data.py
"""
import datetime as dt
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "examples" / "demo"

CATS = {
    "zh": [("game", "游戏"), ("tool", "工具"), ("lab", "AI 实验"), ("visual", "3D 与视觉"), ("words", "文字")],
    "en": [("game", "Games"), ("tool", "Tools"), ("lab", "AI experiments"), ("visual", "3D & visuals"), ("words", "Writing")],
}
STATUS = {"zh": ["想法", "原型", "能玩能用", "已上线"], "en": ["Idea", "Prototype", "Usable", "Shipped"]}

# (zh name, en name, category, family zh, family en, tags zh, tags en, status, zh line, en line)
F = [
    ("猫咖经营", "Cat Café Tycoon", "game", "猫咖", "Cat café", "经营,猫", "sim,cats", 2, "开一家猫咖，猫会挑客人", "Run a cat café where the cats pick the customers"),
    ("猫咪拼图", "Cat Jigsaw", "game", "猫咖", "Cat café", "解谜,猫", "puzzle,cats", 2, "拼图拼完猫会伸懒腰", "Finish the jigsaw and the cat stretches"),
    ("猫咖物语 2", "Cat Café Stories 2", "game", "猫咖", "Cat café", "经营,猫,叙事", "sim,cats,story", 1, "每只猫有自己的日记", "Every cat keeps a diary"),
    ("猫咖桌宠", "Café Desk Cat", "tool", "猫咖", "Cat café", "猫,桌宠", "cats,desk pet", 3, "趴在任务栏上的猫，久坐会提醒", "A cat on your taskbar that nags you to stand up"),
    ("小行星矿工", "Asteroid Miner", "game", "太空", "Space", "太空,肉鸽", "space,roguelite", 2, "挖矿、躲陨石，一局五分钟", "Mine and dodge, five minutes a run"),
    ("轨道快递", "Orbital Courier", "game", "太空", "Space", "太空,物理", "space,physics", 2, "用引力弹弓送包裹", "Deliver parcels with gravity slingshots"),
    ("星图生成器", "Star Chart Maker", "visual", "太空", "Space", "太空,生成", "space,generative", 3, "输入生日，画一张专属星图", "Type a birthday, get your own star chart"),
    ("太空电台", "Space Radio", "tool", "太空", "Space", "太空,音乐", "space,music", 1, "把 NASA 音频剪成白噪音", "NASA audio cut into white noise"),
    ("失重料理", "Zero-G Kitchen", "game", "太空", "Space", "太空,料理", "space,cooking", 0, "在空间站里做饭，汤会飘走", "Cook on a space station; the soup floats away"),
    ("骰子地牢", "Dice Dungeon", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,骰子", "roguelite,dice", 2, "每一格地牢都是一颗骰子", "Every dungeon tile is a die"),
    ("咖啡因爬塔", "Caffeine Spire", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,卡牌", "roguelite,cards", 2, "咖啡当法力，喝多了会手抖", "Coffee is mana; too much and your hand shakes"),
    ("邮差卡牌", "Postman Deck", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,卡牌", "roguelite,cards", 1, "送信路线就是出牌顺序", "Your delivery route is your card order"),
    ("菜市场肉鸽", "Wet Market Run", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,料理", "roguelite,cooking", 2, "砍价就是战斗", "Haggling is combat"),
    ("骰子地牢 2", "Dice Dungeon 2", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,骰子", "roguelite,dice", 1, "骰子会进化", "The dice evolve"),
    ("夜市大亨", "Night Market Tycoon", "game", "卡牌肉鸽", "Card roguelites", "肉鸽,经营", "roguelite,sim", 0, "摆摊卡牌，一晚一局", "A street-stall deckbuilder, one night per run"),
    ("天气日记", "Weather Diary", "tool", "天气", "Weather", "天气,习惯", "weather,habits", 2, "每天记一句话，配当天的天气", "One line a day, tagged with the weather"),
    ("云朵收集册", "Cloud Album", "visual", "天气", "Weather", "天气,生成", "weather,generative", 2, "拍云，自动认出是哪种云", "Snap a cloud, learn its type"),
    ("雨声白噪音", "Rain Machine", "tool", "天气", "Weather", "天气,音乐", "weather,music", 3, "按城市实时天气放雨声", "Plays rain from your city's live weather"),
    ("周报生成器", "Weekly Report Bot", "words", "写作助手", "Writing helpers", "写作,AI 协作", "writing,AI", 2, "把一周的提交写成周报", "Turns a week of commits into a report"),
    ("读书笔记卡", "Book Note Cards", "words", "写作助手", "Writing helpers", "写作,阅读", "writing,reading", 2, "划线一键变卡片", "Highlights become cards"),
    ("诗词接龙", "Poem Chain", "words", "写作助手", "Writing helpers", "写作,中文", "writing,poetry", 3, "和 AI 用古诗接龙", "Play poem chain with an AI"),
    ("旧信重写", "Old Letters", "words", "写作助手", "Writing helpers", "写作,叙事", "writing,story", 1, "把旧信改写成小说片段", "Rewrite old letters as fiction"),
    ("日程机器人", "Schedule Bot", "tool", "AI 管家", "AI helpers", "AI 协作", "AI", 2, "群里说一句就进日历", "Say it in chat and it lands in your calendar"),
    ("网页摘要插件", "Page Summarizer", "tool", "AI 管家", "AI helpers", "AI 协作,阅读", "AI,reading", 3, "浏览器里一键摘要", "One-click summaries in the browser"),
    ("会议纪要助手", "Meeting Minutes", "tool", "AI 管家", "AI helpers", "AI 协作", "AI", 1, "录音转纪要，自动分人", "Recordings to minutes, speakers split"),
    ("家庭账本 AI", "Family Ledger AI", "tool", "AI 管家", "AI helpers", "AI 协作,数据", "AI,data", 0, "拍小票记账", "Snap receipts to log spending"),
    ("体素灯塔", "Voxel Lighthouse", "visual", "体素小景", "Voxel dioramas", "3D", "3D", 2, "会转的灯塔，夜里有雾", "A turning lighthouse with night fog"),
    ("体素面馆", "Voxel Noodle Shop", "visual", "体素小景", "Voxel dioramas", "3D,料理", "3D,cooking", 2, "热气会从锅里冒出来", "Steam rises from the pots"),
    ("雪夜车站", "Snowy Station", "visual", "体素小景", "Voxel dioramas", "3D", "3D", 2, "火车进站，雪落在月台上", "A train pulls in as snow settles"),
    ("纸灯笼展", "Paper Lanterns", "visual", "体素小景", "Voxel dioramas", "3D,中文", "3D,festival", 1, "可以自己画灯笼", "Paint your own lanterns"),
]
SINGLES = [
    ("汉字俄罗斯方块", "Hanzi Tetris", "game", "中文,解谜", "puzzle,language", 2, "部首拼成字才会消除", "Rows clear when radicals form a character"),
    ("番茄钟花园", "Pomodoro Garden", "tool", "习惯", "habits", 3, "专注一次长一朵花", "Each focus session grows a flower"),
    ("二维码艺术", "QR Art", "visual", "生成", "generative", 2, "能扫的像素画", "Pixel art that still scans"),
    ("字体试衣间", "Font Fitting Room", "tool", "设计", "design", 2, "一句话换二十种字体看", "See one sentence in twenty fonts"),
    ("打字赛车", "Typing Racer", "game", "竞速", "racing", 2, "打字越准车越快", "Type accurately to drive faster"),
    ("浇水提醒", "Plant Reminder", "tool", "习惯", "habits", 2, "按植物种类算浇水日", "Watering days by plant species"),
    ("城市噪音地图", "City Noise Map", "lab", "数据", "data", 1, "众包测分贝", "Crowdsourced decibel map"),
    ("古诗配图", "Poem Painter", "lab", "中文,生成", "poetry,generative", 1, "给古诗生成插画", "Illustrations for classical poems"),
    ("跳绳计数器", "Jump Rope Counter", "tool", "运动", "sport", 2, "用摄像头数跳绳", "Counts jumps from the webcam"),
    ("冰箱库存", "Fridge Stock", "tool", "料理", "cooking", 1, "快过期的先吃", "Eat what expires first"),
    ("拼豆图案", "Bead Patterns", "visual", "生成", "generative", 3, "照片转拼豆图纸", "Photos to fuse-bead patterns"),
    ("旅行打包清单", "Packing List", "tool", "习惯", "habits", 2, "按目的地天气生成清单", "Lists from the destination's weather"),
    ("迷你钢琴", "Mini Piano", "game", "音乐", "music", 2, "键盘弹钢琴，自动配和弦", "Keyboard piano with auto chords"),
    ("键盘音效试听", "Keyboard Sounds", "lab", "音乐", "music", 1, "比较二十种机械轴的声音", "Compare twenty switch sounds"),
    ("表情包搜索", "Meme Search", "lab", "AI 协作,图像", "AI,images", 2, "用一句话搜表情包", "Search memes with a sentence"),
    ("读书时间统计", "Reading Tracker", "tool", "阅读,数据", "reading,data", 2, "电子书阅读时长画成图", "Charts your e-reader time"),
    ("路线随机器", "Random Route", "tool", "地图", "maps", 0, "周末随机一条散步路线", "A random walking route for weekends"),
    ("公司周报自动化", "Work Report Automation", "tool", "AI 协作", "AI", 2, "给公司内部系统填周报", "Fills in the company report system"),
    ("家谱查看器", "Family Tree Viewer", "visual", "数据", "data", 1, "把家谱表格画成树", "Turns a family spreadsheet into a tree"),
    ("生日倒数", "Birthday Countdown", "tool", "习惯", "habits", 3, "朋友生日前一周提醒", "Reminds you a week before friends' birthdays"),
    ("咒语生成器", "Spell Generator", "lab", "AI 协作,生成", "AI,generative", 0, "给 AI 画图写咒语", "Writes prompts for image models"),
    ("收据整理", "Receipt Sorter", "tool", "数据", "data", 1, "拍照归档报销单", "Photo-file your expense receipts"),
]
SENSITIVE = {"公司周报自动化": "work"}
UNTITLED = {"自走棋试验": "untitled-2", "咒语生成器": "New folder (3)", "收据整理": "test-receipt", "路线随机器": "walk", "城市噪音地图": "noise", "键盘音效试听": "kbd"}
ROOTS = ["side-projects", "Desktop", "code"]


def build(lang, seed=7):
    rnd = random.Random(seed)
    zh = lang == "zh"
    start, end = dt.date(2025, 12, 1), dt.date(2026, 9, 30)
    span = (end - start).days
    rows = []
    # family members keep their order; singles are scattered. Births accelerate over time.
    for k, f in enumerate(F):
        rows.append(dict(src=f, fam=True, key=k))
    for k, s in enumerate(SINGLES):
        rows.append(dict(src=s, fam=False, key=100 + k))
    n = len(rows)
    dates = sorted(start + dt.timedelta(days=int(span * (rnd.random() ** 0.55))) for _ in range(n))
    # families should be born in order, spread out; assign dates by shuffling then sorting within families
    rnd.shuffle(rows)
    fam_seen = {}
    pairs = list(zip(dates, rows))
    # stable fix: within each family, members get their dates in listed order
    by_fam = {}
    for d, r in pairs:
        if r["fam"]:
            by_fam.setdefault(r["src"][3], []).append((d, r))
    for fam, lst in by_fam.items():
        ds = sorted(d for d, _ in lst)
        rs = sorted((r for _, r in lst), key=lambda r: r["key"])
        for d, r in zip(ds, rs):
            r["date"] = d
    for d, r in pairs:
        r.setdefault("date", d)
    rows.sort(key=lambda r: (r["date"], r["key"]))
    items = []
    for i, r in enumerate(rows):
        s = r["src"]
        if r["fam"]:
            name = s[0] if zh else s[1]
            cat, fam, tags, st, line = s[2], (s[3] if zh else s[4]), (s[5] if zh else s[6]), s[7], (s[8] if zh else s[9])
        else:
            name = s[0] if zh else s[1]
            cat, fam, tags, st, line = s[2], None, (s[3] if zh else s[4]), s[5], (s[6] if zh else s[7])
        commits = 0 if rnd.random() < 0.45 else int(rnd.paretovariate(1.3) * 6)
        last = min(end, r["date"] + dt.timedelta(days=int(rnd.random() ** 2 * 60)))
        has_title = s[0] not in UNTITLED
        items.append(dict(
            id=f"p{i + 1:03d}", name=name, has_title=has_title, folder=None if has_title else UNTITLED[s[0]],
            date=r["date"].isoformat(), last=last.isoformat(), commits=commits,
            files=int(rnd.lognormvariate(3.3, 1.0)) + 2, prompts=int(rnd.lognormvariate(3.0, 0.9)),
            sessions=int(rnd.random() * 6), where=ROOTS[0 if rnd.random() < 0.75 else (1 if rnd.random() < 0.5 else 2)],
            line=line, cat=cat, st=st, fam=fam, tags=[t for t in tags.split(",") if t],
            sensitive=SENSITIVE.get(s[0]),
        ))
    return items


def heat(rnd, total, night_share):
    grid = [[0] * 24 for _ in range(7)]
    weights = []
    for w in range(7):
        for h in range(24):
            base = 0.15
            if 9 <= h <= 12: base = 0.8
            if 13 <= h <= 18: base = 1.2
            if 19 <= h <= 23: base = 1.0
            if h <= 3: base = night_share
            if w >= 5: base *= 0.7
            weights.append((w, h, base))
    tw = sum(b for _, _, b in weights)
    for w, h, b in weights:
        grid[w][h] = int(round(total * b / tw * (0.6 + 0.8 * rnd.random())))
    return grid


def doc(lang, items, stage, rnd):
    zh = lang == "zh"
    for it in items:
        folder = it.pop("folder", None)
        if stage == "A":
            # before scanning, untitled projects only have their folder name
            it.update(line=None, cat=None, st=None, fam=None, tags=[], sensitive=None)
            if folder:
                it["name"] = folder
    milestones = []
    if stage != "A":
        firsts = [
            (lambda i: True, "第一个点子", "First idea"),
            (lambda i: i["cat"] == "game", "第一个游戏", "First game"),
            (lambda i: "3D" in i["tags"], "第一个 3D 作品", "First 3D piece"),
            (lambda i: i["fam"] is not None, "第一个系列开篇", "First series begins"),
            (lambda i: i["st"] == 3, "第一次上线", "First launch"),
        ]
        for cond, tz, te in firsts:
            hit = next((i for i in items if cond(i)), None)
            if hit:
                milestones.append([hit["date"], tz if zh else te, hit["name"]])
        milestones.sort()
    total_commits = sum(i["commits"] for i in items)
    return dict(
        version=1, lang=lang,
        meta=dict(subject="你" if zh else "you", **{"from": items[0]["date"]}, to="2026-09-30", roots=ROOTS, issue=None, sample=True),
        categories=[] if stage == "A" else [dict(id=c, name=n) for c, n in CATS[lang]],
        status_names=STATUS[lang],
        items=items,
        heat=dict(commits=heat(rnd, total_commits, 0.35), prompts=heat(rnd, sum(i["prompts"] for i in items), 0.5)),
        milestones=milestones,
        ruins=["old-bot", "test2"],
        texts={},
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for lang in ("zh", "en"):
        rnd = random.Random(11)
        full = build(lang)
        (OUT / f"full-{lang}.json").write_text(json.dumps(doc(lang, [dict(i) for i in full], "C", random.Random(3)), ensure_ascii=False, indent=1), encoding="utf-8")
        (OUT / f"stageA-{lang}.json").write_text(json.dumps(doc(lang, [dict(i) for i in full], "A", random.Random(3)), ensure_ascii=False, indent=1), encoding="utf-8")
        # small tier: the last five projects of a five-week window, renumbered
        small = [dict(i) for i in full if i["date"] >= "2026-08-26"][:5]
        for k, it in enumerate(small):
            it["id"] = f"p{k + 1:03d}"
            it["commits"] = it["commits"] or 3
            it["prompts"] = max(it["prompts"], 20)
        sd = doc(lang, small, "C", random.Random(5))
        sd["meta"]["from"] = small[0]["date"]
        sd["heat"]["commits"] = None
        sd["ruins"] = []
        (OUT / f"small-{lang}.json").write_text(json.dumps(sd, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", sorted(p.name for p in OUT.glob("*.json")))


if __name__ == "__main__":
    main()
