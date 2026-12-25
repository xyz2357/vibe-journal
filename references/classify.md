# Classification rules (main model)

Input: data.json (stage A + scanner lines), scan.jsonl (status/tags/sensitive/highlight advice),
optionally process stories and first prompts. Output: classify.json for `scripts/apply.py`.
Do not ask the user to confirm any of this; they can correct it after seeing the report.

## Categories (at most 5)

The timeline draws one row per category, so 5 is the hard limit. Default set:
game 游戏 / Games · tool 工具 / Tools · lab AI 实验 / AI experiments · visual 3D 与视觉 / 3D & visuals · words 文字 / Writing.
Change them when the user's work clearly splits otherwise (e.g. a data scientist: analysis, dashboards,
models, tools, writing). Category names are in the report language. Every item gets exactly one.

## Status (0–3)

0 idea: only a design doc or notes · 1 prototype: runs partly · 2 usable/playable · 3 shipped: has a public
or private URL (github.io, Netlify, Vercel, an artifact link, a store page). Start from the scanner's guess;
fix it if the line contradicts it. When the files and the user's own words disagree, the user wins: an almost empty
folder that "the café used for a week" was usable. This is a rough estimate and the report says so.

## Families

A family is a set of projects about the same thing, or where one clearly grew out of an earlier one
(a v2, a rewrite in another engine, a spin-off, a series in the same theme). Rules:
- at least 2 members; 8–16 families reads best for 50+ projects, 2–5 for small data. Below 3 families most styles leave their family section out, along with the texts written for it
  (journal `stories`, for one); the yearly page needs 2;
- name it after the shared thing in the report language ("Roguelites", "贴纸宇宙", "AI helpers");
- a project belongs to at most one family; when torn, choose the family it grew from;
- don't force it: most projects can stay without a family. 50–70% coverage is typical for prolific users.

## Motifs (tags)

1–3 short recurring themes per project (roguelite, history, music, 3D, cats, AI agents...). Reuse the
same word for the same idea across projects so counts add up. Category names are not motifs.

## Names

`has_title: false` means the name is just a folder name ("New folder (3)", "test2"). Give those a short
readable name from the scanner line. Leave real titles alone, except obvious junk (a heading like
"How to install"). Never put folder names of excluded projects anywhere.

## Sensitive

Flag adult content, work/client projects, and anything about personal finances, health or a named private
person. The flag is never written on a page. A flagged project gets no cover on the yearly page, and its name, quotes
and cover are left out of a shared version unless the user decides otherwise.

## Milestones ("firsts")

6–14 entries: the first time the user made each kind of thing (first game, first 3D piece, first project
with several AI agents, first deployed site, first time a family started, the busiest day...). Each is
[date, short title, one-line note naming the project]. Only use dates that exist in data.json.

## classify.json

```json
{
  "categories": [{"id": "game", "name": "游戏"}],
  "items": {"p001": {"name": "...", "cat": "game", "st": 2, "fam": "Roguelites", "tags": ["roguelite"], "sensitive": null}},
  "milestones": [["2026-01-04", "第一个肉鸽", "背包肉鸽"]]
}
```
