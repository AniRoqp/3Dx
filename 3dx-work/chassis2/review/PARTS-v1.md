# PARTS — custom drag/street truck rolling chassis (team build)

The single source of numbers. Model coordinates everywhere: **x** right (parts named `_left` are at x < 0,
`_right` at x > 0), **y** up, **z** front. Metres. y = 0 is the road (tyres are NOT modelled; the reference
shows none). The model is exactly **mirror-symmetric about x = 0** except: track bar, steering pinion/shaft
(right), surge tank / fuel line (right), brake hard line (left), shifter.

Reference: `refs/sheet.jpg` (six annotated views). Crops: `refs/iso.png` (whole chassis — the hero view),
`refs/front_view.png`, `refs/front_3q_detail.png` (front corner close-up), `refs/rear_3q.png`,
`refs/rear_view.png`, `refs/plan.png` (seen from below, front at the top). The captions name the features that
must exist. Scale is not given: anchored to 1.62 m over the wheel studs.

Overall box: x −0.83 … 0.83, y 0.14 … 1.06, z −2.14 … 1.90. Nothing hangs below y = 0.14 (the brake discs' lowest point).

## Global datums

| Datum | Value |
|---|---|
| Front axle line | z = **1.300**; rear axle line z = **−1.200**; hub height y = **0.330** |
| Hub wheel-mounting face | plane \|x\| = **0.780** (outboard face of the hub flange), flange r 0.078, centre pilot r 0.035 to \|x\| 0.795, 5 wheel studs M12 on a r 0.057 circle sticking out to \|x\| = 0.820 |
| Frame rail | box section 0.060 wide (x) × 0.100 tall (y), 4 mm wall look. Centreline per side (x sign ±): (0.36, 0.40, 1.85) → (0.36, 0.40, 0.95) → (0.44, 0.40, 0.55) → (0.44, 0.40, −0.65) → (0.40, 0.58, −1.00) → (0.40, 0.58, −2.05). So: top face y 0.45 / bottom 0.35 on the low run; top 0.63 / bottom 0.53 on the rear kick-up; inner face \|x\| = 0.33 (front horns), 0.41 (middle), 0.37 (rear); outer face 0.39 / 0.47 / 0.43 |
| Crossmembers (frame) | front z 1.82 (y 0.40); gearbox z 0.45, **dropped**: beam y 0.215 … 0.265 between uprights at \|x\| 0.44; mid z −0.65: round tube r 0.025 at y 0.40 with a hump to y 0.495 over the driveshaft (\|x\| < 0.20); kick-up z −1.00 (y 0.58); rear z −2.03 (y 0.58) |
| Front subframe (frame) | box x ±0.380, y 0.240 … 0.300, z 1.090 … 1.510, hung from the rails by uprights; **top face y = 0.300 is flat** |
| Back-half cage (frame) | round tube r 0.022. Main hoop at z −0.72: legs from the rails (\|x\| 0.44, y 0.45) to (\|x\| 0.40, y 1.02), top bar across. Rear hoop at z −1.42: legs from (\|x\| 0.40, y 0.63) to (\|x\| 0.38, y 0.95), top bar across. Top bars joining the hoops, rear stays to the rail ends, forward braces to the rails at z −0.05, diagonals |
| Gearbox axis | x = 0, y = 0.430, along z |

## Interfaces (both sides build to these exactly)

Convention for every **clevis**: two parallel plates owned by the structure side; the captured part (bushing
sleeve, rod end + spacers, shock eye) fills the gap exactly; one bolt through, owned by the captured part's
section, made with `kit.fasten` (head washer on one plate's outer face, nut washer on the other's).

### Frame ↔ front suspension
| Point | Coordinates (right side; mirror for left) | Clevis |
|---|---|---|
| Lower arm front pivot LF | (0.405, 0.270, 1.470) | plates normal to z, inner faces at z ±0.027 from the point, 6 mm thick, bolt M12 along z |
| Lower arm rear pivot LR | (0.405, 0.270, 1.110) | same |
| Upper arm front pivot UF | (0.455, 0.520, 1.510) | same; tabs on a bracket standing on the rail top (y 0.45) |
| Upper arm rear pivot UR | (0.455, 0.520, 1.090) | same |
| Coilover top CT | (0.475, 0.750, 1.300) | shock tower on the rail; tabs normal to z, inner faces z ±0.020, 7 mm thick, bolt M12 along z |

Frame owns the tabs/towers (welded to subframe/rails). Front suspension owns: bushings (sleeve width 0.054),
arms, ball joints, knuckles, hubs + studs, coilovers, and all the bolts above.
Front suspension's own hard points: lower ball joint LBJ (0.625, 0.200, 1.300), upper UBJ (0.625, 0.500, 1.300),
coilover lower mount on a cross pin of the lower arm at CL (0.550, 0.224, 1.297) (eye width 0.040, axis along z).
Upper arm is U-shaped (no brace): the coilover passes between its legs.

### Front suspension ↔ front brakes & steering
| Interface | Numbers |
|---|---|
| Brake disc on hub | disc hat mounting face mates the hub face \|x\| = 0.780 (hat slips over the studs: 5 holes r 0.0065 on r 0.057; centre bore r 0.0355). Friction ring \|x\| 0.699 … 0.731, r 0.105 … 0.190 (front) |
| Caliper on knuckle | knuckle has a caliper ear whose **outboard face is the plane \|x\| = 0.6634**, covering y 0.285 … 0.375, z 1.075 … 1.245, 20 mm thick (inboard face 0.6434). Caliper (brakes) sits behind the axle, centred z = 1.140, its inboard face on 0.6634. Two M10 bolts along x from the ear's inboard face at (y 0.300 and 0.360, z 1.150), blind into the caliper |
| Tie rod end on knuckle | steering arm boss at TRE (0.625, 0.335, 1.440): a vertical bore r 0.008, boss r 0.016, flat top face y = 0.347 and bottom face y = 0.323. Tie rod end (steering) drops its stud through from the top; nut + washer on the bottom face |
| Sway bar link on lower arm | lower arm front leg carries a welded tab: plate normal to x, 5 mm thick centred on \|x\| = 0.500, hole centre (0.500, 0.262, 1.397). Link (steering section) bolts there (M8 along x) and runs up to the sway bar end at (0.500, 0.372, 1.400) |

### Frame ↔ front brakes & steering
| Interface | Numbers |
|---|---|
| Steering rack | rack housing axis along x at y = 0.335, z = 1.440, housing r 0.026 for \|x\| ≤ 0.250; inner tie-rod joints at \|x\| = 0.360. Two saddle blocks (steering) at x = ±0.160 stand flat on the subframe top y = 0.300; each bolted down with 2 × M8 (at z 1.440 ± 0.036), blind into the subframe |
| Steering shaft | pinion on the right at x ≈ 0.12–0.14; shaft rises to a support bearing on a frame post at (0.300, 0.620, 0.980) (frame owns the post and a flat pad there; steering owns the bearing block bolted to it) |
| Sway bar | bar r 0.012 across the front at y 0.330, z 1.710, arms back to the link ends. Bushing blocks (steering) bolt up against the rail-horn bottom face y = 0.350 at x = ±0.360, z 1.710 (2 × M8 each at z 1.710 ± 0.028, blind into the rail) |
| Front brake hose | from the caliper to a frame tab on the rail outer face at (0.390, 0.410, 1.010): frame owns a small tab (plate normal to x, outer face \|x\| = 0.395); brakes owns the bulkhead fitting through it |

### Frame ↔ driveline
| Interface | Numbers |
|---|---|
| Mid-plate | plate (driveline) z 0.956 … 0.968, x ±0.325, y 0.240 … 0.640. Frame owns four tabs (angle brackets on the rail inner faces) whose **front faces are the plane z = 0.956**, each covering \|x\| 0.270 … 0.330; two per side centred y 0.380 and 0.440. Bolts (driveline) M10 along −z from the plate front face at (±0.300, 0.380) and (±0.300, 0.440), with nuts behind the tabs (tab thickness 8 mm) |
| Gearbox mount | gearbox crossmember top face y = 0.265 (flat pad \|x\| ≤ 0.080 at z 0.450). Rubber mount (driveline) sits on it; 2 × M10 from below at (±0.040, 0.215, 0.450) up through the beam into the mount |
| Driveshaft loop | frame ring r 0.085 (bar r 0.012) around the shaft at z = −0.250; shaft centre there is y ≈ 0.404, shaft r 0.045 |

Driveline's own points: bellhousing front face mates the plate rear face z = 0.956 (r ≤ 0.205, bolted through the
plate, 8 × M10 on r 0.185); gearbox to z 0.30; tailhousing to z 0.10; front U-joint centre (0, 0.430, 0.075);
**rear U-joint centre (0, 0.340, −0.987)**; shaft tube r 0.045 between them.

