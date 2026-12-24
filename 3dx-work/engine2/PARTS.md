# PARTS — Isuzu 4JJ1-style tuned quad-turbo diesel (team build)

The single source of numbers. Engine coordinates everywhere: **x** right (+x = intake / plenum side, the
side visible in the hero view), **y** up, **z** front (pulleys at +z). Metres. Ground (sump bottom) y = 0.
Crank axis: x = 0, y = 0.25, along z. Cylinder centres along z: **0.20, 0.07, -0.06, -0.19** (cyl 1 → 4).

Reference: `refs/sheet.jpg` (6 views), crops `refs/iso.png` (**hero view — the one the judges see**),
`refs/front.png`, `refs/right.png` (their "right side" = camera at −x), `refs/left.png` (camera at +x),
`refs/rear.png`, `refs/top.png` (rotated: front at the bottom, −x at the left).
The drawing is an AI illustration and its views contradict each other. Lead's rulings:
- The hero view wins. It shows, on the +x side: a titanium charge pipe/plenum along the head, **a 4-into-1
  header set sweeping down and rearward to one open outlet**, an alternator low at the front, a deep finned
  sump, the bellhousing at the rear. Turbos sit on the −x side and top.
- So this engine has exhaust plumbing on **both** sides (bank A on −x feeding the turbos, bank B on +x as in
  the hero). It is drawing-faithful, not thermodynamically sensible. Do not "correct" it.
- 4 turbos (the sheet says QUAD-TURBO), all on the −x side / top. Label text: "ISUZU 3.0 Ddi 16V" and "4JJ1-TUNED".

Overall box the finished engine must stay inside: x −0.415 … 0.400, y 0 … 0.805, z −0.420 … 0.410.

## Fixed datums (nobody moves these)

| Datum | Value |
|---|---|
| Block | x ±0.170, y 0.150 … 0.500 (deck), z −0.270 … 0.250 |
| Block rear flange | ring about the crank axis, r 0.135 … 0.215, z −0.270 … −0.258 (bellhousing bolts to its rear face z = −0.270) |
| Head | x ±0.160, y 0.500 … 0.620, z −0.270 … 0.250; head gasket (own part): a visual band y 0.4985 … 0.5015 that overlaps block and head by 1.5 mm each, proud 3 mm on ±x and at the rear only, **flush at z = 0.250** (the timing cover mates there) |
| Pan rail | block bottom face y = 0.150; pan flange mates it; sump bottom y = 0 |
| Valve cover seat | head top face y = 0.620; cover footprint x ±0.145, z −0.265 … 0.245; cover top y ≈ 0.735, caps to ≤ 0.76 |
| Timing cover | mates block/head front face z = 0.250; its own front face is the plane **z = 0.315**; outline x ±0.165 for y 0.15 … 0.43, x ±0.150 for y 0.41 … 0.60 |
| Bellhousing | mates z = −0.270, flange r 0.215, body to z = −0.400, open rear showing flywheel + clutch |
| Engine mounts | on block sides, z −0.010 … 0.090, y 0.22 … 0.31, reaching x = ±0.245 |

## Interfaces between sections (exact coordinates both sides build to)

**Accessory drive (front_drive ↔ covers).** Everything in front of z = 0.315 belongs to front_drive.
Shafts/bosses may come out of the timing cover face. Belt plane z 0.328 … 0.348. Nothing beyond z = 0.410.
Crank pulley centre (0, 0.25), r 0.085. Alternator: **+x side low at the front** (hero), body axis along z at
(0.243, 0.33), r ≈ 0.065 (body x 0.178 … 0.308), z 0.17 … 0.31, bracketed and bolted to the block side (x = 0.170).
A second accessory (A/C or pump) at (−0.235, 0.40), r ≈ 0.055, z 0.15 … 0.31, bolted to the −x block side.
front_drive stays inside |x| ≤ 0.31, y 0.13 … 0.61 (**only y ≤ 0.51 where x < −0.16**: turbo T1 hangs above there),
z ≥ 0.15, and outside the block/cover solids. Cam caps / crank seal on the cover stop at z ≤ 0.320.

**Head ports.**
- Exhaust bank A (−x): four ports on the head face x = −0.160 at y = 0.555, z = cylinder centres.
- Header bank B (+x): four ports on the head face x = +0.160 at y = 0.545, z = cylinder centres.
- Intake stubs (+x): four on the head face x = +0.160 at y = 0.598, z = cylinder centres (r 0.016).

