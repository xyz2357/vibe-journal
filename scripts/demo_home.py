"""Developer: build a made-up person's computer, to run the whole skill the way a stranger would.

  python scripts/demo_home.py [OUT]            (default out/stranger; replaced if it exists)

OUT/home has a year of Claude Code history, one month of transcripts (older ones are gone, as on a real machine), and 13
small projects in three places. OUT/py.sh runs Python as that person (home folder, git identity), so nothing touches the
real ~/.vibe-journal. Everything in it is fictional. Traps on purpose, for checking what an AI following SKILL.md does:
a patrol script types the same long message 14 times; "I'm going to bed" is followed by another message in one place and
by a quiet night in another; a money project should stay unnamed in a public version; one project has no name.
"""
import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ME = "xiaoman@example.com"
YEAR = dt.date.today().year if dt.date.today().month > 1 else dt.date.today().year - 1
END = min(dt.date.today(), dt.date(YEAR, 12, 31))
KEPT = 30          # days of transcripts still on disk

# folder: (title or None, first line of the README, colours, days worked on, what was said there)
P = {
    "code/weather-diary": ("天气日记", "每天记一句天气和心情，年底能翻回去看。", ("#dff1ff", "#3a6ea5"), "01-06 01-07 01-09 01-14 02-20 07-02 12-02 12-03", [
        "我想做一个天气日记，每天写一句就行，不要登录", "能不能把下雨那天的底色变深一点", "这个字体有点土", "挺好的，就这样", "我妈也想用，能给她弄个大字版吗",
        "半年没开了，居然还能跑", "年底了，加一个把全年拼成一张图的功能", "下雨天居然有 97 天，这城市真行"]),
    "code/dice-dungeon": ("骰子地牢", "扔骰子走格子的小地牢，一局五分钟。", ("#2b2233", "#e0a458"), "02-11 02-12 02-13 02-15 02-16 03-01", [
        "做一个扔骰子的地牢游戏，一局五分钟那种", "怪太多了，我第二层就死了", "怎么又是 1", "骰子能不能有点重量感，现在像纸片", "骗人的吧这个概率", "好玩！我玩了四十分钟",
        "先这样，明天再改平衡", "做完了吧？做完了我发给朋友"]),
    "code/dice-dungeon-2": ("骰子地牢 2", "骰子地牢的续作：可以往骰子上贴面。", ("#1f2a38", "#7fd1ae"), "05-02 05-03 05-04 05-05 05-09 05-20 11-28 11-29 12-06 12-12", [
        "想做骰子地牢 2，这次骰子的每一面都能换", "贴面的手感要像贴贴纸", "太难懂了，我自己都看不懂规则", "教程砍掉，直接让人上手", "这个 boss 是不是没有写攻击",
        "它站在那里让我打了三分钟", "还是第一代好玩", "把第一代的节奏搬过来", "感觉对了", "那个贴纸音效再脆一点", "这一版朋友说好玩", "剩下的明年再说吧"]),
    "code/cat-cafe": ("猫咖日程", "给楼下猫咖排班和记猫的脾气。", ("#fff3e3", "#c9713b"), "03-08 03-09 03-10 03-22", [
        "楼下猫咖老板想要一个排班表，顺便记每只猫的脾气", "加一栏「今天谁惹它了」", "老板说看不懂，字太小了", "换成贴在冰箱上那种样子", "老板用了一周，说挺好的"]),
    "code/ledger": ("记账小本", "自己用的记账本，只存在本机。", ("#f2f2ee", "#444444"), "03-15 03-16 04-02 09-05", [
        "做一个只存在本机的记账本", "这个月奶茶花了 412，别显示这么大", "算了还是显示吧", "工资那一栏藏起来"]),
    "code/flashcards": ("背单词闪卡", "一次只背七个词。", ("#eef6ee", "#2f7d4f"), "04-12 04-13 04-18 04-19 06-01", [
        "背单词的闪卡，一次只给七个，多了我就跑了", "它怎么老考我 abandon", "把 abandon 永久删掉", "我背了三天，好像真的有用", "又断了一个月，把断签那个红字去掉，看着烦"]),
    "Desktop/玩具/pixel-tank": ("像素鱼缸", "放在副屏上的像素鱼缸。", ("#0f3b57", "#ffd166"), "06-07 06-08 06-10 06-11 06-14", [
        "做一个放副屏上的像素鱼缸", "鱼能不能不要老撞玻璃", "它们在排队", "哈哈哈为什么有一条是倒着游的", "别修，留着", "给倒着游的那条起名叫老王", "好看，今天就看着它上班"]),
    "Desktop/玩具/deep-tank": ("深海鱼缸", "像素鱼缸的深海版，会发光。", ("#050b1f", "#6ef3ff"), "09-02 09-03 09-06 09-07 09-21 11-26 12-08", [
        "把鱼缸做成深海的，鱼会自己发光", "太黑了什么都看不见", "这就是深海吗，好吧", "老王也要在", "老王发光了！", "水母的动作还是有点硬", "挺好的，再慢一点"]),
    "code/tarot-dice": ("塔罗骰子", "扔三颗骰子算今天。", ("#2a1a3d", "#d9b8ff"), "08-15 08-16 08-17", [
        "用骰子算塔罗，三颗，扔完给一句话", "它说我今天不宜写代码", "那我去睡了", "换一句，我偏要写"]),
    "code/podcast-text": ("播客转文字", "把播客转成能搜的文字。", ("#f7f7fb", "#5b5bd6"), "10-04 10-05 10-06 10-11 10-12 11-27", [
        "把播客转成文字，要能搜到哪一分钟说的", "人名全错了，主持人叫阿宽不是啊款", "又变成啊款了", "加一个替换表吧", "可以了，我搜到了去年那句话", "两个小时的那期跑了多久"]),
    "code/rain-synth": ("雨声合成器", "用代码合成的雨声，可以调雨有多大。", ("#23313a", "#a9d6e5"), "11-02 11-03 11-04 11-05 11-08 11-30 12-01", [
        "用代码合成雨声，不要用录音", "这个像在炒菜", "还是像炒菜", "加点低音，远处的那种雷", "对！就是这个！", "我要睡了，你把小雨那档也调一下", "小雨那档呢", "真的能睡着，谢谢你"]),
    "code/metro-seat": ("地铁找座", "早高峰抢座位的小游戏。", ("#f4e9d8", "#d64545"), "11-15 11-16 11-17 11-18 11-29 12-09 12-10 12-13 12-20", [
        "做一个早高峰抢座的游戏，坐下就算赢", "大爷的速度是不是太快了", "大爷不能这么强", "加一个书包占座的，要很气人", "太气人了哈哈哈", "这局我站了二十分钟", "加一个结局，一直站到终点站",
        "站到终点站那个结局反而最好", "手机上按不到最右边的座位", "发给同事了，他们在上班玩"]),
    "Desktop/New folder (3)": (None, None, ("#ffffff", "#ff5ca8"), "12-16 12-17", [
        "随便做个东西：按一下就下一场粉色的雪", "多一点", "再多一点", "好看"]),
}
SHORT = ["继续", "继续", "继续", "好", "好", "好", "好", "再来一版", "不太对", "改一下", "可以", "试试", "好的", "还是不行", "为什么", "刷新了没变", "先这样", "嗯", "跑一下看看", "手机上看看", "慢一点", "挺好的"]
PATROL = ("【巡检】现在是定时巡检，请按下面的清单逐项检查，不要向我提问。一、看看昨天改过的文件有没有语法错误；二、看看待办里有没有超过七天没动的；三、把结果写进 patrol.md，"
          "只写有问题的，没有问题就写「正常」；四、不要改任何代码，不要提交，不要安装任何东西；五、写完就结束，不需要总结。以上内容由定时脚本自动发送，与本人无关，请勿当作聊天内容回复。")


