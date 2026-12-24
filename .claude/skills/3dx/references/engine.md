# tdx — what the engine measures and how to read it

`tdx` is a dependency-light Rust program: GLB loader, BVH, CPU rasterizer and analysis. It is
deterministic (same GLB → same numbers) and takes ~0.1 s for typical models, so it can run after every edit.

## Outputs of `verify`

- `report.json` — everything. Stdout shows the short form: `summary`, ordered `issues` (each with a
  concrete `fix`), per-reference IoU and hints.
- `sheet_lit.png` — 6 labelled views (front, right, back, left, top, iso), simple key light, dark outlines
  at part and depth boundaries. **Read this every iteration.**
- `sheet_depth.png` — near = bright, far = dark, per view. Use it to judge relief: recesses, overhangs,
  what is in front of what. A flat grey face where the brief describes a recess means the recess is missing.
- `sheet_parts.png` — one flat colour per part. Shows part boundaries, merged or missing parts.
- `sheet_normal.png` — surface direction; reveals faceting and flipped faces.
- `compare_N.png` — reference | model from the matched camera | overlay
  (green = agree, **red = model has extra material, blue = model is missing material**).

## Looking inside

`tdx render model.glb --out DIR --hide 'tire,rim_*,spoke_*'` (or `--only 'spring,damper_*'`) draws a subset and
re-frames the camera on it. Checks are never affected by `--hide`; it is purely for the visual audit.

## report.json fields

- `scene`: overall `size_whd`, bounds, `center_of_mass`, `stability_margin` (metres the centre of mass
  lies inside the ground-contact polygon; negative = tips over; null = point/line contact).
- `parts[]`: `mates` (how many parts it touches), `size_whd`, `center`, `min`, `max`, `tris`, `watertight`, `volume`,
  `thickness {min, p05, median, open_ratio}`, `grounded`, `supported`.
- `contacts[]`: touching/overlapping pairs with `gap`, `overlap_depth`, `crossing`, `a_inside_b`.
- `constraints[]`: `pass` and the `measured` value for each brief constraint.
- `references[]`: `silhouette_iou`, `camera`, `aspect`, `fill`, `width_profile` (10 height bands, widths in
  units of silhouette height H), `color.cells` (4×4 grid of model vs reference colour), `hints`.

## How the checks work (so you can trust or question them)

- **Support / floating**: parts whose lowest point is on the ground are grounded; support spreads through
  pairs that touch (gap ≤ tolerance) or overlap. Anything unreached is floating. This is a connectivity
  test, not a strength simulation — a part glued by one corner counts as supported.
- **Stability**: mass = density × volume per closed part; the centre of mass must project inside the convex
  hull of the ground-contact points.
- **Floating islands**: unsupported parts are grouped into connected islands; each island is one error that
  names its members and the closest gap to the rest of the model — the one place to fix.
- **Merged solids**: a part made by merging overlapping closed pieces is measured as their union (signed
  crossing count along rays), so buried faces do not produce false thin walls.
- **Hardware audit**: for parts matching `hardware.bolts` / `hardware.seated`: number of touching parts,
  whether a structural part is among them, and how deep washers/nuts sit inside non-hardware parts.
  Flat faces placed at the same coordinate measure a gap of exactly 0; the audit therefore works at the
  0.2 mm tolerance used for assemblies.
- **Contact precision**: distances are measured from up to 4000 surface samples per part to the other
  part's triangles. On tessellated curves (a 20-segment cylinder of 20 mm radius is up to 0.25 mm inside
  the true circle) a nominal touch can read as a gap — hence the 0.3 mm press overlap rule for curved fits.
- **Thickness**: rays cast inward from ~1500 surface samples per part; `p05` is compared with
  `min_thickness`, so one sliver does not fail a part but a thin wall does. Wedges and cone tips
  legitimately taper to zero — judge those by `median`.
- **Closed solid**: every edge shared by exactly two faces (after welding), or — for CSG results with
  T-junctions — every inward ray hits a far wall.
- **Silhouette IoU**: both masks are cropped to their bounding boxes, scaled uniformly into the same
  canvas, aligned (±2 px, ±2 % refinement) and compared with a 1-pixel boundary tolerance. Identical
  shapes score 1.00; a 3 % dimension error on a thin-membered object scores ≈ 0.96; a different design
  scores < 0.7. It sees only the outline — interior features need the visual audit and constraints.
- **Reference masks** (`tdx mask`): background colour is interpolated from the four corners (handles
  vignettes), thin lines are removed by opening, gaps closed, holes filled, largest blob kept. Always look
  at `*_check.png` (background tinted red) before trusting a mask.
- **Interior check** (`color.region_match`, `color.hints`): 8×8 grid of mean model albedo vs mean reference
  colour inside both masks. Unlit albedo against a shaded photo scores low even when correct, so use it to
  spot "wrong part in this region", not as a score to chase.
- **Camera fit**: 216 coarse + 81 fine orbit views scored by IoU. Symmetric objects have several equally
  good answers; pin `az`/`el` once you agree with the fit.
- **Colour**: mean albedo vs mean reference colour per region. Advisory — photos include lighting.

## Limits — do not over-claim

- Only `.glb` with embedded buffers, triangle meshes, node transforms, `baseColorFactor`. Textures,
  skinning, morph targets and animation are ignored.
- The reference comparison needs a separable background (alpha, flat colour, or a mask).
- Roll (camera tilt) is assumed 0 and the object is assumed to fill the photo un-cropped.
- No dynamics: nothing is simulated falling, bending or colliding over time. Checks are static:
  support connectivity, tip-over, interpenetration, thickness.
- The lit preview is for shape reading. Final look is judged in the Blender render / the viewer.
