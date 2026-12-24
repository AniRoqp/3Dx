# RULES — for every section builder

You build exactly one file: `sections/<your section>.py` with `def build(k):` (k is the `kit` module — read
`kit.py`, every function is documented). Do not edit any other file. Do not change PARTS.md: if a number in
it cannot work, build as close as you can and report the deviation.

## Quality bar
Two blind judges compared the previous single-agent model with the reference and scored it 3/10. Their words:
"featureless boxes", "fat uniform tubes that go nowhere, no flanges, clamps or welds", "toy-like plain discs",
"flat plastic materials", "primitives stuck on". Your section must not earn any of those.
- Look at `refs/iso.png` (hero) and the other crops with the Read tool before you start and keep comparing.
- Real parts have: flanges where they bolt, bosses under bolts, ribs and webs on castings, fillets on cast
  edges (bevel 1–3 mm, or subsurf on a cage), machined faces where things mate, clamps on hoses, weld beads
  on fabricated pipe, varying wall thickness, parting lines, plugs, fittings, brackets with gussets.
- Density: where the reference shows detail, you need actual geometry. A section is typically 40–150 parts
  and 50k–400k triangles. No bare primitive may be visible as a finished part.
- Use `k.boolean` for real holes, pockets, windows and slots; `k.bevel` on every hard-surface part;
  `k.subsurf` + `k.displace_noise` for cast skins; `k.tube` with per-point radii for volutes and tapers;
  `k.text` for lettering; `k.lathe(seg=6)` for hex fittings.

## Part rules (the engine `tdx` enforces these)
- One object = one real part. A casting includes its ribs/bosses (`k.join`). A weldment is one object.
  Every bolt/washer/nut is its own object made with `k.fasten` — never a decorative cylinder.
- Bolted parts meet on a flat face at exactly the same coordinate (gap 0, overlap 0). Pressed/captured parts
  (bushings, bearings, hose on a barb, pipe in a coupler) overlap by 0.3–1 mm. Welded pieces are joined.
- Every part must touch something that holds it. Nothing floats, nothing is hidden completely inside another.
- Washers and nuts sit ON a flat surface (not sunk in, not on a curve). Give curved parts a flat spot or flange.
- Closed solids only (no open sheets). Minimum wall 1.5 mm except lines/hoses/lettering.
- Names: unique, lower_snake_case, meaningful; left/right by `_left` (x<0) / `_right` (x>0) where it applies.
- Stay inside your envelope(s) in `envelopes.json` and build to the interface coordinates in PARTS.md exactly.
- Do not model parts that belong to another section.

## How to work
1. Read PARTS.md, kit.py, envelopes.json, then the reference crops.
2. Write your section, building it up in layers: main bodies → flanges/bosses/ribs → cut holes → bevels →
   fasteners → lines/clamps. Keep dimensions as named variables at the top.
3. Build and check often (each takes seconds):
   `python3 build.py --only <section> --out out/<section>/sec.glb`   (prints parts, triangles, envelope violations)
   `../../.claude/skills/3dx/scripts/tdx verify out/<section>/sec.glb --spec section_spec.json --out out/<section>/v --size 520`
   then Read `out/<section>/v/sheet_lit.png` (6 labelled views) and compare with the references.
   Closer looks: `tdx render out/<section>/sec.glb --out out/<section>/cu --only 'name_glob*' --views iso,front --size 700`
   `section_spec.json` turns on the hardware audit. `floating` errors for parts that are held by ANOTHER section
   (e.g. a turbo that stands on the exhaust manifold) are expected when you build alone — everything else must be
   clean: no `buried_hardware`, `loose_hardware`, `idle_fastener`, `open_mesh`, `inverted_normals`, `hidden`.
4. Three self-review rounds minimum: after each, list what still looks primitive next to the reference and fix it.
5. Finish only when the file builds from scratch without errors.

## Report (your final message, plain facts)
parts count, triangle count, what you built, interface points you hit exactly / deviated from (with numbers),
tdx issues remaining and why, what you could not do, the three weakest things about your section.