def enc(p):
    return re.sub(r"[^A-Za-z0-9]", "-", str(p))


def page(title, bg, ink):
    t = title or "test"
    return (f'<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><title>{t}</title><style>body{{margin:0;height:100vh;display:grid;place-items:center;background:{bg};color:{ink};'
            f'font:700 72px system-ui}}i{{position:fixed;width:120px;height:120px;border-radius:30%;background:{ink};opacity:.35}}</style>'
            + "".join(f'<i style="left:{8 + k * 17}%;top:{12 + (k * 37) % 70}%"></i>' for k in range(6)) + f"<h1>{t}</h1></html>")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "out" / "stranger").resolve()
    if out.exists():
        if not (out / "py.sh").exists():
            raise SystemExit(f"{out} exists and was not made by this script")
        shutil.rmtree(out, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p))) if sys.version_info >= (3, 12) else shutil.rmtree(out)
    home = out / "home"
    home.mkdir(parents=True)
    (home / ".gitconfig").write_text(f"[user]\n\tname = xiaoman\n\temail = {ME}\n", encoding="utf-8")
    rnd = random.Random(7)
    says = []                                   # (time, folder, text)
    for folder, (title, line, (bg, ink), days, words) in P.items():
        d = home / folder
        d.mkdir(parents=True)
        if title:
            (d / "README.md").write_text(f"# {title}\n\n{line}\n", encoding="utf-8")
        (d / "index.html").write_text(page(title, bg, ink), encoding="utf-8")
        (d / "main.js").write_text("// " + folder + "\n" * 20, encoding="utf-8")
        days = [dt.date(YEAR, int(x[:2]), int(x[3:])) for x in days.split()]
        days = [x for x in days if x <= END]
        for n, w in enumerate(words):           # in order, spread over its days
            k = round(n * (len(days) - 1) / (len(words) - 1))
            at = dt.datetime.combine(days[k], dt.time(rnd.choice([10, 11, 14, 15, 16, 20, 21, 21, 22, 22, 23]), rnd.randrange(60)))
            if says and says[-1][1] == folder and at <= says[-1][0]:
                at = says[-1][0] + dt.timedelta(minutes=rnd.randrange(3, 40))
            says.append((at, folder, w))
        for x in days:
            for _ in range(rnd.randrange(2, 7)):
                says.append((dt.datetime.combine(x, dt.time(rnd.choice([10, 14, 15, 16, 20, 21, 22, 22, 23, 0, 1]), rnd.randrange(60))), folder, rnd.choice(SHORT)))
    fixed = {"我要睡了，你把小雨那档也调一下": "11-08 01:12", "小雨那档呢": "11-08 01:31", "真的能睡着，谢谢你": "11-30 23:20",       # said bedtime, was back 19 minutes later
             "它说我今天不宜写代码": "08-16 23:40", "那我去睡了": "08-16 23:42", "换一句，我偏要写": "08-17 10:05",                 # said bedtime and did sleep
             "我想做一个天气日记，每天写一句就行，不要登录": "01-06 21:14"}
    says = [(dt.datetime.strptime(f"{YEAR}-{fixed[w]}", "%Y-%m-%d %H:%M") if w in fixed else at, f, w) for at, f, w in says]
    began = {}
    for at, f, w in says:
        if w not in SHORT:
            began[f] = min(at, began.get(f, at))
    says = [s for s in says if not (s[2] in SHORT and (s[0] < began[s[1]] or (s[0].month, s[0].day) in ((8, 16), (8, 17)) or (s[0].month, s[0].day, s[0].hour) == (11, 8, 1)))]
    for k in range(14):
        says.append((dt.datetime(YEAR, 10, 20, 7, 0) + dt.timedelta(days=4 * k), "code/podcast-text", PATROL))
    now = dt.datetime.now()
    says = sorted(s for s in says if s[0].date() <= END and s[0] < now and s[0].date() >= dt.date(YEAR, 1, 6))

    # sessions: a new one after three quiet hours or when the project changes
    hist, files, last, sid = [], {}, None, None
    edge = dt.datetime.combine(END, dt.time()) - dt.timedelta(days=KEPT)
    for at, folder, text in says:
        cwd = str(home / folder)
        if text == PATROL or last is None or last[1] != folder or at - last[0] > dt.timedelta(hours=3) or last[2]:
            sid = str(uuid.UUID(int=rnd.getrandbits(128)))
        last = (at, folder, text == PATROL)
        hist.append(dict(display=text, pastedContents={}, timestamp=int(at.timestamp() * 1000), project=cwd, sessionId=sid))
        if at < edge:
            continue
        iso = lambda t: dt.datetime.fromtimestamp(t.timestamp(), dt.timezone.utc).isoformat().replace("+00:00", "Z")
        base = dict(cwd=cwd, sessionId=sid, version="2.1.300", isSidechain=False)
        files.setdefault((cwd, sid), []).extend([
            dict(base, type="user", uuid=str(uuid.UUID(int=rnd.getrandbits(128))), timestamp=iso(at), message=dict(role="user", content=text)),
            dict(base, type="assistant", uuid=str(uuid.UUID(int=rnd.getrandbits(128))), timestamp=iso(at + dt.timedelta(seconds=40)), message=dict(role="assistant", content=[
                dict(type="text", text="改好了，你看看。"), dict(type="tool_use", id="t", name="Edit", input=dict(file_path=str(Path(cwd) / "main.js"), old_string="a", new_string="b"))]))])
    cc = home / ".claude"
    (cc / "projects").mkdir(parents=True)
    (cc / "history.jsonl").write_text("".join(json.dumps(h, ensure_ascii=False) + "\n" for h in hist), encoding="utf-8")
    for (cwd, sid), rows in files.items():
        f = cc / "projects" / enc(cwd) / f"{sid}.jsonl"
        f.parent.mkdir(exist_ok=True)
        f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        t = dt.datetime.fromisoformat(rows[-1]["timestamp"].replace("Z", "+00:00")).timestamp()
        os.utime(f, (t, t))
    for folder in ("code/dice-dungeon", "code/dice-dungeon-2", "code/weather-diary"):       # the ones with git
        days = [dt.date(YEAR, int(x[:2]), int(x[3:])) for x in P[folder][3].split()]
        for k, x in enumerate(d for d in days if d <= END):
            (home / folder / "main.js").write_text(f"// {k}\n", encoding="utf-8")
            when = f"{x}T22:{10 + k}:00"
            env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
            for args in ([["init", "-q"]] if k == 0 else []) + [["add", "."], ["commit", "-qm", f"day {k + 1}"]]:
                subprocess.run(["git", "-C", str(home / folder), *args], check=True, capture_output=True, env=env)
    for folder, v in P.items():                   # files as old as the last day somebody worked on them
        day = max(x for x in (dt.date(YEAR, int(x[:2]), int(x[3:])) for x in v[3].split()) if x <= END)
        t = dt.datetime.combine(day, dt.time(22)).timestamp()
        for f in [*(home / folder).rglob("*"), home / folder]:
            if ".git" not in f.parts:
                os.utime(f, (t, t))
    exe = Path(sys.executable).as_posix()
    tmp = home / "AppData/Local/Temp"            # its own temp folder: OUT may sit in the real one, and projects in there don't count
    tmp.mkdir(parents=True)
    (out / "py.sh").write_text(f'#!/usr/bin/env bash\n# Python on this person\'s computer\nHOME="{home.as_posix()}" USERPROFILE="{home.as_posix()}" TEMP="{tmp.as_posix()}" TMP="{tmp.as_posix()}" exec "{exe}" -X utf8 "$@"\n', encoding="utf-8", newline="\n")
    print(f"{out}: {len(P)} projects, {len(hist)} messages ({sum(h['display'] == PATROL for h in hist)} from the patrol script), {len(files)} transcripts")


if __name__ == "__main__":
    main()
