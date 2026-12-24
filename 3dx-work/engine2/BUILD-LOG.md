# BUILD-LOG — engine2 (team build, native Blender sections)

- Parts file v1 inspected by a fresh agent before any building: 17 findings, 4 build-blocking (downpipes had
  no room to turn, T4 inside the valve cover, flanges F and outlet faces E buried in their own housings, no
  legal route for the E1 charge pipe). All applied -> PARTS.md v2 (v1 kept in review/PARTS-v1.md).
- Six builders in parallel, one section each (30 min wall clock): 852 parts, 1,160,442 triangles, every section
  inside its envelope. Assembly `tdx verify` (tolerance 0.2 mm, hardware audit): 0 errors, 2 warnings
  (degenerate slivers from booleans in cylinder_head and oil_sump).
- Cross-section interferences > 1.5 mm: charge_collector vs t2_oil_feed_banjo 7.8 mm, header_b_support_bracket
  into engine_block 3.9 mm, charge_collector vs exhaust_manifold_a 1.7 mm (V-bands over snouts and the
  manifold/turbine flange are intended fits).
- Blind round 3 (hero camera az 45 el 25, `--realism --no-chamfer`): **FAIL**, but first real movement.
  Both judges picked the reference. Ours 5/10 overall (silhouette 5-6, density 7, joints 4, finish 4,
  lighting 5); reference 8/10. Flaws: (1) uniform plastic-looking surfaces — flat saturated teal, clean satin
  pipes, heat tint as flat painted bands, no grime; (2) plumbing reads as capped cylinders that touch rather
  than join, thin lines float without brackets; (3) engine small in frame, block tall/boxy, turbos read small,
  belt path unclear, flat lighting with weak contact shadow.
