"""Render vibe-journal templates into standalone HTML files.

  python scripts/render.py --data data.json --style journal            # one style -> out/journal.html
  python scripts/render.py --data data.json --all                      # every style + out/index.html gallery
  python scripts/render.py --data data.json --style journal stock rpg  # several styles + out/index.html listing them
  python scripts/render.py --data data.json --style journal --texts texts.json --share share.json --pdf

--texts   JSON object of model-written prose for the chosen style (see each template's slot list)
--share   JSON object {item_id: "drop" | "keep" | {"name": "...", "line": "..."}} for sensitive items;
          without it, every item flagged sensitive is dropped from a --public render
--public  apply share decisions (implied by --share)
--shots   also write out/thumbs/<style>.jpg and thumbs/_sheet.jpg, all of them on one image to show in chat
          (needs playwright + pillow; on by default with --all or several styles)
--pdf     also write out/<style>.pdf (needs playwright)
--images  also write out/share/<style>-phone.png and -wide.png, the whole page at phone and desktop width, and give
          each page a button that saves the one matching the view (needs playwright)
--short / --full   text-heavy styles (density "text") default to a short layout unless the data is small

Output pages are single files: data, shared runtime and styles are inlined, no network
access except the optional Google Fonts stylesheet a template may link (with system fallbacks).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / "templates"
USER_STYLES = Path.home() / ".vibe-journal" / "styles"   # custom styles the user chose to keep
_DIRS = {}
ITEM_FIELDS = ["id", "name", "has_title", "date", "last", "commits", "files", "prompts", "sessions", "where",
               "line", "cat", "st", "fam", "tags", "carried"]
TOP_FIELDS = ["version", "lang", "meta", "categories", "status_names", "items", "heat", "milestones", "ruins", "texts"]


_METAS = []


def styles():
    if _METAS:
        return [dict(m) for m in _METAS]
    out = []
    for base in (TPL, USER_STYLES):
        if not base.exists():
            continue
        for d in sorted(base.iterdir()):
            if d.is_dir() and not d.name.startswith("_") and (d / "index.html").exists() and d.name not in _DIRS:
                meta = json.loads((d / "meta.json").read_text(encoding="utf-8")) if (d / "meta.json").exists() else {}
                meta["id"] = d.name
                _DIRS[d.name] = d
                out.append(meta)
    out.sort(key=lambda m: (m.get("order", 99), m["id"]))
    _METAS.extend(out)
    return [dict(m) for m in out]


def clean(data, share=None, public=False):
    """Whitelist fields, apply share decisions, never leak `sensitive` or paths."""
    d = {k: data.get(k) for k in TOP_FIELDS}
    d["version"] = d["version"] or 1
    d["lang"] = "en" if data.get("lang") == "en" else "zh"
    meta = dict(data.get("meta") or {})
    meta["roots"] = [re.split(r"[\\/]", r.rstrip("\\/"))[-1] for r in meta.get("roots") or []]
    d["meta"] = meta
    # a dated report ("since the last issue"): projects born before the window are carried into it.
    # Their date becomes the window's first day, so every template measures the window, not the
    # project's whole life; the one-line summary says they were continued. data.json keeps the real date.
    since = meta.get("since")
    carried_tag = "Continued · " if d["lang"] == "en" else "接着做 · "
    items = []
    for it in data.get("items") or []:
        sens = it.get("sensitive")
        decision = (share or {}).get(it.get("id"))
        if public and sens and decision is None:
            decision = "drop"
        if public and decision == "drop":
            continue
        row = {k: it.get(k) for k in ITEM_FIELDS}
        if public and isinstance(decision, dict):
            row["name"] = decision.get("name", row["name"])
            row["line"] = decision.get("line", row["line"])
        row["tags"] = row["tags"] or []
        if since and row["date"] and row["date"] < since:
            row["date"], row["carried"] = since, True
            if row["line"]:
                row["line"] = carried_tag + row["line"]
        items.append(row)
    d["items"] = items
    for k, v in (("categories", []), ("status_names", []), ("heat", {}), ("milestones", []), ("ruins", []), ("texts", {})):
        d[k] = d[k] if d[k] is not None else v
    if public:
        dropped = {it["name"] for it in data.get("items") or []} - {it["name"] for it in items}
        d["milestones"] = [m for m in d["milestones"] if not any(n and n in " ".join(map(str, m)) for n in dropped)]
    return d


def inline_json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def render_page(style_id, data, images=None, back=False):
    """images: share_images() when --images made the long screenshots; the page then gets a save button."""
    if not _DIRS:
        styles()
    src = (_DIRS.get(style_id, TPL / style_id) / "index.html").read_text(encoding="utf-8")
    css = (TPL / "_shared" / "vj.css").read_text(encoding="utf-8")
    js = (TPL / "_shared" / "vj.js").read_text(encoding="utf-8")
    img = f"window.__VJ_IMG__={inline_json(images)};" if images else ""
    runtime = f"<script>window.__VJ__={inline_json(data)};{img}</script>\n<script>\n{js}\n</script>"
    if "<!--VJ:RUNTIME-->" not in src:
        raise SystemExit(f"{style_id}: template is missing <!--VJ:RUNTIME-->")
    src = src.replace("<!--VJ:HEAD-->", f"<style>\n{css}\n</style>", 1)
    if back:       # part of a yearly page (scripts/year.py --styles): a way back to its last screen
        link = '<a id="vj-back" class="vj-back" href="index.html#styles">' + ("‹ The year" if data.get("lang") == "en" else "‹ 年度总结") + "</a>\n"
        k = src.rindex("</body>")
        src = src[:k] + link + src[k:]
    return src.replace("<!--VJ:RUNTIME-->", runtime, 1)


SHARE_SIZES = {"phone": (390, 2), "wide": (1200, 2)}   # CSS width and pixel ratio of the long screenshots


def share_images(style_meta, data):
    """Where --images puts a style's long screenshots, and the name a saved one gets (the page adds 手机/电脑)."""
    sid, en = style_meta["id"], data.get("lang") == "en"
    name = (style_meta.get("name") or {}).get("en" if en else "zh") or sid
    no = ((data.get("meta") or {}).get("issue") or {}).get("no")
    issue = (f"VIBE Journal No. {no}" if no else "VIBE Journal") if en else (f"VIBE 学报第 {no} 期" if no else "VIBE 学报")
    return {**{v: f"share/{sid}-{v}.png" for v in SHARE_SIZES}, "name": f"{issue} · {name}"}


