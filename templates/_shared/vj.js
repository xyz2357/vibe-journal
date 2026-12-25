/* vibe-journal shared runtime. render.py inlines this file into every template.
 * Reads window.__VJ__ (see references/schema.md) and exposes window.VJ:
 *   VJ.data, VJ.lang, VJ.items          raw data
 *   VJ.agg                              derived numbers (computed once)
 *   VJ.short                            text-heavy styles use their short layout (see below)
 *   VJ.shot                             the page is being captured whole (render.py --images / --pdf): no paging, everything at once
 *   VJ.gates                            which sections have enough data to show
 *   VJ.i18n(dict) -> t(key, vars)       per-template strings, dict = {zh:{...}, en:{...}}
 *   VJ.text(slot, fallback)             model-written prose with a data-driven fallback
 *   VJ.P, VJ.ymd, VJ.fmtDate, VJ.fmtMonth, VJ.num   date and number helpers
 *   VJ.tip.bind(el, html), VJ.tip.show(e, html), VJ.tip.hide()
 *   VJ.svg(box, w, h), VJ.el(tag, attrs, parent), VJ.tx(parent, x, y, s, cls, attrs), VJ.esc(s)
 */
(function () {
  "use strict";
  const D = window.__VJ__ || { lang: "zh", meta: {}, items: [], categories: [], status_names: [], heat: {}, milestones: [], ruins: [], texts: {} };
  const lang = D.lang === "en" ? "en" : "zh";
  const DAY = 864e5;

  /* ---------- dates and numbers ---------- */
  const P = s => { const [y, m, d] = String(s).split("-").map(Number); return new Date(y, (m || 1) - 1, d || 1); };
  const ymd = t => `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
  const MON_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const WD = { zh: ["一", "二", "三", "四", "五", "六", "日"], en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] };
  function fmtDate(s, style) {
    const t = typeof s === "string" ? P(s) : s;
    const y = t.getFullYear(), m = t.getMonth() + 1, d = t.getDate();
    if (style === "short") return lang === "zh" ? `${m}月${d}日` : `${MON_EN[m - 1]} ${d}`;
    if (style === "dot") return `${y}.${String(m).padStart(2, "0")}.${String(d).padStart(2, "0")}`;
    return lang === "zh" ? `${y} 年 ${m} 月 ${d} 日` : `${MON_EN[m - 1]} ${d}, ${y}`;
  }
  function fmtMonth(ym, style) {
    const [y, m] = ym.split("-").map(Number);
    if (style === "short") return lang === "zh" ? `${m}月` : MON_EN[m - 1];
    return lang === "zh" ? `${y} 年 ${m} 月` : `${MON_EN[m - 1]} ${y}`;
  }
  const num = n => (n == null ? "—" : Number(n).toLocaleString("en-US"));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- i18n ---------- */
  function i18n(dict) {
    const table = (dict && (dict[lang] || dict.zh)) || {};
    return (key, vars) => {
      let s = table[key];
      if (s == null) s = (dict.zh && dict.zh[key]) || key;
      if (typeof s === "function") return s(vars == null ? {} : vars);
      return String(s).replace(/\{(\w+)\}/g, (_, k) => (vars && vars[k] != null ? vars[k] : `{${k}}`));
    };
  }
  const text = (slot, fallback) => {
    const v = D.texts && D.texts[slot];
    return v == null || v === "" || (Array.isArray(v) && !v.length) ? fallback : v;
  };

  /* ---------- aggregates ---------- */
  const items = (D.items || []).slice().sort((a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id));
  const agg = (() => {
    const n = items.length;
    const first = n ? items[0].date : (D.meta && D.meta.to) || ymd(new Date());
    const to = (D.meta && D.meta.to) || (n ? items.reduce((m, i) => (i.last > m ? i.last : m), items[n - 1].date) : first);
    const spanDays = Math.max(1, Math.round((P(to) - P(first)) / DAY));

    const monthly = [];
    if (n) {
      let d = new Date(P(first).getFullYear(), P(first).getMonth(), 1);
      const end = P(to);
      while (d <= end) {
        const ym = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
        monthly.push({ ym, items: items.filter(i => i.date.startsWith(ym)) });
        d = new Date(d.getFullYear(), d.getMonth() + 1, 1);
      }
      monthly.forEach(m => (m.n = m.items.length));
    }
    const peakMonth = monthly.reduce((b, m) => (!b || m.n > b.n ? m : b), null);

    // births per day; projects carried into a dated report (item.carried) were not born on its first day
    const byDay = {};
    items.filter(i => !i.carried).forEach(i => (byDay[i.date] = byDay[i.date] || []).push(i));
    const topDay = Object.entries(byDay).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]))[0];

    const catIds = (D.categories || []).map(c => c.id);
    const cats = (D.categories || []).map(c => ({ id: c.id, name: c.name, items: items.filter(i => i.cat === c.id) }));
    cats.forEach(c => (c.n = c.items.length));
    const classified = items.some(i => i.cat != null && catIds.includes(i.cat));

    const hasStatus = items.some(i => i.st != null);
    const status = [0, 0, 0, 0];
    items.forEach(i => { if (i.st != null) status[i.st]++; });

    const famMap = {};
    items.forEach(i => { if (i.fam) (famMap[i.fam] = famMap[i.fam] || []).push(i); });
    const fams = Object.entries(famMap)
      .map(([name, its]) => ({ name, items: its }))
      .filter(f => f.items.length >= 2)
      .sort((a, b) => a.items[0].date.localeCompare(b.items[0].date) || b.items.length - a.items.length);
    const inFam = fams.reduce((s, f) => s + f.items.length, 0);
    const famNames = new Set(fams.map(f => f.name));

    // sequel rate over four equal time slices
    const sequel = [];
    if (n && fams.length) {
      const t0 = +P(first), t1 = +P(to) + DAY, w = (t1 - t0) / 4, seen = new Set();
      for (let k = 0; k < 4; k++) sequel.push({ from: ymd(new Date(t0 + k * w)), to: ymd(new Date(t0 + (k + 1) * w - DAY)), n: 0, seq: 0 });
      items.forEach(i => {
        const k = Math.min(3, Math.floor((+P(i.date) - t0) / w));
        sequel[k].n++;
        if (i.fam && famNames.has(i.fam)) { if (seen.has(i.fam)) sequel[k].seq++; seen.add(i.fam); }
      });
      sequel.forEach(s => (s.rate = s.n ? s.seq / s.n : null));
    }

    const motifMap = {};
    items.forEach(i => (i.tags || []).forEach(t => (motifMap[t] = motifMap[t] || []).push(i)));
    const motifs = Object.entries(motifMap).map(([tag, its]) => ({ tag, items: its, n: its.length }))
      .sort((a, b) => b.n - a.n || a.tag.localeCompare(b.tag));

    const commits = items.reduce((s, i) => s + (i.commits || 0), 0);
    const prompts = items.reduce((s, i) => s + (i.prompts || 0), 0);
    const topCommit = items.reduce((b, i) => (!b || (i.commits || 0) > (b.commits || 0) ? i : b), null);
    const noGit = items.filter(i => !i.commits).length;
    const named = items.filter(i => i.has_title).length;
    const scanned = items.filter(i => i.line).length;

    // activity heat: prefer git commits when there are enough, else prompt timestamps
    const sum = g => (g ? g.reduce((s, r) => s + r.reduce((a, b) => a + b, 0), 0) : 0);
    const hc = D.heat && D.heat.commits, hp = D.heat && D.heat.prompts;
    let heat = null;
    const pick = sum(hc) >= 100 ? ["commits", hc] : sum(hp) >= 50 ? ["prompts", hp] : sum(hc) > 0 ? ["commits", hc] : sum(hp) > 0 ? ["prompts", hp] : null;
    if (pick) {
      const [source, grid] = pick;
      const byHour = Array.from({ length: 24 }, (_, h) => grid.reduce((s, r) => s + r[h], 0));
      const byWeekday = grid.map(r => r.reduce((a, b) => a + b, 0));
      const total = byHour.reduce((a, b) => a + b, 0);
      const argmax = a => a.indexOf(Math.max(...a)), argmin = a => a.indexOf(Math.min(...a));
      const night = byHour.slice(0, 5);
      // a window shorter than a week leaves some weekdays out: those can't be the quietest day
      const seen = new Set(), start = P((D.meta && (D.meta.since || D.meta.from)) || first);
      for (let d = start; d <= P(to) && seen.size < 7; d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1)) seen.add((d.getDay() + 6) % 7);
      const inWindow = seen.size ? [...seen] : [0, 1, 2, 3, 4, 5, 6];
      const quietWeekday = inWindow.length < 2 ? null : inWindow.reduce((b, w) => (byWeekday[w] < byWeekday[b] || (byWeekday[w] === byWeekday[b] && w < b) ? w : b));
      heat = {
        source, grid, byHour, byWeekday, total,
        max: Math.max(...grid.flat()),
        peakHour: argmax(byHour), quietHour: argmin(byHour),
        peakWeekday: argmax(byWeekday), quietWeekday,                   // null when the window covers a single weekday
        lateNight: night.reduce((a, b) => a + b, 0),          // 0:00-4:59
        lateNightPeakHour: argmax(night), lateNightPeak: Math.max(...night),
      };
    }

    // exponential fit of the cumulative count
    let fit = null;
    if (n >= 20 && spanDays >= 90) {
      const t0 = +P(first), xs = [], ys = [];
      items.forEach((it, k) => { if (k + 1 >= 3) { xs.push((+P(it.date) - t0) / DAY); ys.push(Math.log(k + 1)); } });
      const mx = xs.reduce((a, b) => a + b, 0) / xs.length, my = ys.reduce((a, b) => a + b, 0) / ys.length;
      const sxx = xs.reduce((s, x) => s + (x - mx) ** 2, 0);
      if (sxx > 0) {
        const b = xs.reduce((s, x, k) => s + (x - mx) * (ys[k] - my), 0) / sxx, a = my - b * mx;
        const ssr = ys.reduce((s, y, k) => s + (y - (a + b * xs[k])) ** 2, 0), sst = ys.reduce((s, y) => s + (y - my) ** 2, 0);
        const r2 = sst ? 1 - ssr / sst : 0;
        if (b > 0 && r2 >= 0.85) {
          const target = n < 100 ? 100 : n < 1000 ? 1000 : 10000;
          const tt = (Math.log(target) - a) / b;
          fit = { a, b, r2, doubling: Math.LN2 / b, t0: first, target, targetDate: ymd(new Date(t0 + tt * DAY)) };
        }
      }
    }

    // a short span reads as a newcomer's first steps, except in a follow-up issue (meta.issue.prev):
    // there the window is short by design and the size of the work decides. Same rule in render.py gallery().
    const followUp = !!(D.meta && D.meta.issue && D.meta.issue.prev);
    const tier = n < 10 || (spanDays < 42 && !followUp) ? "small" : n < 40 ? "medium" : "large";
    const stage = classified ? "C" : scanned ? "B" : "A";
    return {
      n, first, to, spanDays, monthly, peakMonth, byDay,
      topDay: topDay ? { date: topDay[0], items: topDay[1], n: topDay[1].length } : null,
      cats, classified, hasStatus, status, fams, inFam, sequel, motifs,
      commits, prompts, topCommit, noGit, named, scanned, heat, fit, tier, stage,
      ruins: D.ruins || [], milestones: D.milestones || [],
    };
  })();

  const gates = {
    timeline: agg.n >= 1,
    monthly: agg.monthly.length >= 3,
    fit: !!agg.fit,
    families: agg.fams.length >= 3,
    sequel: agg.fams.length >= 3 && agg.n >= 20,
    categories: agg.classified,
    status: agg.hasStatus,
    motifs: agg.motifs.length >= 3,
    heat: !!agg.heat && agg.heat.total >= 30,
    milestones: agg.milestones.length >= 3,
    ruins: agg.ruins.length > 0,
  };

  /* ---------- svg helpers ---------- */
  const NS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function tx(parent, x, y, s, cls, attrs) {
    const t = el("text", Object.assign({ x, y }, cls ? { class: cls } : {}, attrs || {}), parent);
    t.textContent = s;
    return t;
  }
  function svg(box, w, h) {
    box.innerHTML = "";
    return el("svg", { viewBox: `0 0 ${w} ${h}`, width: w, height: h, role: "img" }, box);
  }

  /* ---------- tooltip ---------- */
  let tipEl = null;
  function tipNode() {
    if (!tipEl) {
      tipEl = document.createElement("div");
      tipEl.className = "vj-tip";
      tipEl.hidden = true;
      tipEl.setAttribute("role", "tooltip");
      document.body.appendChild(tipEl);
      addEventListener("scroll", hide, { passive: true });
    }
    return tipEl;
  }
  function move(e) {
    const t = tipNode(), pad = 14, r = t.getBoundingClientRect();
    let x = e.clientX + pad, y = e.clientY + pad;
    if (x + r.width > innerWidth - 8) x = e.clientX - r.width - pad;
    if (y + r.height > innerHeight - 8) y = e.clientY - r.height - pad;
    t.style.left = Math.max(8, x) + "px";
    t.style.top = Math.max(8, y) + "px";
  }
  function show(e, html) { const t = tipNode(); t.innerHTML = html; t.hidden = false; move(e); }
  function hide() { if (tipEl) tipEl.hidden = true; }
  function bind(node, html) {
    node.addEventListener("pointerenter", e => show(e, typeof html === "function" ? html() : html));
    node.addEventListener("pointermove", move);
    node.addEventListener("pointerleave", hide);
  }

  /* ---------- save as image ----------
   * render.py --images screenshots the whole page at phone and desktop width and sets window.__VJ_IMG__ =
   * {phone, wide, name}. Screenshots rather than capturing in the page: html2canvas-style capture loses vertical
   * text, gradient-clipped text and masks, and inside an artifact it can't fetch the web fonts to embed.
   * The button saves the image matching the view through the artifact viewer's downloads capability; a saved
   * file, or a page the viewer doesn't serve, shows the image instead, to long-press or right-click. */
  const IMG = window.__VJ_IMG__;
  if (IMG) {
    const L = lang === "zh"
      ? { btn: "存图", busy: "准备中…", done: "已保存", phone: "手机", wide: "电脑", close: "关闭", touch: "长按图片保存。", mouse: "右键图片，选「图片另存为」。" }
      : { btn: "Save image", busy: "Preparing…", done: "Saved", phone: "phone", wide: "desktop", close: "Close", touch: "Long-press the image to save it.", mouse: "Right-click the image and choose Save image as." };
    const C = window.claude;
    const viewer = C && typeof C.use === "function" ? C.use("downloads").catch(() => null) : Promise.resolve(null);
    let shot = null;
    const closeShot = () => { if (shot && !shot.hidden) { shot.hidden = true; document.documentElement.style.overflow = ""; } };
    const showShot = url => {
      if (!shot) {
        shot = document.createElement("div");
        shot.className = "vj-shot";
        shot.id = "vj-shot";
        shot.setAttribute("role", "dialog");
        shot.innerHTML = `<div class="vj-shot-bar"><p>${matchMedia("(pointer: coarse)").matches ? L.touch : L.mouse}</p><button type="button">${L.close}</button></div><div class="vj-shot-sc"><img alt=""></div>`;
        shot.querySelector("button").addEventListener("click", closeShot);
        addEventListener("keydown", e => { if (e.key === "Escape") closeShot(); });
        document.body.appendChild(shot);
      }
      shot.querySelector("img").src = url;
      shot.hidden = false;
      document.documentElement.style.overflow = "hidden";
      shot.querySelector("button").focus();
    };
    async function save(btn, label) {
      const which = innerWidth < 700 ? "phone" : "wide", url = IMG[which];
      btn.disabled = true;
      label.textContent = L.busy;
      try {
        const dl = await Promise.race([viewer, new Promise(r => setTimeout(r, 3000, null))]);
        if (dl) {
          try {
            const res = await fetch(url);
            if (!res.ok) throw new Error(res.status);
            await dl.save({ filename: `${IMG.name} · ${L[which]}.png`, data: await res.blob() });
            label.textContent = L.done;
            setTimeout(() => { label.textContent = L.btn; }, 2000);
            return;
          } catch (e) {
            if (e && (e.code === "declined" || e.code === "rate_limited")) return;   // the viewer said no: leave it
          }
        }
        showShot(url);
      } finally {
        btn.disabled = false;
        if (label.textContent === L.busy) label.textContent = L.btn;
      }
    }
    const mount = () => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vj-save";
      btn.id = "vj-save";
      btn.innerHTML = `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M2.5 11v2.5h11V11"/></svg><span>${L.btn}</span>`;
      btn.addEventListener("click", () => save(btn, btn.querySelector("span")));
      document.body.appendChild(btn);
    };
    if (document.body) mount(); else addEventListener("DOMContentLoaded", mount);
  }

  // short layout for text-heavy styles: on by default unless the data is already small;
  // meta.short = true / false (render.py --short / --full) forces it
  const short = D.meta && D.meta.short != null ? !!D.meta.short : agg.tier !== "small";

  window.VJ = {
    data: D, lang, items, agg, gates, short, shot: !!window.__VJ_SHOT__, DAY, WD: WD[lang],
    P, ymd, fmtDate, fmtMonth, num, esc, i18n, text,
    el, tx, svg,
    tip: { bind, show, hide, move },
  };
})();
