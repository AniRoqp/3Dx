# BUILD-LOG — chassis2 (team build, native Blender sections)

- Parts file v1 inspected by a fresh agent before building: 12 numeric errors/collisions, 5 envelope failures,
  14 ambiguities (e.g. no room for the rear U-joint yoke, sway bar arm through the tie rod, left rear spring
  through the track-bar clevis, strap bolts under the fuel cell, exhaust through the gearbox crossmember).
  All applied -> v2 (v1 kept in review/PARTS-v1.md).
- Seven builders in parallel: 1421 parts, 1,430,471 triangles, all inside their envelopes. Assembly
  `tdx verify` (0.2 mm tolerance, hardware audit): 0 errors, 1 warning; 8 cross-section interferences
  (remote reservoirs/clamps in the cage, rear brake hoses through the bump stops).
- Detailed inspection by five fresh agents (front zone, rear zone, structure/driveline, numeric interface
  audit, likeness to the drawings): 39 findings — 7 blockers, 8 major, 24 minor (review/inspection_round1.json).
- Fix round 1 (all seven builders): 1486 parts; verify 0 errors 0 warnings; 0 cross-section overlaps > 1.5 mm.
- Lead rulings from the likeness findings -> parts file v3: middle rails widened 0.44 -> 0.52, front coilover
  top moved inboard (lean 8 deg -> 16 deg), as-built exhaust route recorded. Fix round 2 (frame, then front
  suspension and exhaust/fuel) + independent re-check: 1501 parts, 1,470,369 triangles, verify 0 errors
  0 warnings, no cross-section penetration over 1.5 mm (deepest 1.04 mm), all changed interfaces on spec.
- Judging round 1 (absolute, two fresh judges, renders blender_hero.png + blender_rearq.png): **FAIL**.
  Both 6.5 overall. A: silhouette 7, density 7.5, joints 5.5, finish 6, lighting 5.5. B: 7, 7.5, 6, 6, 5.
  Pass rule needs >= 7 overall and nothing under 6.
  Flaws: (1) cage nodes read as merged cylinders — copes, weld beads, gussets and foot plates not visible;
  exhaust seems to thread through the braces with no visible clearance/hangers and starts at the mid-plate
  with nothing in front of it; (2) rear calipers read as flat slabs with no readable bracket; rear coilover
  top hangs from a small tab outboard of the rail; (3) presentation: the chassis rests on its bare discs with
  no stands, small in the hero frame, black frame merges with the dark floor, floor edge visible in rearq,
  flat light.
- Likeness inspector (fresh, sees the drawings): **PASS, marginal** — every caption present. Borderline:
  exhaust has no cross-over and the mufflers sit further forward than drawn; the frame is now MORE hexagonal
  than the plan drawing (middle ~1.4x the front width vs ~1.2x drawn) — i.e. the v3 widening to 0.52
  overshot (the v2 value 0.44 was ~1.22x); cage longer and taller than drawn; wheelbase:track 1.58 vs ~1.36.