**Turbos** (section turbos owns all four; compressor wheel centre c, shaft along −z so the compressor inlet
faces the front, size s = compressor housing radius):

| | c (x, y, z) | s | turbine inlet flange F (faces down) | flange r | compressor outlet end E (end face faces +x) | turbine outlet O (faces −z) |
|---|---|---|---|---|---|---|
| T1 (big, front) | (−0.265, 0.630, 0.250) | 0.100 | (−0.265, 0.530, 0.180) | 0.030 | (−0.230, 0.554, 0.300) | (−0.265, 0.630, 0.145) |
| T2 | (−0.270, 0.660, 0.020) | 0.075 | (−0.270, 0.585, −0.033) | 0.030 | (−0.244, 0.603, 0.028) | (−0.270, 0.660, −0.059) |
| T3 | (−0.275, 0.655, −0.190) | 0.090 | (−0.275, 0.565, −0.253) | 0.030 | (−0.243, 0.587, −0.180) | (−0.275, 0.655, −0.2845) |
| T4 (small, high, inboard) | (−0.200, 0.725, −0.080) | 0.050 | (−0.200, 0.675, −0.115) | 0.0225 | (−0.182, 0.687, −0.075) | (−0.200, 0.725, −0.1325) |

Geometry of one turbo relative to c (a = distance along the shaft toward the rear):
- compressor housing: a **scroll** (snail shell, not a full cylinder), outer radius up to s, a −0.33 s … 0.12 s;
  inlet snout forward to **a = −0.50 s** (snout r 0.44 s, bore 0.30 s) — short, so the neighbour's downpipe can turn;
- centre cartridge a 0.10 s … 0.50 s, r 0.38 s;
- turbine housing: scroll, **outer radius 0.93 s**, a 0.46 s … 0.98 s; outlet snout to **a = 1.05 s** (r 0.40 s).
- Turbine centre = c + (0, 0, −0.70 s). **F is 1.00 s below the turbine centre**: the turbine inlet is a short
  neck down to a **flat flange, 8 mm thick, bottom face at F.y, radius as in the table, facing −y**.
- E: the compressor outlet stub is tangential at the bottom of the scroll, r 0.30 s, ending in a **flat face at
  E.x facing +x**. The turbo keeps its own solid out of the region x > E.x within 0.40 s of the stub axis.
  T1's stub angles forward so that E1 is at z = 0.300 (its pipe must clear the head front face z = 0.250).
- O: flat end of the turbine outlet snout, facing −z.

turbos also owns: V-band clamps on its own housings, compressor wheels visible in the inlets, actuators,
"wastegate_top" (purple) **on T2's turbine housing, within x −0.27 … −0.22, z −0.05 … −0.01, cap top at
y = 0.800 ± 0.005**, and braided oil feed/drain lines to the head/block.

