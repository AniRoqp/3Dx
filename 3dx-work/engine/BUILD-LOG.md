# BUILD-LOG — 4JJ1 quad-turbo engine

- Blind round 1 (233 parts, L4 hardware + `--realism` render vs refs/iso.png): **FAIL**. Both judges picked the
  reference. Ours 2.5/10 overall (silhouette 3, density 3, joints 2, finish 2, lighting 3); reference 8/10.
  Flaws, both judges: (1) block reads as a featureless box, no head/block/sump anatomy from this view;
  (2) pipes are fat uniform tubes with no flanges, runners, clamps; (3) accessory drive is toy-like
  (plain discs, thin belt, no brackets). Also flat plastic-looking materials and flat lighting.

- Round-1 fixes: separate head gasket seam, two-tier timing cover with seal housing and ribs, multi-V pulley
  rims with a seated 14 mm belt, tensioner arm + pivot bolt, exhaust and intake port flanges with 16
  fasteners, V-band clamps at the four turbine outlets, hose clamps on the couplers, stronger wear shading,
  sky environment for reflections. 278 parts, tdx verify 0 errors, delivery GLB 311,300 triangles.
- Blind round 2: **FAIL**. Both judges picked the reference. Ours 3/10 overall (silhouette 4, density 4,
  joints 2, finish 2, lighting 3); reference 8/10. Same three flaws as round 1, plus: hard shadow and
  two-tone backdrop from the sky environment (regression, since removed), engine reads stubby from this
  camera, purple cam caps and coloured valves read as bare primitives.
- **Stall rule triggered** (2.5 -> 3 in two rounds). Incremental detailing of this model will not reach the
  bar. Needed change of approach: team run with one builder per section (front drive + alternator, block
  and sump castings, turbos, exhaust headers, intake), sections modelled natively in Blender with modifier
  stacks and sculpted castings, and the hero (iso) view treated as the primary reference instead of the
  orthographic views. Not started: needs the user's go-ahead for a multi-hour multi-agent run.