### Driveline ↔ rear axle
Pinion flange (axle section): flat front face at **z = −1.000**, r 0.045, centre (0, 0.340). Driveline's rear
U-joint yoke flange mates it (4 × M8 on r 0.032, bolts owned by driveline).

### Rear axle (its own points) and rear axle ↔ rear suspension
Axle centre (0, 0.330, −1.200). Tubes r 0.042 to \|x\| = 0.700; centre section r ≤ 0.172, from z −1.285 (cover
flange face) to z −1.100, pinion snout forward to the flange at z −1.000; billet diff cover to z −1.330,
10 bolts. Hubs/studs as the global datum. Rear discs r 0.090 … 0.170, friction ring \|x\| 0.703 … 0.731, hat on the
hub face 0.780. Rear calipers behind the axle (centre z −1.340) on brackets welded to the tube ends. The rear axle section
owns hubs, discs, calipers, pads and their bolts.

| Point | Coordinates (right; mirror for left unless noted) | Structure side (axle section owns, welded to the axle) |
|---|---|---|
| Lower link, axle end LA | (0.450, 0.250, −1.150) | clevis plates normal to x, inner faces x ±0.021 from the point, 8 mm thick |
| Upper link, axle end UA | (0.300, 0.445, −1.180) | same |
| Shock lower SL | (0.565, 0.275, −1.300) | clevis normal to x, inner faces ±0.020, 7 mm |
| Track bar axle end PA | (**−0.500**, 0.415, −1.360) — left side only | clevis normal to z, inner faces ±0.020, 7 mm |
| Rear ARB bushing blocks | bar axis along x at y 0.220, z −1.370 | two drop brackets at x = ±0.220 with a **flat bottom face y = 0.243**, covering z −1.405 … −1.335, \|x\| 0.195 … 0.245; blocks (rear suspension) bolt up to it with 2 × M8 at z −1.370 ± 0.024 |
| Wheelie-bar brackets | \|x\| 0.33 … 0.36 behind/below the tube | axle section, free end with a cross pin |

