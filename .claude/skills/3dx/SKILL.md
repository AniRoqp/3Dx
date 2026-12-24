---
name: 3dx
description: >-
  Build accurate, detailed 3D models from a written brief and/or reference images, with machine-verified
  review rounds. Authors the model in Three.js, verifies it with the bundled Rust engine `tdx` (multi-view
  renders, depth, silhouette match against the reference image, dimensions, thickness, contact, support
  and stability checks), then moves it into Blender (.blend, bevels/subdivision, Cycles renders) with a
  parity check. Use whenever the user asks to create, model, sculpt, fix or refine a 3D object, asset,
  product, prop or scene, to turn an image/sketch/brief into 3D, to export to Blender / GLB, or says
  "ทำ 3D", "ปั้นโมเดล", "โมเดล 3 มิติ", "ทำโมเดลตามรูป", "ย้ายลง Blender". Not for 2D charts or UI.
---

# 3Dx — brief-faithful 3D modelling with verification

You cannot see in 3D and your first guess at proportions is usually wrong. This skill replaces
guessing with a closed loop: **write the brief down as numbers → build → measure → fix → repeat**,
and only then show the user. One GLB file is the single source of truth that flows
Three.js → `tdx` (Rust) → Blender, so nothing drifts between stages.

```
brief + images ─► brief.json ─► model.mjs ─► model.glb ─► tdx verify ─► report + sheets
   (Round 0)      (numbers)     (Three.js)    (export)        │ fail: fix model, loop
                                                              ▼ pass
                               user review ◄─ viewer.html ◄─ Blender stage (+ tdx diff parity)
```

## Tools (all under this skill's `scripts/`)

| Command | Purpose |
|---|---|
| `node scripts/export_glb.mjs model.mjs out.glb [--params '{…}']` | Run the Three.js model headlessly (no browser/GPU) and export GLB. Refuses unnamed/duplicate/NaN meshes. |
| `scripts/tdx verify out.glb --spec brief.json --out DIR` | **The gate.** Physical checks + brief constraints + renders + every reference comparison. Exit 0 = pass, 2 = fail. Writes `DIR/report.json`, `sheet_{lit,depth,parts,normal}.png`, `compare_N.png`. |
| `scripts/tdx inspect out.glb` | Measured table: each part's size/position/thickness, contacts, centre of mass. Use it instead of mental arithmetic. |
| `scripts/tdx compare out.glb --ref img --fit --out DIR` | One reference image; `--fit` finds the camera angle. |
| `scripts/tdx render out.glb --out DIR [--az A --el E] [--hide 'tire,rim_*'] [--only 'spring,damper_*']` | Extra views. `--hide`/`--only` take name globs and auto-zoom on what is left — the way to look **inside** an assembly. |
| `scripts/tdx mask sheet.jpg --out refs/front --crop x,y,w,h [--rotate 270]` | Cut one view out of a reference sheet/photo and build its mask (graded backgrounds, grid lines, floor shadows). **Read the `_check.png` it writes.** |
| `scripts/tdx diff a.glb b.glb` | Parity between Three.js export and Blender re-export. |
| `scripts/tdx blind --a ref.png --b render.png --out DIR` | A/B sheet in secret order for blind judges; `key.json` holds the answer (never show it to a judge). |
| `blender -b -P scripts/blender_stage.py -- out.glb --blend x.blend --glb x_blender.glb --render DIR [--realism]` | Blender stage (or `python3 scripts/blender_stage.py …` with `pip install bpy`). `--realism`: rounded-edge shader, cast/rubber/carbon/braid/brushed finishes by material name, floor, studio lights — shading only, geometry untouched. |
| `node scripts/make_viewer.mjs out.glb viewer.html` | Single-file orbit viewer for the user. |
| `scripts/selftest.sh` | Proves the toolchain works on this machine. Run it once if anything misbehaves. |