KIND_ORDER = ["overview", "report", "visual"]
GL = {
    "zh": dict(title="选一种风格", overview="概述", report="报告", visual="可视化",
               overview_d="一到两屏，快速看完。文字多的几种适合项目少、或者只想要个简短版的时候。",
               report_d="长一些，分章节，图文并茂，适合项目多、想认真回顾的时候。",
               visual_d="以图为主，一眼看出全貌。",
               small="少", medium="中", large="多", fit="适合项目数", stageA="扫描前就能出", stageC="要扫描完",
               text="文字为主", art="画面可升级", tier=lambda n: f"你有 {n} 个项目，暗掉的是不太适合这个数量的。",
               note=lambda n: f"同一份数据，{n} 种报告。点进去看样子，回到对话里告诉我选哪种。",
               sample=lambda n: f"这是样稿，数据全是虚构的（{n} 个点子）。看中哪种，回到对话里说一声；用你自己的数据做出来会是同样的版式。",
               picked_title="这一期", picked=lambda n: f"同一份数据，做成了 {n} 种样子。点进去看。"),
    "en": dict(title="Pick a style", overview="Overviews", report="Reports", visual="Visuals",
               overview_d="One or two screens. The text-heavy ones suit few projects or a short version.",
               report_d="Longer, in chapters, charts and prose, for a proper look back.",
               visual_d="Picture first: the whole story at a glance.",
               small="few", medium="some", large="many", fit="suits", stageA="works before scanning", stageC="needs scanning",
               text="text-heavy", art="art can be upgraded", tier=lambda n: f"You have {n} projects; dimmed styles fit that number less well.",
               note=lambda n: f"The same data, {n} reports. Open one, then tell me which you want.",
               sample=lambda n: f"These are samples made from fictional data ({n} ideas). Tell me which you like; your own report will use the same layout.",
               picked_title="This issue", picked=lambda n: f"The same data, made into {n} reports. Open any of them."),
}


