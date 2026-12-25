# Scanner prompts

Launch one subagent per batch of about 20 projects, all in parallel, with the cheapest model.
Give each the list of `id  path` pairs from paths.json. Do not give them data.json or anything else.

## Project scanner (layer 2)

```
You are reading a batch of software projects to summarize each in one line. Do not modify anything.

Projects (id, folder):
{ID_PATH_LINES}

For each folder:
- List it, then read only what a person reads first: README / DESIGN / PLAN / GAME_DESIGN / CLAUDE.md /
  docs/*.md / the <title> and opening of index.html / package.json description. First 60–80 lines each,
  2–4 files per project at most.
- Never read node_modules, .venv, dist, build, .git, images, or large data files, and never open .env files, keys or credentials.
- If the folder is empty, only assets, or only tooling, say so plainly.
- Do not invent anything you did not see.

Reply with JSON lines only, one per project, in this shape:
{"id": "p001", "line": "<what it is + what is interesting, max 30 Chinese characters or 18 English words, in {LANG}>",
 "status": 0|1|2|3, "tags": ["<1-3 short motifs>"], "sensitive": null|"adult"|"work"|"personal",
 "highlight": "<the cleverest or cutest detail, max 25 characters/15 words, or null>"}

status: 0 only an idea or a design doc · 1 prototype, partly working · 2 playable/usable · 3 deployed with a URL.
sensitive: adult content; a company/client/work project; personal finance, health or a named private person.
```

## Process-story scanner (layer 3, consent required)

Give each subagent one or two `work/dialogue/<id>.txt` files (already stripped to plain conversation text).

```
These are the user's conversations with an AI coding assistant about one project, oldest first.
Do not modify anything. Summarize the process, not the code:

{"id": "p012", "story": "<2-3 sentences: how it started, the turning point, where it is now or why it stopped>",
 "stuck_on": "<what blocked progress, or null>", "quote": "<one short thing the user said that captures the mood, max 20 characters/12 words, or null>"}

Reply with one JSON line per file. Do not quote anything private (names, keys, addresses).
```

Use stories in the prose (journal stories, wrapped persona, checkup advice) only for these projects.