`tdx` builds itself on first use (needs `cargo`); `export_glb.mjs` installs three.js on first use (needs `node`/`npm`).
The engine takes ~0.1 s per verify, so run it after **every** edit — never batch up unverified changes.

Conventions everywhere: **metres, +Y up, +Z front, +X = viewer's right in the front view.** Ground is y = 0.
Camera angles: `az` 0 = front, 90 = right side, 180 = back; `el` = degrees above horizon.

References — read when you reach that step:
- `references/brief-spec.md` — full `brief.json` schema, every constraint type, how to turn prose/images into numbers
- `references/authoring.md` — Three.js modelling recipes (lathe, extrude, tube, CSG, bevel hints), detail and naming rules
- `references/engine.md` — what each `tdx` number means, how to read the sheets, known limits
- `references/blender.md` — Blender stage options, finishing hints, `--realism` studio mode, parity rules
- `references/team-workflow.md` — **team runs for film-level detail**: lead / section builders / fresh inspectors / blind judges, `SCORE.md` pass rule, section envelopes
- `references/assemblies.md` — **mechanical assemblies**: what counts as one part, joint recipes (flange, clevis, bushing, ball joint, saddle), the hardware library, the hardware audit
- `examples/chair/` — a simple worked model + brief
- `examples/suspension/` — a 58-part mechanical assembly (wheel, vented brake, double wishbone, coilover) with 69 constraints; copy its helpers and its clearance constraints for any mechanical job

## Workspace

Create `3dx-work/<slug>/` in the user's project: `brief.json`, `model.mjs`, `refs/` (reference images,
copied in), `out/vNN/` (one folder per verify run — keep them, they are the audit trail), `final/`.

## The rounds

Do the rounds in order. A round ends only when its gate is met **by a `tdx verify` run you actually
executed in this turn**. Each round typically takes several build→verify iterations.

