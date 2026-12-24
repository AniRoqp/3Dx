# Team workflow — for film-level detail

One agent working alone tops out at the *structure-correct, medium detail* rung: it runs out of attention
long before a 200-part object is detailed, and it grades its own work kindly. For anything the user calls
"as detailed as possible", "like the reference render", or any object above ~100 parts, run the job as a
small team. The separation of roles below is adapted from the public `cth9191/blender-to-web` skills
(MIT), re-expressed for this toolchain: `brief.json` is the file of numbers, `tdx` is the arithmetic.

Use the Agent tool for every role except the lead. If the user has not opted into multi-agent work, say
what the team run would buy and roughly how long it takes, and ask.

## Roles

| Role | Does | Never does |
|---|---|---|
| **Lead** (you) | writes `brief.json`, `SCORE.md`, section list and envelopes; assembles; runs `tdx`; talks to the user | model a section; judge the result |
| **Brief inspector** (fresh agent) | checks the brief by arithmetic *before any building*: do the envelopes tile the overall size, do sections clash, can every stated dimension exist, do moving parts fit at their extremes | see any model |
| **Section builder** (one per section, started together) | owns exactly one file `sections/NN_name.mjs`, builds inside its envelope, previews with `tdx render --only`, reports facts (part count, triangle count, what it could not do) | touch another section; change the brief |
| **Build inspector** (fresh agent) | reads `report.json` and the sheets; lists every open interface, part outside its envelope, joint without hardware | fix anything |
| **Blind judges** (two fresh agents per round) | get only `blind_sheet.png` and the rubric; say which image looks like the professional's and list the three most damaging flaws of the weaker one | know which image is ours, see earlier verdicts |

A checking agent is always fresh: never tell it what a previous checker said, never show it the key.

## Files the lead writes before the first build

- `brief.json` — as always, plus one `envelope` constraint per section:
  `{ "type": "envelope", "part": "turbo_*", "min": [-0.42, 0.52, -0.30], "max": [-0.15, 0.80, 0.36] }`
  and an `interfaces` note per pair of neighbouring sections (the shared plane, bolt circle, port positions)
  so builders meet at agreed coordinates.
- `sections/` — one module per section exporting `build(ctx)`; `model.mjs` only imports and adds them.
- `SCORE.md` — the rubric and **the pass rule, written before round 1 and not edited afterwards**, e.g.
  *"both judges pick ours or cannot tell, or both score ≥ 7 overall with no criterion under 6"*.
  Criteria: silhouette, proportion, part density, joint credibility, surface finish, lighting.
- `BUILD-LOG.md` — one line per round: what changed, tdx summary, judges' verdicts.

## Rounds

1. Brief inspector → fix the brief → (second inspector if the fixes were large).
2. Builders in parallel. Each gets: its envelope, its interfaces, the authoring rules, three fix rounds.
3. Lead assembles; `tdx verify` must pass (envelopes, contacts, clearances, hardware audit).
4. Build inspector; its findings become builder briefs.
5. Blender stage with `--realism`; `tdx blind --a refs/view.png --b final/renders/blender_view.png --out review/round1`.
6. Two judges. Pass → hand over. Fail → each judge's three flaws become the next round's briefs.
7. **Two rounds with no score movement: change the approach, not the bar** (different construction
   method, more sections, native Blender modelling for that section) and tell the user.

## Hand-over note (always)

What passed and with what numbers; what did not; known flaws; what only the user can judge (style, taste,
motion); which rung of the detail ladder each section reached; time spent.

## What this toolchain still does not do at that level

Per-section native Blender modelling with modifier stacks, texture baking and web LOD export, render farms,
animation. A reference-grade hero asset (millions of triangles, baked procedural materials) is a
multi-hour team run; say so up front instead of promising it from a single pass.