def gallery(metas, lang, data, fragment=False, thumbs="thumbs", picked=False):
    """Preview gallery grouped by kind; styles that don't fit the data's size are dimmed.
    picked: the cover of a finished report made in several styles (no dimming, no "pick one")."""
    g = GL["zh" if lang != "en" else "en"]
    items = data.get("items") or []
    n = len(items)
    dates = sorted(i["date"] for i in items)
    span = 0
    if len(dates) > 1:
        import datetime as _dt
        span = (_dt.date.fromisoformat((data.get("meta") or {}).get("to") or dates[-1]) - _dt.date.fromisoformat(dates[0])).days
    # same rule as VJ.agg.tier in templates/_shared/vj.js
    follow_up = bool(((data.get("meta") or {}).get("issue") or {}).get("prev"))
    tier = "small" if n < 10 or (span < 42 and not follow_up) else "medium" if n < 40 else "large"
    sample = bool((data.get("meta") or {}).get("sample"))
    sections = []
    for kind in KIND_ORDER:
        group = [m for m in metas if m.get("kind", "report") == kind]
        if not group:
            continue
        cards = []
        for m in group:
            name = (m.get("name") or {}).get(lang) or m["id"]
            desc = (m.get("desc") or {}).get(lang) or ""
            fit = m.get("fit") or ["small", "medium", "large"]
            chips = [f'<span class="c">{g["fit"]}：{"/".join(g[f] for f in fit)}</span>',
                     f'<span class="c">{g["stageA"] if m.get("stage") == "A" else g["stageC"]}</span>']
            if m.get("density") == "text":
                chips.append(f'<span class="c t">{g["text"]}</span>')
            if m.get("art") == "weak":
                chips.append(f'<span class="c a">{g["art"]}</span>')
            dim = "" if (sample or picked or tier in fit) else " dim"
            cards.append(f'<a class="card{dim}" href="{m["id"]}.html"><div class="thumb"><img src="{thumbs}/{m["id"]}.jpg" alt="" loading="lazy" onerror="this.remove()"></div>'
                         f'<div class="b"><b>{name}</b><span>{desc}</span><div class="chips">{"".join(chips)}</div></div></a>')
        sections.append(f'<h2>{g[kind]} <small>{len(group)}</small></h2><p class="gd">{g[kind + "_d"]}</p><div class="g">{"".join(cards)}</div>')
    css = """:root{--bg:#f3f4f2;--card:#fff;--ink:#15191e;--ink2:#545c66;--rule:#dfe2df;--accent:#2a78d6;--chip:#e8eef7;--warn:#a5530a;--warnbg:#fbeedd}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#101315;--card:#181c1f;--ink:#eef0f2;--ink2:#b4bac1;--rule:#2a2f34;--accent:#6da7ec;--chip:#1c2a3b;--warn:#f0b26a;--warnbg:#3a2a16;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#101315;--card:#181c1f;--ink:#eef0f2;--ink2:#b4bac1;--rule:#2a2f34;--accent:#6da7ec;--chip:#1c2a3b;--warn:#f0b26a;--warnbg:#3a2a16;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.7 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
.w{max-width:1100px;margin:0 auto;padding-inline:20px;padding-block:32px 64px}h1{margin:0 0 6px;font-size:clamp(24px,4vw,30px);text-wrap:balance}
.intro{color:var(--ink2);margin:0 0 6px;max-width:680px}h2{margin:34px 0 2px;font-size:21px}h2 small{color:var(--ink2);font-weight:400;font-size:14px}
.gd{color:var(--ink2);margin:0 0 14px;font-size:14px;max-width:680px}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:16px}
.card{display:grid;grid-template-rows:auto 1fr;text-decoration:none;color:inherit;background:var(--card);border:1px solid var(--rule);border-radius:8px;overflow:hidden}
.card:hover{border-color:var(--accent)}.card:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.card.dim{opacity:.5}.card.dim:hover{opacity:1}
.thumb{aspect-ratio:16/10;max-width:100%;background:var(--rule)}.thumb img{width:100%;height:100%;object-fit:cover;object-position:top;display:block}
.b{padding:11px 14px 13px;display:grid;gap:4px;align-content:start}.b span{color:var(--ink2);font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:4px}.c{font-size:11.5px;padding:0 7px;border-radius:3px;background:var(--chip);color:var(--ink2)}
.c.t{background:transparent;border:1px solid var(--rule)}.c.a{background:var(--warnbg);color:var(--warn)}"""
    title = g["picked_title"] if picked else g["title"]
    intro = f'<p class="intro">{g["picked"](len(metas))}</p>' if picked else         f'<p class="intro">{g["note"](len(metas))}</p><p class="intro">{g["sample"](n) if sample else g["tier"](n)}</p>'
    body = f'<div class="w"><h1>{title}</h1>{intro}{"".join(sections)}</div>'

    if fragment:
        return "<title>" + title + "</title>" + chr(10) + "<style>" + css + "</style>" + chr(10) + body
    return (f'<!doctype html><html lang="{"zh-CN" if lang != "en" else "en"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>{title}</title>'
            f"<style>{css}</style></head><body>{body}</body></html>")