### Round 0 — Turn the brief into numbers (no modelling yet)
1. Read every reference image with the Read tool. For each, write down: which view it is (front / 3-quarter…),
   the part inventory, and **pixel-measured proportions** (overall W:H, where each part starts/ends as a
   fraction of total height, relative thicknesses). Note what is occluded and therefore assumed.
   A multi-view sheet is several references: cut each view with `tdx mask` (crop out captions), rotate the
   plan view so the front points down, and write down which engine camera each label means
   (a drawing's "right side" may be the camera at −X = engine view `left`). Note where the views
   **contradict each other** — generated sheets often do — decide which views win, and tell the user.
   If a reference cannot be masked (dark object on a dark background, captions and leader lines over
   the drawing — check `*_check.png`), do **not** fake a silhouette score: drop it from `references[]`,
   say so, and carry that view through extra constraints (proportions read off the image, one
   contact/clearance constraint per labelled feature) plus the Round 5 visual audit.
2. Fix real-world scale. If the user gave no dimension, anchor to a known object size (a chair seat is
   ~0.45 m high, a mug ~0.095 m, a door 2.0 m) and say which anchor you used.
3. Write `brief.json` (schema in `references/brief-spec.md`): one constraint per claim in the brief —
   overall size, each important part's size/position, counts, ratios taken from the image, contact /
   above / in-front-of relations, symmetry, min wall thickness, and one `references[]` entry per image.
   Near/far and thick/thin statements become `in_front_of`/`behind` relations and `d`/`thickness` ranges.
4. Show the user a short "this is what I understood" summary (dimensions, parts, assumptions) and continue
   unless something is genuinely ambiguous enough to change the object. Ask at most the 1–3 questions
   whose answers would change the build.

Gate: every sentence of the brief maps to ≥ 1 constraint or is listed as "judged visually".

### Round 1 — Blockout (primary masses only)
Boxes/cylinders for the 3–10 biggest masses, correct sizes and positions, parameters at the top of
`model.mjs`. No detail. Export, verify.
Gate: all size/ratio/count constraints for those masses pass; silhouette IoU ≥ 0.75 on each reference;
the `overall proportion` and `height band` hints are gone or small.

### Round 2 — Structure and causality
Add every part. Each part must have a physical reason to stay where it is: it rests on, is joined to, or
hangs from something. Derive positions from neighbours (`legTop = seatBottom`), never from eyeballed
literals.
Gate: zero `floating`, `below_ground`, `unstable`, `inverted_normals`, `too_thin` errors; every
relation/contact constraint passes; each `hidden` / `open_mesh` warning is fixed or consciously allowed in
the brief with a reason.

### Round 3 — Form and detail
Replace blockout shapes with real profiles (lathe, extrude, tube, rounded box, CSG cut-outs), add
secondary forms (chamfers, rims, grooves, handles, feet), then tertiary detail where the brief/image shows
it. Add `userData` finishing hints for Blender. Check `sheet_depth.png` for relief: recessed things must
read darker (farther), protruding things brighter.
Gate: silhouette IoU ≥ the brief's threshold (default 0.90) on **every** reference; no `height band` hint
above 0.03 H; all constraints still pass.

**Detail ladder** — state which rung the model is on in every report; do not call a lower rung "done":

| Rung | Contains | Typical gate |
|---|---|---|
| L1 blockout | primary masses only | proportions, IoU ≥ 0.75 |
| L2 structure | every functional part, correct joints, clearances | zero physical errors, all contact/no_intersect pass |
| L3 form | real profiles, flanges, ribs, housings, pipes with correct routing | IoU ≥ threshold on every reference |
| L4 hardware | every bolt, nut, washer, stud, bushing, clamp, line as its own part; flat mating faces | hardware audit clean, one `fastened` constraint per bolted joint, tolerance 0.2 mm |
| L5 surface | bevels, cast/machined/woven finishes, lettering, wear; Blender `--realism` render reviewed against the reference | visual audit side by side |

**Mechanical assemblies** (engines, suspension, gearboxes, mechanisms) — read `references/assemblies.md`, then:
- Define the **hard points** first (joint centres, axes, mounting faces) as named vectors; build every part
  between hard points. Never position a link by eye.
- Write a `contact` constraint for every joint and a `no_intersect` constraint for every pair that must
  have running clearance (rotor/caliper, spring/damper, belt/cover, piston/bore, moving link/anything it
  sweeps past). Clashes between parts are the most common real defect and are invisible from outside.
- Everything must reach the ground or the declared mounting structure through real connectors
  (brackets, bolts, bushings). Model the pick-up structure; do not hide gaps behind `allow_floating`.
- Outer parts hide the mechanism: render inner views with `--hide` and audit those as well.
- **One mesh = one real part.** Castings carry their own ribs and bosses; weldments are one mesh;
  every fastener is its own mesh made with `addons.hardware.fasten` (never a decorative cylinder).
- **Parts meet the way they are assembled**: bolted parts on a shared flat face (gap 0, overlap 0),
  pressed parts with a 0.3 mm overlap, welded parts fused. Declare `"hardware"` and `"tolerance": 0.0002` in
  the brief so the engine rejects buried washers, idle bolts and joints held by nothing.
- A `buried_hardware` error means the *joint design* is wrong (a tube runs past the pivot, the bolt axis is
  along the link, two flanges overlap). Redesign the joint; never nudge the washer.

### Round 4 — Materials
Set base colour / roughness / metalness per part from the reference. Use `references[].color.cells` in
`report.json` (model hex vs reference hex per region) as a guide; lighting in a photo shifts values, so
match hue and relative lightness between parts rather than chasing exact hex.

### Round 5 — Independent audit (do not skip)
Re-open the original brief and images as if someone else built the model:
1. Read `sheet_lit.png`, `sheet_depth.png`, `sheet_parts.png` and every `compare_N.png`.
2. Fill the compliance table: one row per brief sentence / visible reference feature →
   evidence (constraint index + measured value, or the sheet where it is visible) → ✅ / ❌.
3. Hunt specifically for: missing parts, wrong counts, mirrored left/right, parts merged that should be
   separate, proportions that pass numerically but look wrong, detail invented that the brief never asked for.
4. If the Agent tool is available, give a fresh subagent only the brief, the reference images, the sheets
   and `report.json`, and ask it to list every discrepancy. Treat each finding as a failed check.
Any ❌ → add a constraint that would have caught it, go back to the right round.
Gate: table is all ✅ and `tdx verify` passes with the constraints added during the audit.

**Per-part audit (assemblies, before Round 6).** From `report.json`: every part has `supported: true`;
every non-terminal part has `mates ≥ 2`; every joint in the brief's text has a `contact` or `fastened`
constraint that passes; `contacts[]` shows gap 0.000 for bolted faces. List any part you could not justify.

### Round 6 — Blender
Run the Blender stage on the verified GLB (add `--realism` for the delivery render), then:
`tdx diff model.glb model_blender.glb` (must pass) and `tdx verify model_blender.glb --spec brief.json --out out/blender`
(must pass — same gate as Three.js). Read at least the `blender_iso.png` render. Details in `references/blender.md`.
If Blender is not installed, say so plainly, deliver the GLB + `blender_stage.py` command, and do not
claim the Blender stage was verified.

### Round 7 — User review loop
Deliver: `viewer.html`, `sheet_lit.png`, the `compare_N.png` images, the `.blend`, and the compliance table
with measured numbers. State honestly what was assumed and what is still off.
Every piece of user feedback becomes (a) a new or tightened constraint in `brief.json`, then (b) a model
change, then a full re-verify **including all earlier constraints** so nothing regresses. Repeat until the
user says it is right. The user's satisfaction ends the loop, not a passing report.

## Choosing the scale of the run

| The user wants | Run it as |
|---|---|
| a prop, a product, < ~40 parts | single agent, Rounds 0–7 |
| an assembly of 40–150 parts | single agent to L4, state the rung honestly |
| "as detailed as possible", a reference render to match, > ~150 parts | **team run** (`references/team-workflow.md`): brief inspector, one builder per section, build inspector, two blind judges per round, pass rule fixed in `SCORE.md` before round 1 |

Nobody marks their own work: the agent that built a thing never issues its verdict. A blind pass means
"ready to show the user", not "approved".

## Non-negotiable rules

- **Never report success without a passing `tdx verify` from this turn.** Quote the summary line.
- **Never loosen a constraint or threshold to make a check pass.** Constraints change only when the brief
  changes (user said so) or you find the constraint itself mis-transcribed the brief — say which.
- **Fix the first error first.** Errors are ordered; later ones are often consequences (a short leg causes
  `floating`, `unstable` and a failed contact). A `floating` error names the whole disconnected island and
  the single gap that would re-attach it — close that gap; do not patch the island's parts one by one.
- **Measure, don't assume.** Before positioning a part against another, read the neighbour's real
  min/max from `tdx inspect`.
- **Stay inside the brief.** Do not add features, change the style, or "improve" the design. If the
  reference image and the text disagree, ask.
- **One change set per iteration**, then verify. If the same check fails three iterations in a row,
  stop tweaking: re-read the hint, inspect the specific parts, and reconsider the construction approach.
- A passing report is necessary, not sufficient — the visual audit in Round 5 is part of the gate.
- **Silhouette IoU measures the outline only.** On a dense object (engine, gearbox, robot) a blocky model
  can reach 0.85+ while looking nothing like the reference inside the outline. Say so. Report the detail
  level honestly (blockout / structure-correct / reference-level) next to the IoU, compare the lit sheet
  with the reference side by side, and keep going through Round 3 until the *inside* matches too.
  `color.region_match` and `color_hints` in the report are a rough aid for this, not proof.

## Iteration report (keep it short)

After each verify, tell the user in 2–4 lines: version, errors/warnings count, IoU per reference, what you
fix next. Save the long form for Round 5 and Round 7.
