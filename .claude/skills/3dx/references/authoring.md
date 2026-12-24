# Authoring the model in Three.js

`model.mjs` is plain Three.js run by Node — no browser. Contract:

```js
export default function build({ THREE, addons, params }) {
  const P = { width: 0.44, height: 0.90, /* every dimension, metres */ ...params };
  const root = new THREE.Group();
  // … meshes, each with a unique semantic .name …
  return root;
}
```

- Do **not** `import 'three'` in the model; use the injected `THREE` (keeps one copy of the library).
- `addons`: `RoundedBoxGeometry`, `ConvexGeometry`, `ParametricGeometry`, `BufferGeometryUtils`
  (`mergeGeometries`, `mergeVertices`), `CSG` (`Brush`, `Evaluator`, `SUBTRACTION`, `ADDITION`, `INTERSECTION`).
- Materials: `MeshStandardMaterial` / `MeshPhysicalMaterial` only (`color`, `roughness`, `metalness`).
  Textures are not available headlessly; use per-part colours, or split a part to change colour.
- `--params '{"height":0.95}'` overrides `P` without editing the file — handy for quick A/B checks.

## Rules that prevent most failures

1. **Parameters at the top, in metres.** No magic numbers inside geometry calls.
2. **Derive, don't place.** Compute each position from the neighbour's surface:
   `const legTop = seatBottom; leg.position.y = legTop - legH / 2;`
   Parts then touch by construction and stay touching when a parameter changes.
3. **Name every mesh** by role and side: `leg_front_left`, `handle`, `button_3`. Names are how the brief
   and the reports address parts. Use `_left`/`_right` for −X/+X.
4. **Build mirrored parts from one function** with `sx = ±1`. Symmetry is then exact.
5. **Solids, not shells.** A real object has thickness. Prefer `ExtrudeGeometry`, a lathe profile that
   starts and ends on the axis, capped tubes. An open sheet triggers `open_mesh` and has no thickness.
6. **Ground at y = 0.** Geometry is centred on its origin in Three.js — remember the `+ h/2`.
7. **Segment counts by size on screen**: big curved forms 48–96 radial segments, small ones 16–24.
   Faceting on the silhouette costs IoU; tens of thousands of triangles on a screw costs nothing useful.
8. **Embed joints slightly** (0.5–2 mm) when two parts are glued/welded: it reads as attached and
   avoids light leaks in Blender. Use `no_intersect` only where clearance matters.

## Three traps the engine will catch (seen on the suspension example)

- **Lathe direction.** The order of the profile points decides which side is outside. If `tdx` reports
  `inverted_normals`, reverse the point list. A closed ring section (tyre, disc, rim) is a loop whose first
  point equals its last. Walk the loop in **one** direction — a profile that doubles back on itself
  self-intersects and shows up as a non-zero thickness `open_ratio`.
