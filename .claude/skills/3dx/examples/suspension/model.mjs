// Front-left double-wishbone suspension corner of a tuned road car: 245/40R18 wheel, vented disc,
// multi-piston caliper, knuckle, upper/lower A-arms, coilover, tie rod and the chassis pick-up points.
// Metres. +X = outboard (wheel side), +Y up, +Z = front of car. Ground y = 0.
export default function build({ THREE, addons, params }) {
  const P = {
    tireR: 0.3265, tireW: 0.245, rimR: 0.2286, rimHalfW: 0.108,
    wheelX: 0.76,
    discR: 0.1775, discT: 0.032, discPlate: 0.010, discA: -0.045,
    hubR: 0.07, spokes: 10, lugs: 5, pcdR: 0.05715,
    armTube: 0.016, upperTube: 0.013,
    springR: 0.045, wireR: 0.006, coils: 7,
    ...params,
  };
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
  const { mergeGeometries } = addons.BufferGeometryUtils;
  const M = (color, roughness, metalness) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  const mat = {
    rubber: M(0x141414, 0.9, 0), alloy: M(0x2b2d31, 0.35, 0.9), steel: M(0x8d9096, 0.45, 0.9),
    iron: M(0x55585c, 0.6, 0.8), caliper: M(0xc8102e, 0.35, 0.3), pad: M(0x3a3632, 0.9, 0),
    arm: M(0x1d1e21, 0.5, 0.6), bushing: M(0xd4a017, 0.6, 0), spring: M(0x1e5fd0, 0.4, 0.4),
    damper: M(0xb8bcc2, 0.3, 0.9), chrome: M(0xe6e8ea, 0.1, 1), chassis: M(0x6a6f78, 0.7, 0.3),
    hose: M(0x101010, 0.8, 0),
  };
  const root = new THREE.Group();
  root.name = 'suspension_front_left';
  const add = (name, geo, material, extras = {}) => {
    const m = new THREE.Mesh(geo, material);
    m.name = name;
    m.userData = extras;
    root.add(m);
    return m;
  };

  // ---------- geometry helpers (all return geometry already placed in world space) ----------
  const cyl = (p, q, r, seg = 24) => {
    const d = q.clone().sub(p), len = d.length();
    const g = new THREE.CylinderGeometry(r, r, len, seg);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(V3(0, 1, 0), d.normalize()));
    g.translate((p.x + q.x) / 2, (p.y + q.y) / 2, (p.z + q.z) / 2);
    return g;
  };
  const box = (cx, cy, cz, sx, sy, sz) => new THREE.BoxGeometry(sx, sy, sz).translate(cx, cy, cz);
  const ball = (p, r) => new THREE.SphereGeometry(r, 24, 16).translate(p.x, p.y, p.z);
  const W = V3(P.wheelX, P.tireR, 0); // wheel centre; the axle is the X axis through W
  const ax = (a) => P.wheelX + a;     // axial coordinate a (outboard +) -> world x
  // closed solid of revolution about the axle from a closed (radius, axial) loop
  const lathe = (loop, seg = 96) => {
    const pts = [...loop].reverse().map(([r, a]) => new THREE.Vector2(r, a)); // order gives outward normals
    return new THREE.LatheGeometry(pts, seg).rotateZ(-Math.PI / 2).translate(W.x, W.y, W.z);
  };
  const ring = (rIn, rOut, a0, a1) => [[rIn, a1], [rOut, a1], [rOut, a0], [rIn, a0], [rIn, a1]];
  // tube along a curve with both ends capped, so it is a real closed solid
  const tube = (curve, tubular, r, radial = 12) => {
    const g = new THREE.TubeGeometry(curve, tubular, r, radial, false);
    const pos = g.getAttribute('position'), idx = Array.from(g.index.array);
    const verts = Array.from(pos.array), nrm = Array.from(g.getAttribute('normal').array), uv = Array.from(g.getAttribute('uv').array);
    const ringStart = (i) => i * (radial + 1);
    for (const [i, t, flip] of [[0, 0, false], [tubular, 1, true]]) {
      const c = curve.getPointAt(t), n = curve.getTangentAt(t).multiplyScalar(flip ? 1 : -1);
      const ci = verts.length / 3;
      verts.push(c.x, c.y, c.z); nrm.push(n.x, n.y, n.z); uv.push(0.5, 0.5);
      for (let k = 0; k < radial; k++) {
        const a = ringStart(i) + k, b = ringStart(i) + k + 1;
        if (flip) idx.push(ci, b, a); else idx.push(ci, a, b);
      }
    }
    const out = new THREE.BufferGeometry();
    out.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    out.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
    out.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    out.setIndex(idx);
    return out;
  };

  // ---------- wheel ----------
  const R = P.tireR, hw = P.tireW / 2, g = 0.007; // g = tread groove depth
  const tread = [];
  for (const c of [0.062, 0.021, -0.021, -0.062]) tread.push([R, c + 0.008], [R - g, c + 0.006], [R - g, c - 0.006], [R, c - 0.008]);
  add('tire', lathe([
    [P.rimR, 0.105], [0.29, hw], [0.314, hw - 0.005], [R - 0.004, hw - 0.02], [R, hw - 0.034],
    ...tread,
    [R, -hw + 0.034], [R - 0.004, -hw + 0.02], [0.314, -hw + 0.005], [0.29, -hw], [P.rimR, -0.105], [P.rimR, 0.105],
  ], 128), mat.rubber, { smooth: true });
  const rimIn = P.rimR - 0.0066; // barrel wall
  add('rim_barrel', lathe([
    [rimIn, P.rimHalfW], [P.rimR + 0.012, P.rimHalfW], [P.rimR + 0.012, P.rimHalfW - 0.008], [P.rimR, P.rimHalfW - 0.011],
    [P.rimR - 0.012, 0.03], [P.rimR - 0.012, -0.03],
    [P.rimR, -P.rimHalfW + 0.011], [P.rimR + 0.012, -P.rimHalfW + 0.008], [P.rimR + 0.012, -P.rimHalfW],
    [rimIn, -P.rimHalfW], [rimIn - 0.012, -0.03], [rimIn - 0.012, 0.03], [rimIn, P.rimHalfW],
  ], 128), mat.alloy, { smooth: true });
  const faceA = 0.06; // spoke plane (outboard of the caliper)
  add('wheel_center', lathe(ring(0.028, 0.078, faceA - 0.015, faceA + 0.015), 64), mat.alloy, { bevel: 0.002 });
  add('center_cap', lathe([[0, faceA + 0.024], [0.02, faceA + 0.024], [0.029, faceA + 0.02], [0.029, faceA + 0.012], [0, faceA + 0.012]], 48), mat.chrome);
  for (let i = 0; i < P.spokes; i++) {
    const phi = (i / P.spokes) * Math.PI * 2, r0 = 0.074, r1 = rimIn - 0.004; // 3 mm into the barrel wall at the spoke plane
    // tapered twin-rib spoke: wide at the hub, slim at the barrel
    const s = new THREE.CylinderGeometry(0.011, 0.019, r1 - r0, 4, 1).rotateY(Math.PI / 4).scale(0.8, 1, 1.25)
      .translate(0, r0 + (r1 - r0) / 2, 0).rotateX(phi).translate(ax(faceA), W.y, 0);
    add(`spoke_${i + 1}`, s, mat.alloy, { bevel: 0.0015 });
  }
  for (let i = 0; i < P.lugs; i++) {
    const phi = (i / P.lugs) * Math.PI * 2 + 0.3;
    const y = W.y + P.pcdR * Math.cos(phi), z = P.pcdR * Math.sin(phi);
    add(`lug_nut_${i + 1}`, cyl(V3(ax(faceA + 0.013), y, z), V3(ax(faceA + 0.032), y, z), 0.0095, 6), mat.chrome);
  }

  // ---------- hub + brake ----------
  add('hub', cyl(V3(ax(-0.075), W.y, 0), V3(ax(faceA - 0.014), W.y, 0), P.hubR, 48), mat.steel);
  const dA0 = P.discA - P.discT / 2, dA1 = P.discA + P.discT / 2;
  const discParts = [
    lathe(ring(0.098, P.discR, dA0, dA0 + P.discPlate)),               // inboard friction plate
    lathe(ring(0.098, P.discR, dA1 - P.discPlate, dA1)),               // outboard friction plate
    lathe(ring(P.hubR - 0.002, 0.104, dA1 - P.discPlate, dA1 + 0.004)), // hat flange onto the hub
  ];
  for (let i = 0; i < 36; i++) { // cooling vanes between the plates
    const phi = (i / 36) * Math.PI * 2;
    discParts.push(new THREE.BoxGeometry(P.discT - 2 * P.discPlate + 0.002, 0.07, 0.005)
      .translate(0, 0.137, 0).rotateX(phi).translate(ax(P.discA), W.y, 0));
  }
  add('brake_disc', mergeGeometries(discParts), mat.iron);

  // caliper sits at the front (+Z) of the disc. local: axial = x, tangential = y, radial = z
  const padT = 0.011, gap = 0.0006;
  const cz = 0.150, ch = 0.17;
  const inA1 = dA0 - gap - padT, outA0 = dA1 + gap + padT; // faces of the caliper halves behind the pads
  add('caliper', mergeGeometries([
    box(ax(inA1 - 0.012), W.y, cz, 0.024, ch, 0.08),            // inboard half
    box(ax(outA0 + 0.012), W.y, cz, 0.024, ch, 0.08),           // outboard half
    box(ax((inA1 - 0.024 + outA0 + 0.024) / 2), W.y + 0.055, 0.1885, outA0 - inA1 + 0.048, 0.03, 0.013), // bridge over the disc
    box(ax((inA1 - 0.024 + outA0 + 0.024) / 2), W.y - 0.055, 0.1885, outA0 - inA1 + 0.048, 0.03, 0.013),
  ]), mat.caliper, { bevel: 0.002 });
  add('brake_pad_inner', box(ax(dA0 - gap - padT / 2), W.y, 0.146, padT, 0.12, 0.058), mat.pad);
  add('brake_pad_outer', box(ax(dA1 + gap + padT / 2), W.y, 0.146, padT, 0.12, 0.058), mat.pad);
  for (let i = 0; i < 3; i++) { // piston bores visible on the outboard half
    const y = W.y + (i - 1) * 0.05;
    add(`caliper_piston_${i + 1}`, cyl(V3(ax(outA0 + 0.023), y, cz), V3(ax(outA0 + 0.028), y, cz), 0.017, 24), mat.caliper);
  }

  // ---------- hard points ----------
  const LBJ = V3(ax(-0.135), 0.17, 0), UBJ = V3(ax(-0.135), 0.485, 0);   // ball joints
  const TRE = V3(ax(-0.135), W.y - 0.02, -0.14);                         // outer tie-rod end
  const LF = V3(0.36, 0.20, 0.17), LR = V3(0.36, 0.20, -0.19);           // lower arm chassis pivots
  const UF = V3(0.42, 0.50, 0.21), UR = V3(0.42, 0.50, -0.21); // wide base: the spring passes between the legs           // upper arm chassis pivots
  const CT = V3(0.47, 0.72, 0);                                          // coilover top mount

  // ---------- knuckle (upright) ----------
  const kx = ax(-0.095);
  add('knuckle', mergeGeometries([
    box(kx, W.y, 0, 0.044, 0.15, 0.10),                                   // bearing carrier
    cyl(V3(kx, W.y + 0.06, 0), UBJ.clone().add(V3(0, -0.012, 0)), 0.02, 16),  // upper neck
    cyl(V3(kx, W.y - 0.06, 0), LBJ.clone().add(V3(0, 0.012, 0)), 0.022, 16),  // lower neck
    cyl(V3(kx, W.y - 0.02, -0.04), TRE.clone().add(V3(0, 0, 0.012)), 0.014, 16), // steering arm
    box(kx, W.y, 0.085, 0.03, 0.09, 0.075),                               // caliper bracket
  ]), mat.iron, { bevel: 0.002 });
  add('ball_joint_lower', ball(LBJ, 0.02), mat.steel);
  add('ball_joint_upper', ball(UBJ, 0.018), mat.steel);
  add('tie_rod_end', ball(TRE, 0.016), mat.steel);

  // ---------- control arms ----------
  const lerp = (a, b, t) => a.clone().lerp(b, t);
  const CLf = lerp(LBJ, LF, 0.32), CLr = lerp(LBJ, LR, 0.32);            // coilover cross-pin on the lower arm
  const CL = lerp(CLf, CLr, 0.5);
  add('lower_arm', mergeGeometries([
    cyl(LBJ, LF, P.armTube), cyl(LBJ, LR, P.armTube),
    cyl(lerp(LBJ, LF, 0.7), lerp(LBJ, LR, 0.7), P.armTube * 0.8),         // brace
    cyl(CLf, CLr, 0.012),                                                 // coilover pin
    ball(LBJ, 0.027),                                                     // ball-joint socket
  ]), mat.arm);
  add('upper_arm', mergeGeometries([
    cyl(UBJ, UF, P.upperTube), cyl(UBJ, UR, P.upperTube),
    cyl(lerp(UBJ, UF, 0.92), lerp(UBJ, UR, 0.92), P.upperTube * 0.8), // brace kept inboard of the spring
    ball(UBJ, 0.024),
  ]), mat.arm);
  const pivots = [['lower_front', LF, 0.027], ['lower_rear', LR, 0.027], ['upper_front', UF, 0.022], ['upper_rear', UR, 0.022]];
  for (const [n, p, r] of pivots) {
    add(`bushing_${n}`, cyl(V3(p.x, p.y, p.z - 0.026), V3(p.x, p.y, p.z + 0.026), r, 24), mat.bushing);
    add(`pivot_bolt_${n}`, cyl(V3(p.x, p.y, p.z - 0.04), V3(p.x, p.y, p.z + 0.04), 0.007, 6), mat.chrome);
  }

  // ---------- coilover ----------
  const axis = CT.clone().sub(CL), L = axis.length(), u = axis.clone().normalize();
  const at = (s) => CL.clone().addScaledVector(u, s * L);
  add('coilover_lower_eye', cyl(V3(CL.x, CL.y, CL.z - 0.022), V3(CL.x, CL.y, CL.z + 0.022), 0.02, 24), mat.damper);
  add('damper_body', cyl(at(0.02), at(0.60), 0.025, 32), mat.damper);
  add('damper_rod', cyl(at(0.59), at(1.0), 0.008, 16), mat.chrome);
  const sp0 = 0.40, sp1 = 0.93;
  add('spring_perch_lower', cyl(at(sp0 - 0.022), at(sp0 - 0.008), P.springR + 0.012, 32), mat.damper);
  add('spring_perch_upper', cyl(at(sp1 + 0.008), at(sp1 + 0.022), P.springR + 0.012, 32), mat.damper);
  // helix around the damper axis; perches sit flush against the first and last coil
  const e1 = V3(0, 0, 1), e2 = u.clone().cross(e1).normalize();
  class Helix extends THREE.Curve {
    getPoint(t, target = new THREE.Vector3()) {
      const a = t * P.coils * Math.PI * 2;
      const s0 = sp0 - 0.008 + P.wireR / L, s1 = sp1 + 0.008 - P.wireR / L;
      return target.copy(at(s0 + (s1 - s0) * t)).addScaledVector(e1, Math.cos(a) * P.springR).addScaledVector(e2, Math.sin(a) * P.springR);
    }
  }
  add('spring', tube(new Helix(), P.coils * 48, P.wireR, 10), mat.spring);
  add('top_mount', cyl(V3(CT.x, CT.y - 0.004, 0), V3(CT.x, CT.y + 0.015, 0), 0.06, 32), mat.steel);

  // ---------- steering ----------
  const TRI = V3(0.37, 0.30, -0.14);
  add('tie_rod', cyl(TRE, TRI, 0.008, 16), mat.steel);
  add('steering_rack', cyl(V3(0.26, TRI.y, TRI.z), V3(TRI.x + 0.005, TRI.y, TRI.z), 0.026, 24), mat.chassis);

  // ---------- chassis pick-ups (what everything bolts to) ----------
  add('subframe_rail', box(0.28, 0.20, -0.01, 0.06, 0.12, 0.50), mat.chassis, { bevel: 0.004 });
  add('inner_fender', box(0.2975, 0.5, 0, 0.025, 0.48, 0.52), mat.chassis);
  add('strut_tower_top', box(0.43, CT.y + 0.0225, 0, 0.24, 0.015, 0.16), mat.chassis);
  for (const [n, p, r] of pivots) {
    const x0 = 0.31, x1 = p.x - r + 0.004; // bracket reaches from the chassis face to the bushing
    add(`bracket_${n}`, box((x0 + x1) / 2, p.y, p.z, x1 - x0, r * 2.4, 0.06), mat.chassis);
  }
  // flexible brake hose from the caliper to the hard-line tab on the fender
  const hose = new THREE.CatmullRomCurve3([
    V3(ax(inA1 - 0.022), W.y + 0.02, 0.15), V3(0.60, 0.35, 0.21), V3(0.46, 0.39, 0.21), V3(0.312, 0.42, 0.18),
  ]);
  add('brake_hose', tube(hose, 48, 0.005, 8), mat.hose);
  return root;
}
