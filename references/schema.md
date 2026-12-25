# vibe-journal data contract

Every template reads one object, injected by `scripts/render.py` as `window.__VJ__`.
Templates never fetch anything and never see file paths.

The same contract covers all three pipeline stages, so a template can render a
preview with only script data (stage A) and fill in later:

| stage | what exists | who produces it |
|---|---|---|
| A | names, dates, counts, activity heat | `scripts/collect.py` (no model) |
| B | + one-line summaries for some items | Haiku scanners, batch by batch |
| C | + category, status, family, tags, sensitivity | main model (classification) |

## Top level

```jsonc
{
  "version": 1,
  "lang": "zh",                 // "zh" | "en": report language, follows the user's language
  "meta": {
    "subject": "你",             // how the report addresses the user ("你" / "you", or a nickname)
    "from": "2025-08-05",        // first project date in scope
    "to": "2026-10-03",          // report date (end of range)
    "since": null,                // first day of a dated report ("since the last issue"); null for all time.
                                  // render.py then carries older projects into the window (see item.carried)
    "roots": ["vibe-coding"],    // where projects live; basenames only, never full paths
    "issue": null,                // a numbered issue: {"no": 2, "prev": 1} (set by scripts/issues.py start); null for a one-off report
    "short": null                 // text-heavy styles: true = short layout, false = full, null = short unless data is small
  },
  "categories": [                // at most 5, in display order; empty array before stage C
    {"id": "game", "name": "游戏"}
  ],
  "status_names": ["想法", "原型", "能玩能用", "已上线"],   // 4 levels, index = item.st
  "items": [ /* see below, sorted by date then id */ ],
  "heat": {
    "commits": [[0, 0 /* x24 */] /* x7, Monday first */],  // user's own git commits, or null
    "prompts": [[...]]                                       // history.jsonl prompt timestamps, or null
  },
  "milestones": [["2025-08-05", "第一次让 AI 干活", "Telegram 遥控画图"]],  // model-written, may be []
  "ruins": ["osu", "pixelWorld"],   // project names that only survive in session records
  "texts": {}                       // model-written prose for the chosen style, keyed by slot; may be {}
}
```

## Item

```jsonc
{
  "id": "p001",            // stable, by birth order; never a folder name
  "name": "星图",           // README H1 / <title> / package.json description; falls back to folder name
  "has_title": true,        // false when name is just the folder name
  "date": "2026-09-30",     // birth date (first own commit / first session / folder birthtime / earliest sane mtime)
  "last": "2026-10-03",     // last activity
  "commits": 83,            // user's own commits; 0 when no git
  "files": 163,
  "prompts": 41,            // prompts typed in this project (history.jsonl), 0 if unknown
  "sessions": 6,            // Claude Code sessions still on disk, 0 if unknown
  "where": "vibe-coding",   // basename of the root it lives under
  // stage B
  "line": "历史年份游戏，线装书 + 朱印计分",   // null until scanned
  // stage C
  "cat": "game",            // category id, null before stage C
  "st": 3,                  // 0..3 index into status_names, null before stage C
  "fam": "历史",             // family name or null
  "tags": ["历史", "中文"],  // motifs, [] before stage C
  "sensitive": null,        // "adult" | "work" | "personal" | null; never shown, used by render --share
  // added by render.py, never stored in data.json
  "carried": true           // only when meta.since is set and the project was born before it: date was moved
                            // to meta.since and line starts with 接着做 · / Continued ·
}
```

Rules:
- Numbers in prose come from this object. Templates compute aggregates with `VJ.agg`;
  model-written `texts` must not contain numbers that are not derivable from it.
- `null` means "not known yet". Templates must render a placeholder for it
  (for example 鉴定中 / scanning), never crash and never invent a value.
- `render.py --share` drops or renames sensitive items before injection and strips
  `sensitive` itself, so a shared page cannot leak it through the page source.

## Text slots

`texts` holds the few paragraphs a model writes for the chosen style. Each template
documents its slots at the top of its file and ships a data-driven default for every
slot, so previews work with `texts = {}`. Common slots:

| slot | used by | meaning |
|---|---|---|
| `abstract` | journal | 摘要 / abstract paragraph |
| `stories` | journal, archaeology | array of `{title, path, body}` lineage stories |
| `conclusion` | journal | array of conclusion bullets |
| `persona` | wrapped | `{name, why}` year-end persona |
| `advice` | checkup | array of doctor's advice lines |
| `chairman` | annual-report | chairman's letter paragraphs |
