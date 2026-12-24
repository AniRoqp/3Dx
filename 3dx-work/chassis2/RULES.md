# RULES — for every section builder

You build exactly one file: `sections/<your section>.py` with `def build(k):` (k is the `kit` module — read
`kit.py`, every function is documented). Do not edit any other file. Do not change PARTS.md: if a number in
it cannot work, build as close as you can and report the deviation.

## Quality bar
The engine built by this same team process went from 3/10 to 7.5/10 with blind judges once sections stopped
being primitives. Their recurring complaints about weak work: "featureless boxes", "uniform tubes that touch
rather than join", "plain discs", "parts that float without brackets", "no flanges, clamps or welds".
- Look at `refs/iso.png` (hero) and the crops that show your section with the Read tool before you start,
  read the captions (they name features that must exist), and keep comparing.
- A fabricated chassis has: fish-mouthed tube joints with weld beads, gussets and fish-plates at junctions,
  laser-cut tabs with radiused corners and real holes, box sections with open ends capped or visibly hollow,
  lightening holes, threaded adjusters with jam nuts on every link and tie rod, rod ends with misalignment
  spacers, bump stops, grease nipples, dust boots, brake hardware (bleed nipples, banjo bolts, pad pins),
  springs with ground ends on perches with lock rings, cast parts with fillets and ribs.
- Density: where the reference shows detail, you need actual geometry. A section is typically 60–250 parts
  and 60k–400k triangles. No bare primitive may be visible as a finished part.
- Use `k.boolean` for real holes, slots, windows and hollow tube ends; `k.bevel` on every hard-surface part;
  `k.tube` for bent tube and hoses (per-point radii for tapers); `k.lathe(seg=6)` for hex fittings and nuts.
- Mirror by construction: write one function taking `sx = ±1` and call it for both sides.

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
