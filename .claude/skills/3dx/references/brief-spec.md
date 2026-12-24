# brief.json — the brief as measurable constraints

`brief.json` is the contract. `tdx verify model.glb --spec brief.json` checks the model against it.
Everything is in **metres**, +Y up, +Z front, +X = viewer's right in the front view.

```json
{
  "name": "dining chair",
  "brief": "verbatim user brief, kept for the audit",
  "ground_y": 0,
  "tolerance": 0.002,
  "stability": true,
  "thresholds": { "silhouette_iou": 0.90, "min_thickness": 0.003, "max_tris": 200000 },
  "densities": { "base_*": 7800, "shade": 300 },
  "allow_floating": [], "allow_open": [], "allow_hidden": [],
  "constraints": [ … ],
  "references": [ … ]
}
```

| Field | Meaning | Default |
|---|---|---|
| `ground_y` | Height of the ground plane. Set it (normally 0) so sinking/hovering is caught. | lowest point of the model |
| `tolerance` | Max gap that still counts as "touching"; also the default slack for relations. | 0.2 % of the scene diagonal |
| `stability` | `false` for objects that hang, roll, or are bolted down. | true |
| `thresholds.silhouette_iou` | Minimum reference IoU (override per reference with `min_iou`). | 0.90 |
| `thresholds.min_thickness` | Smallest allowed wall thickness (5th percentile of inward ray casts). | not checked |
| `thresholds.max_tris` | Triangle budget. | not checked |
| `densities` | kg/m³ by part-name glob; only the ratios matter, for the centre of mass. | all equal |
| `allow_thin` | Part-name globs exempt from `min_thickness` (embossed lettering, braided lines, gear teeth). | none |
| `allow_floating` / `allow_open` / `allow_hidden` | Part-name globs exempt from that check. Add a `"note"`-style reason in your summary to the user. | none |

## Hardware audit (assemblies)

```json
"tolerance": 0.0002,
"hardware": { "bolts": ["bolt_*"], "seated": ["washer_*", "nut_*"], "max_seat_overlap": 0.0005 }
```

With `hardware` present the engine checks every matching part: a fastener must touch ≥ 2 parts
(`loose_hardware`), a bolt must pass through or into a structural part (`idle_fastener`), and washers/nuts may
not be sunk more than `max_seat_overlap` into anything that is not hardware (`buried_hardware`).
Details and joint recipes: `assemblies.md`.

## Part selectors

A selector is a mesh name, a glob (`leg_*`, `*_left`, `?`), or `$scene` (everything).
A glob that matches several parts means their **union** unless the constraint has `"each": true`.

## Metrics (`"selector.prop"`)

| prop | meaning |
|---|---|
| `w` `h` `d` | bounding-box size along X (width), Y (height), Z (depth) |
| `cx` `cy` `cz` | bounding-box centre |
| `minx` `maxx` `miny` `maxy` `minz` `maxz` | bounding-box faces |
| `volume` `area` | solid volume (closed meshes), surface area |
| `thickness` | median wall thickness (smallest over the matched parts) |
| `tris` | triangle count |

## Constraint types