Rear suspension owns links, rod ends with spacers, coilovers, track bar, ARB, hoses and all the bolts.

### Frame ↔ rear suspension
| Point | Coordinates (right; mirror unless noted) | Frame side |
|---|---|---|
| Lower link, frame end LFp | (0.440, 0.305, −0.550) | clevis hanging under the rail (bottom y 0.35), plates normal to x, inner faces ±0.021, 8 mm |
| Upper link, frame end UFp | (0.360, 0.475, −0.690) | clevis on the mid crossmember, same |
| Shock upper ST | (0.505, 0.860, −1.310) | outrigger from the rear hoop corner; tabs normal to x, inner faces ±0.020, 7 mm |
| Track bar frame end PF | (**+0.375**, 0.470, −1.360) — right side only | clevis normal to z hanging under the kicked-up rail (bottom y 0.53), inner faces ±0.020, 7 mm |
| ARB end link top | (0.385, 0.515, −1.020) | tab under the rail: plate normal to x, 5 mm, centred x 0.385, hole at that point |
| Reservoir | (0.392, 0.800, −1.465) | none: reservoir clamps (rear suspension) grip the rear hoop leg, r 0.022 |
| Rear brake hose | frame tab on the rail inner face at (0.370, 0.550, −1.120): plate normal to x, inner face \|x\| = 0.365 | rear suspension owns hose + fitting |

