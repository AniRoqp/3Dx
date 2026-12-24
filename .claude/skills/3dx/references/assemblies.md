# Mechanical assemblies — building them the way they are really made

Read this before modelling anything that is bolted, welded, pressed or pinned together: engines, suspension,
gearboxes, frames, machines, furniture with hardware. The goal is that a mechanic could take the model apart
part by part, and that every part is held by something real.

Worked examples in this repo: `examples/suspension/`, `3dx-work/engine/` (233 parts), `3dx-work/chassis/` (398 parts).

## 1. What is one part?

One mesh = one thing you could hold in your hand after disassembly.

| Real construction | Model it as | Notes |
|---|---|---|
| Casting / forging / machined billet (block, knuckle, housing) with its ribs, bosses, flanges | **one mesh** (merge the features into it) | ribs are not parts; do not leave them as separate floating meshes |
| Weldment (tube arm with its sleeves and cups, frame rail with gussets) | **one mesh per weldment** | pieces welded together are fused; separate weldments stay separate |
| Bolt, nut, washer, stud, pin, clip, clamp | **one mesh each**, via `addons.hardware` | never merged into the part they hold, never merged with each other |
| Bushing, bearing, ball joint, rod end, seal, gasket | **own mesh**, pressed into / captured by its housing | must stand proud of the housing where hardware bears on it |
| Hose, line, cable, belt | own mesh, ends terminate **on** a fitting or part | |
| Left/right twins | separate meshes, `_left` / `_right` | from one function with `sx = ±1` |

## 2. Joint recipes (each one was learned from a failed check)

**Bolted flange (cover on housing, caliper on bracket).** The two parts meet on a *flat* face at exactly the
same coordinate — no gap, no overlap. Give curved housings a flat flange ring for the fasteners to sit on.
Bolts go through the thinner part and thread 1.2 × d into the thicker one (`{ nut: false }`).

**Double-shear clevis (shock eye, link rod end, track bar).** Two plates whose normals are the bolt axis; the
eye/rod end between them with spacers that fill the gap; bolt + washer + washer + nut across. The bolt
axis is **perpendicular to the link**, never along it.

**Pivot bushing in a welded arm.** Arm leg stops at a sleeve and meets it square-on; the sleeve is shorter
(±22 mm) than the bushing (±26 mm) so washers bear on the bushing, not on the arm.

**Ball joint.** Cup ring welded in the arm; ball-joint body pressed through it and proud top and bottom;
tapered stud into the knuckle.

**Saddle / clamp (steering rack, sway bar).** The clamped tube must not sink into the structure below it.
Stand it on a saddle block whose bottom face is flat on the structure, with bolts either side of the tube.

**Pressed/captured fits** (bushing in sleeve, bearing in hub, hose on barb): model as an overlap of ≥ 0.3 mm.
**Welds**: overlap freely. **Everything else touches at a face** — no overlap.

## 3. Hardware library

`addons.hardware.fasten(add, name, seat, dir, d, grip, opts)` creates separate meshes
`bolt_<name>`, `washer_<name>` and (unless `{ nut: false }`) `washer_<name>_nut`, `nut_<name>`.

- `seat` — the point **on the clamped surface** under the head. Compute it from the part's own dimensions.
- `dir` — unit vector from the head into the joint.
- `d` — thread diameter (0.006 = M6 … 0.012 = M12). Head, washer and nut sizes follow from it.
- `grip` — total clamped thickness between head washer and nut washer (or to the threaded part).
- `opts.nut: false` — blind hole; the shank continues `opts.thread` (default 1.2 d) into the second part.

`addons.hardware.stud(add, name, p0, p1, d)` makes `stud_<name>` (wheel studs, dowels).

Wrap it once per model: `const F = (n, seat, dir, d, grip, o) => addons.hardware.fasten(add, n, seat, dir, d, grip, o);`

## 4. What the engine enforces (`"hardware"` in brief.json)

| Error | Meaning | Usual cause |
|---|---|---|
| `loose_hardware` | a bolt/washer/nut touches fewer than two parts | wrong `grip`, seat point not on the surface |
| `idle_fastener` | a bolt passes through no structural part | wrong position / axis |
| `buried_hardware` | a washer or nut is sunk > 0.5 mm into a part | something occupies the space where the hardware sits (tube running past a pivot, flange overlapping a neighbour, bolt axis along a link) — **fix the joint, not the washer** |
| `fastened` constraint fails | fewer than `min` fasteners touch both parts | bolt circle outside the mating part, shank too short |

Write one `fastened` constraint per bolted joint with the real bolt count, and one `contact` constraint per
pressed/welded/seated interface. Use `"tolerance": 0.0002` (0.2 mm) for assemblies: flat-on-flat mates
measure 0.000, curved mates need the 0.3 mm press overlap above.

## 5. Order of work

1. Hard points and axes (joint centres, bolt circles, mating planes) as named vectors/constants.
2. Structure between hard points; mating faces flat and coincident.
3. Captured parts (bushings, bearings, ball joints, rod ends with spacers).
4. Hardware with `fasten` — last, because it needs the final faces. Expect the audit to expose joints that
   cannot physically be assembled; redesign those joints.
5. Lines and hoses, routed with `no_intersect` constraints against everything they pass.
6. `tdx inspect` → check the `mates` count of each part: 0 or 1 on a non-terminal part means it is only
   hanging on by one contact.

## 6. Honest limits

Threads, knurling, weld beads on frames, gaskets and internal parts (pistons, gears, bearings' balls) are not
modelled unless the brief asks. Clearances are checked in one static pose only: suspension travel, steering
lock and rotating parts sweeping past neighbours are **not** verified. Say so in the delivery note.