PRINT_CSS = """<style>
@page { size: A4; margin: 14mm 0; }
@media print {
  html, body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .vj-hover-hint { display: none !important; }
  .vj-print-hint { display: inline !important; }
  figure, section, table tr, .vj-keep { break-inside: avoid; }
  h1, h2, h3 { break-after: avoid; }
  .vj-tip { display: none !important; }
}
.vj-print-hint { display: none; }
</style>"""


HIDE_SAVE = ".vj-save, .vj-back, .vj-shot { display: none !important; }"   # the save button stays out of every screenshot
WHOLE = "window.__VJ_SHOT__ = true;"   # VJ.shot: templates that page through content show all of it


def browser_jobs(out, ids, pdf, shots, images=False):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright not installed; skipping PDF/thumbnails/images (pip install playwright && playwright install chromium)", file=sys.stderr)
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        for sid in ids:
            page_path = out / f"{sid}.html"
            if shots:
                pg = b.new_page(viewport={"width": 1200, "height": 750}, color_scheme="light", reduced_motion="reduce")
                pg.goto(page_path.resolve().as_uri())
                pg.add_style_tag(content=HIDE_SAVE)
                pg.wait_for_timeout(1500)
                (out / "thumbs").mkdir(exist_ok=True)
                png = out / "thumbs" / f"{sid}.png"
                pg.screenshot(path=str(png))
                pg.close()
                try:
                    from PIL import Image
                    Image.open(png).convert("RGB").resize((640, 400)).save(out / "thumbs" / f"{sid}.jpg", quality=82)
                    png.unlink()
                except ImportError:
                    png.rename(out / "thumbs" / f"{sid}.jpg")
            if images:
                (out / "share").mkdir(exist_ok=True)
                for v, (w, ratio) in SHARE_SIZES.items():
                    pg = b.new_page(viewport={"width": w, "height": 800}, device_scale_factor=ratio,
                                    color_scheme="light", reduced_motion="reduce")
                    pg.add_init_script(WHOLE)
                    pg.goto(page_path.resolve().as_uri())
                    pg.add_style_tag(content=HIDE_SAVE)
                    pg.wait_for_timeout(1500)
                    pg.screenshot(path=str(out / "share" / f"{sid}-{v}.png"), full_page=True)
                    pg.close()
            if pdf:
                html = page_path.read_text(encoding="utf-8").replace("</head>", PRINT_CSS + "</head>", 1)
                tmp = out / f".{sid}.print.html"
                tmp.write_text(html, encoding="utf-8")
                pg = b.new_page(viewport={"width": 794, "height": 1123}, color_scheme="light", reduced_motion="reduce")
                pg.emulate_media(media="print", color_scheme="light")
                pg.add_init_script(WHOLE)
                pg.goto(tmp.resolve().as_uri())
                pg.wait_for_timeout(2500)
                pg.pdf(path=str(out / f"{sid}.pdf"), format="A4", print_background=True,
                       margin={"top": "14mm", "bottom": "14mm", "left": "0", "right": "0"})
                pg.close()
                tmp.unlink()
        b.close()
    if shots:
        contact_sheet(out, ids)