Every constraint accepts `"note"` (shown in reports — use the brief's own words) and
`"severity": "warn"` (default is error).

```json
{ "type": "range", "expr": "seat.maxy", "target": 0.46, "tol_pct": 2 }
{ "type": "range", "expr": "leg_*.w", "each": true, "min": 0.03, "max": 0.05 }
{ "type": "ratio", "a": "backrest.h", "b": "$scene.h", "min": 0.45, "max": 0.55 }
{ "type": "count", "part": "leg_*", "equals": 4 }
{ "type": "count", "part": "button_*", "min": 3 }
{ "type": "symmetric", "part": "$scene", "axis": "x", "at": 0, "tol": 0.002 }
{ "type": "relation", "kind": "contact", "a": "seat", "b": "leg_*" }
```

```json
{ "type": "fastened", "a": "valve_cover", "b": "cylinder_head", "by": "bolt_cover_*", "min": 10 }
```

- `envelope`: `{ "type": "envelope", "part": "turbo_*", "min": [x,y,z], "max": [x,y,z] }` — every matched part stays inside the
  section's box. One per section in team runs, so builders cannot drift into each other's space.
- `fastened`: at least `min` parts matching `by` each touch some part of `a` **and** some part of `b`
  (head or washer on one, shank or nut on the other). One per bolted joint, with the real bolt count.
- `range`: `min`/`max`, or `target` ± `tol_pct` (default 5 %).
- `ratio`: `a / b` within `min`/`max` (or `target`/`tol_pct`). This is how image proportions are encoded.
- `symmetric`: mirror plane perpendicular to `axis`, at `at` (default: centre of the selection).
- `relation` kinds:

| kind | passes when |
|---|---|
| `above` / `below` | a's bottom ≥ b's top (resp. a's top ≤ b's bottom), within tol |
| `right_of` / `left_of` | along +X / −X |
| `in_front_of` / `behind` | along +Z / −Z (near/far ordering) |
| `contact` | some part of a touches or overlaps some part of b |
| `no_intersect` | no part of a penetrates b deeper than tol |
| `inside` | ≥ 98 % of a lies inside b (b must be a closed solid) |
| `centered_x` / `centered_y` / `centered_z` | bbox centres agree on that axis |
| `aligned_top` / `aligned_bottom` | tops / bottoms level |

Use `"tol"` on a relation to override the slack.

## References

```json
{ "image": "refs/front.png", "view": "front", "min_iou": 0.92 }
{ "image": "refs/photo.jpg", "az": 30, "el": 15, "fov": 35 }
{ "image": "refs/unknown.png" }
{ "image": "refs/busy.jpg", "mask": "refs/busy_mask.png", "max_color_delta": 60 }
```

- Camera: `view` (front, right, back, left, top, bottom, iso, iso_back), or `az`/`el`, or **neither →
  the engine searches for the best-matching angle**. Once the fitted angle is stable, pin it with
  `az`/`el` so later iterations are compared from the same place (a wrong model can otherwise "improve"
  by turning the camera).
- `az_range: [lo, hi]`, `el_range: [lo, hi]` restrict the automatic camera search. **Always give them when
  the view label tells you roughly where the camera is** ("front-right 3/4 from above" → `az_range [15,75]`,
  `el_range [10,50]`): filled outlines of compact objects are ambiguous and an unrestricted fit can pick a
  view from below or behind with a high score.
- `fill_holes: true` compares outer outlines only (interior gaps filled in both masks). Use it when the
  reference has dark interior regions that the mask cannot separate from the background.
- `min_region_match` (0–1, optional): fail when fewer than this share of the 8×8 colour regions agree
  (model albedo vs reference). Experimental and lighting-sensitive; leave it unset unless the reference is
  evenly lit, and read `color.hints` instead.
- `fov`: 35 default; use `0` (orthographic) for drawings/blueprints, 20–30 for telephoto product shots,
  50–70 for phone photos taken close.
- Foreground is found from alpha if present, otherwise from the border colour (`bg_tol`, default 28).
  For photos with busy backgrounds provide a `mask` (white = object) — make one by cropping/thresholding,
  or ask the user for a cut-out.
- The comparison is zoom- and position-independent (both silhouettes are fitted to their bounding boxes),
  so it measures **shape**, not framing.

## Turning a brief into constraints — checklist

1. **Overall size**: `$scene.w/h/d` ranges. No scale given → choose from real-world knowledge, state it.
2. **Each named part**: a size range on its defining dimension, and where it sits (`miny`/`maxy`/`cx`…).
3. **Counts**: every "four legs", "three buttons", "a pair of".
4. **Proportions from images**: measure in pixels, encode as `ratio` with ±5–8 % slack
   (e.g. seat top at 51 % of total height → `seat.maxy / $scene.h` in 0.48–0.54).
5. **Thick / thin**: `thickness` or `w/h/d` ranges; global `min_thickness`.
6. **Near / far, deep / shallow**: `in_front_of` / `behind`, `d` ranges, recess depth as a `minz`/`maxz` range.
7. **Connections**: `contact` for everything that is attached; `no_intersect` where parts must not merge
   (moving parts, clearances); `inside` for contents.
8. **Symmetry**: if the object is symmetric, say so — it catches most left/right mistakes.
9. **Each reference image**: one `references[]` entry.
10. Anything that cannot be measured (style, "friendly look") goes on the visual-audit list instead.