Rear coilover: lower eye at SL, upper eye at ST (eye width 0.040, axis along x). ARB: bar ends run forward as
arms to (±0.385, 0.265, −1.020) where the links start. Track bar: straight bar PA → PF, r 0.014, behind the diff cover.

### Frame ↔ exhaust & fuel, driveline ↔ exhaust
| Interface | Numbers |
|---|---|
| Exhaust at the mid-plate | plate (driveline) has two holes r 0.037 at (±0.270, 0.300). Exhaust flanges (hex/triangular, 12 mm thick) sit on the plate **rear face z = 0.956**; 3 × M8 on a r 0.047 circle through flange and plate, nuts on the plate front face. Pipes r 0.036 start at the flange |
| Exhaust route | each pipe runs back inside the rails at \|x\| ≈ 0.255–0.27, y ≈ 0.29–0.31 (over the dropped gearbox crossmember: stay above y 0.275 at z 0.45 ± 0.04; under the hourglass braces, which are at y 0.40 r 0.02), muffler r ≤ 0.062 between z −0.14 and −0.56, turn-out ending before the axle at about (±0.36, 0.215, −0.94) |
| Exhaust hangers | frame tab on the rail inner face at (0.410, 0.365, −0.350): plate normal to z, 5 mm, hole r 0.005 at that point; exhaust owns the rubber isolator + rod |
| Fuel cell cradle | frame owns two cross beams whose **top faces are y = 0.575** at z −1.600 and −1.900 (30 mm wide in z), spanning the rails, plus side stops at \|x\| = 0.262. Cell (exhaust_fuel): x ±0.260, y 0.575 … 0.815, z −1.940 … −1.560, sits on the beams; two straps over it bolted down to the beams at their ends (\|x\| 0.12, bolts M8 down into the beams at z −1.600 and −1.900) |
| Surge tank | stands on the front cradle beam at (0.325, 0.575, −1.620), r 0.040 |
| Lines | fuel line along the right rail inner/top edge, brake hard line along the left; P-clips screwed to the rail (owner of the line owns the clips) |

Frame also owns: hourglass bracing (tubes r 0.020 at y 0.40 from the rails at z 0.50 and −0.62 to the loop
mounts at \|x\| 0.145, z −0.25), parachute mount on the rear crossmember, gussets and fish-plates at every welded
joint, body mounts, and all tabs listed above.

## Sections and envelopes
See `envelopes.json`. Sections interleave, so the boxes are loose: the real rule is **build only your own
parts, to the interface numbers, and intersect nothing that belongs to someone else**.

## Colours (material names drive the finish shader)
`cast_frame_black` 0x2B2E33 r0.55 m0.6 (painted frame) · `brushed_tube_grey` 0x555A61 r0.5 m0.75 (cage) ·
`brushed_arm_purple` 0x5A4FC0 r0.35 m0.8 (tubular arms, links, track bar) · `brushed_billet` 0xC5C9CF r0.3 m0.9 ·
`brushed_steel` 0x8D9096 r0.45 m0.9 · `cast_iron_disc` 0x55585C r0.6 m0.8 · `caliper_red` 0xC8102E r0.35 m0.3 ·
`rubber_black` 0x141414 r0.85 m0 · `rubber_pad` 0x3A3632 r0.9 m0 · `anodized_shock_blue` 0x1F6FD0 r0.3 m0.7 ·
`brushed_spring_dark` 0x23252B r0.5 m0.5 · `brushed_chrome` 0xE6E8EA r0.12 m1 · `poly_bushing_yellow` 0xD4A017 r0.6 m0 ·
`carbon_shaft` 0x17181A r0.35 m0.3 · `cast_alu_silver` 0xB9BDC3 r0.4 m0.85 · `brushed_exhaust_titanium` 0x9A9488 r0.4 m0.85 ·
`brushed_heat_tint` 0x5B4BD6 r0.3 m0.9 · `braid_line` 0x8F949A r0.5 m0.7 · `anodized_blue` 0x1B5FD0 r0.35 m0.6 · hardware: default of `kit.fasten`.