- **Tubes are open.** `TubeGeometry` has no end caps. Use the `tube()` helper in
  `examples/suspension/model.mjs` (adds cap fans on the tube's own end rings) for springs, hoses, cables.
- **Merged solids are fine.** `mergeGeometries([...])` of overlapping closed pieces (a knuckle made of a
  block plus necks) is treated as their union by the thickness and inside tests. Each piece must itself
  be closed.

## Shape recipes

| Need | Use |
|---|---|
| Soft-edged block (furniture, devices) | `new addons.RoundedBoxGeometry(w, h, d, 4, radius)` |
| Anything turned: vases, bottles, cups, knobs, lamp bases, wheels | `LatheGeometry(points, 64)` with `Vector2(radius, y)` points; for a hollow vessel trace the outer wall up and the inner wall back down so the wall has thickness; start/end at radius 0 to close it |
| Profile with constant depth: brackets, letters, plates with holes, gears | `Shape` (+ `holes`) → `ExtrudeGeometry(shape, { depth, bevelEnabled, bevelSize, bevelThickness, bevelSegments })` |
| Pipes, cables, handles, wire frames | `TubeGeometry(new CatmullRomCurve3(points), 64, r, 16, false)`; cap ends with small spheres/cylinders so it is closed |
| Tapered legs, cones, frustums | `CylinderGeometry(rTop, rBottom, h, 32)` |
| Rings, tyres, rims | `TorusGeometry(R, r, 24, 64)` |
| Holes, slots, pockets, windows | CSG: `new Evaluator().evaluate(new Brush(a), new Brush(b), SUBTRACTION)` — call `updateMatrixWorld()` on both brushes first; wrap `result.geometry` in a normal named `Mesh` |
| Organic lumps | `IcosahedronGeometry(r, 4)` or a lathe, then displace vertices with a smooth function; keep it closed |
| Repetition (slats, keys, teeth, spokes) | a loop computing positions from count and span — never copy-paste coordinates |
| Fabric / thin sheet | a subdivided `BoxGeometry` with real thickness, or a plane plus `userData.solidify` (list it in `allow_open`) |

A tilted part: build it upright at the origin, put it in a `Group` positioned at the hinge point, rotate
the group. Rotating about the joint keeps the joint closed.

## Detail levels (work top-down)

1. **Primary** — the silhouette-defining masses. Get these right first; IoU is decided here.
2. **Secondary** — things that break the silhouette or large surfaces: chamfers, rims, feet, handles,
   panel gaps, steps, tapers, overhangs.
3. **Tertiary** — screws, seams, vents, embossing, buttons. Only what the brief or image actually shows.

Real objects have **no perfectly sharp edges**: give visible edges a radius (rounded box, extrude bevel,
or `userData.bevel` for Blender). Thickness tells material: sheet metal 1–3 mm, plastic shells 2–4 mm,
furniture boards 15–40 mm, ceramic 4–8 mm, glass 3–6 mm.

## Hardware and material finishes

- `addons.hardware.fasten(add, name, seat, dir, d, grip, opts)` / `addons.hardware.stud(...)` — every bolt,
  washer, nut and stud as its own mesh, placed flat on the clamped face. See `assemblies.md`.
- Name materials by finish so the Blender stage can dress them: `mat.name = 'cast_block'`,
  `'brushed_billet'`, `'rubber_hose'`, `'carbon_shaft'`, `'braid_line'`. Unprefixed names stay plain.

## Hints for the Blender stage (`mesh.userData`)

```js
mesh.userData = { bevel: 0.003 };        // Bevel modifier of 3 mm + weighted normals
mesh.userData = { subdivision: 2 };      // Subdivision Surface, smooth shading
mesh.userData = { smooth: true };        // smooth shading only
mesh.userData = { solidify: 0.002 };     // give an open surface 2 mm of thickness
mesh.userData = { chamfer: false };      // --realism: leave this part un-chamfered (use when the delivery verify reports open_mesh)
```

They travel inside the GLB as glTF extras and become Blender custom properties.
Subdivision shrinks boxy shapes — if a part must keep its size, model the roundness in Three.js instead.

## Reading a failure and fixing it

| Report says | Usual cause → fix |
|---|---|
| `floating` | off-by-half-height, or a parameter changed and a literal position did not → derive the position |
| `unstable` | base narrower than the mass above → widen base / move mass / set `densities` realistically |
| `too_thin` | scale applied to the wrong axis, or a slat/panel thinner than physically sensible |
| `overall proportion … too wide` | scale the governing parameter, not the whole model |
| `height band 60-70%: model width 0.20H vs 0.31H` | the part at that height is too narrow by 0.11 × total height — find which part occupies that band in `tdx inspect` |
| `model mass is shifted … right` | part offset in X at that height, or wrong lean angle |
| `bbox fill ratio … too solid` | missing gaps/holes/taper; model is boxier than the reference |
| IoU stuck around 0.8 with no hints | the camera: pin `az/el`, try a different `fov`, check the mask in `compare_N.png` |