**Exhaust (section exhaust owns both banks).**
- Bank A: flange plate on the head at x −0.160 … −0.172 (y 0.525 … 0.585, z −0.225 … 0.235), four runners, manifold, and
  a riser to each turbine inlet ending in a flange, 8 mm thick, that mates **flat against F** (top face at F.y, same
  radius as in the table). Runner 4 turns down inside x > −0.235 (T3's compressor scroll and the E3 pipe are outboard/above).
- Downpipes from each turbine outlet O (slip joint + V-band at O, pipe r ≈ 0.40 s) sweeping down and rearward to
  one collector, **open outlet A: end-face centre (−0.265, 0.200, −0.415), the plane z = −0.415, r 0.045, facing −z**.
  Only 0.086 m lies between O1 and T2's inlet and between O2 and T3's inlet: turn outboard/down immediately.
  The O4 pipe drops or rises (to y ≥ 0.76) at once; it cannot run straight back past T3.
- "wastegate_side" (purple) on a bank-A downpipe, sticking out to **x = −0.410** at y ≈ 0.50, z ≈ −0.12.
- Bank B (hero): flange plate on the head at x 0.160 … 0.172 (y 0.520 … 0.570), four primaries (r ≈ 0.019) sweeping
  out, down and rearward, 4-into-2-into-1, **open outlet B: end-face centre (0.330, 0.330, −0.300), r 0.040**, pointing
  rearward and slightly outward; a purple wastegate on the collector near (0.36, 0.47, −0.05); a gold valve
  near (0.36, 0.50, 0.10). Bank B stays below y = 0.572 (the plenum is above), outside x = 0.172, behind
  z = 0.13 unless above y 0.42 (alternator), and clear of the +x engine mount and oil filter.
- Weld beads, slip joints, V-bands, heat tint are exhaust's job. Outermost surface: x ≥ −0.415, x ≤ 0.400.

**Intake / charge air / fuel (section intake).**
- Plenum: titanium tube along z at **(0.300, 0.628)**, r 0.042, straight from z = −0.215 to z = 0.315 with the domed
  ends beyond that (to −0.240 and 0.340),
  blue heat-tint bands and hose clamps near both ends; purple blow-off valve horizontal on its outer side
  at z ≈ −0.03 reaching x ≤ 0.385.
- Four intake stubs from the plenum to the head ports at (0.160, 0.598, cyl z); their flange on the head is a strip
  y 0.577 … 0.619 with the bolts between the ports in z.
- Charge pipes: from each compressor outlet end face E (mate flat, coupler + two clamps) to the plenum.
  Route (centreline values): the E1 pipe runs forward (+z) first, to z ≥ 0.315, then up and across the front above
  the timing cover (centreline y 0.625 … 0.67, z 0.320 … 0.345) → plenum front. The E3 pipe rises at once to y ≥ 0.62.
  E2, E3, E4 merge and run over the −x edge of the valve cover (centreline y 0.70 … 0.74, x −0.17 … −0.15), drop behind
  the cover at z ≈ −0.300 and cross to the plenum rear. Keep clear of the F4 riser at (−0.200, ·, −0.115).
- Fuel rail on the +x head side below the intake stubs is NOT possible (header ports are there): put the rail
  on top of the intake stubs/valve-cover edge or omit it. Four injector lines to the valve cover are welcome.
- intake stays above y = 0.575 on the +x side (bank B is below; the plenum bottom is at 0.586).

**Covers & rear (section covers_rear).** Valve cover (silver cast, ribbed, raised lettering in a real font via
`kit.text`, four black injector/coil caps, blue oil filler cap at about (0.07, top, 0.18), perimeter bolts),
timing cover (teal cast, two-tier outline above, crank seal housing, purple cam caps at (±0.065, 0.545),
perimeter bolts into block/head), bellhousing (silver cast, ribbed, 8 bolts into the block's rear flange),
flywheel with ring gear, clutch cover with diaphragm fingers and 6 bolts, starter motor on the −x rear low
(x −0.26 … −0.17, y 0.12 … 0.25, body z −0.255 … −0.11, i.e. in FRONT of the block's rear flange ring) bolted to a
starter ear on the bellhousing flange (the ear and the nose hole are yours).
Keep clear: x beyond ±0.145 above y 0.62 belongs to turbos/intake; the −x outlet A passes at
(−0.265, 0.200) r 0.045 beside the bellhousing.

**Castings (section castings).** Block (teal cast: ribs, bosses, core plugs, deck/pan rails, rear flange), head
(teal cast, port faces flat at x = ±0.160), head gasket, deep finned sump (silver cast: front sump ~0.30 long
centred z ≈ −0.02, shallow tray to z −0.255 … 0.215, 0.28 wide, flange 0.33 wide, cooling fins, drain plug),
18 pan bolts, engine mounts both sides with rubber isolators and bolts, oil filter on the +x side low at the
rear (x ≤ 0.245, y 0.19 … 0.27, z −0.24 … −0.16), dipstick tube on the −x side at about (−0.185, top y ≤ 0.50, z 0.12).
Leave the port faces, the front face z = 0.250, the rear flange face z = −0.270 and the head top y = 0.620 flat
and clear: other sections bolt to them.

## Envelopes
See `envelopes.json` (build.py reports any part outside its section's boxes).

## Colours (use these material names so the finish shader matches)
`cast_block_teal` 0x18708A r0.5 m0.35 · `cast_alu_silver` 0xC9CCD1 r0.4 m0.85 · `cast_turbine_iron` 0x8A7A66 r0.55 m0.8 ·
`brushed_titanium` 0xA59D8F r0.35 m0.85 · `brushed_steel` 0x8D9096 r0.4 m0.9 · `anodized_purple` 0x8A3FD1 r0.35 m0.6 ·
`anodized_blue` 0x1B5FD0 r0.35 m0.6 · `anodized_gold` 0xC9A227 r0.35 m0.8 · `rubber_black` 0x151515 r0.8 m0 ·
`braid_line` 0x8F949A r0.5 m0.7 · `brushed_heat_tint` 0x5B4BD6 r0.3 m0.9 · hardware: default of `kit.fasten`.