def contact_sheet(out, ids):
    """thumbs/_sheet.jpg: every style's thumbnail on one image, four across, so a preview can go in a chat
    without publishing all the pages."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    thumbs = [(sid, out / "thumbs" / f"{sid}.jpg") for sid in ids if (out / "thumbs" / f"{sid}.jpg").exists()]
    if not thumbs:
        return
    w, h, lab, cols = 320, 200, 22, min(4, len(thumbs))
    rows = -(-len(thumbs) // cols)
    sheet = Image.new("RGB", (cols * w + (cols + 1) * 8, rows * (h + lab) + (rows + 1) * 8), "white")
    draw = ImageDraw.Draw(sheet)
    for k, (sid, f) in enumerate(thumbs):
        x, y = 8 + (k % cols) * (w + 8), 8 + (k // cols) * (h + lab + 8)
        sheet.paste(Image.open(f).convert("RGB").resize((w, h)), (x, y))
        draw.text((x + 2, y + h + 5), sid, fill=(60, 60, 60))
    sheet.save(out / "thumbs" / "_sheet.jpg", quality=85)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--style", nargs="+", help="one or more style ids")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--texts")
    ap.add_argument("--share")
    ap.add_argument("--public", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "out"))
    sg = ap.add_mutually_exclusive_group()
    sg.add_argument("--short", action="store_true", help="force the short layout of text-heavy styles")
    sg.add_argument("--full", action="store_true", help="force the full layout of text-heavy styles")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--shots", action="store_true")
    ap.add_argument("--images", action="store_true")
    ap.add_argument("--back", action="store_true", help="the styles go behind a yearly page: add a link back, no index.html (scripts/year.py --styles writes it)")
    a = ap.parse_args()

    data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    if a.texts:
        data["texts"] = json.loads(Path(a.texts).read_text(encoding="utf-8"))
    share = json.loads(Path(a.share).read_text(encoding="utf-8")) if a.share else None
    data = clean(data, share, public=a.public or bool(share))
    if a.short or a.full:
        data["meta"]["short"] = bool(a.short)

    metas = styles()
    known = {m["id"] for m in metas}
    ids = sorted(known, key=lambda i: [m["id"] for m in metas].index(i)) if a.all else list(dict.fromkeys(a.style))
    for sid in ids:
        if sid not in known:
            raise SystemExit(f"unknown style {sid!r}; available: {', '.join(sorted(known))}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    by_id = {m["id"]: m for m in metas}
    for sid in ids:
        images = share_images(by_id[sid], data) if a.images else None
        (out / f"{sid}.html").write_text(render_page(sid, data, images, a.back), encoding="utf-8")
    several = a.all or len(ids) > 1
    if several and not a.back:
        chosen = [m for m in metas if m["id"] in ids]
        (out / "index.html").write_text(gallery(chosen, data["lang"], data, picked=not a.all), encoding="utf-8")
    browser_jobs(out, ids, a.pdf, a.shots or several or a.back, a.images)
    print("wrote", ", ".join(str(out / f"{s}.html") for s in ids))


if __name__ == "__main__":
    main()
