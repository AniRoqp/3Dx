// Drag/street truck rolling chassis from the reference sheet refs/sheet.jpg:
// ladder frame with hourglass bracing and tubular back-half, double-wishbone front suspension with
// coilovers and 6-piston brakes, rack-and-pinion steering, front sway bar, gearbox behind a mid-plate,
// carbon driveshaft with safety loop, 9-inch style rear axle on a 4-link with track bar, rear coilovers with
// remote reservoirs, rear anti-roll bar, twin exhaust, fuel cell + surge tank, wheelie-bar and parachute mounts.
// Metres. +Z = front of vehicle, +Y up, +X = vehicle's left seen from the front (viewer's right in the front view).
// Parts are named *_left for x < 0 and *_right for x > 0. No wheels/tyres (the reference shows none).
export default function build({ THREE, addons, params }) {
  const P = {
    frontZ: 1.30, rearZ: -1.20, hubY: 0.33, hubX: 0.78,       // axle centres, hub face half-track
    railY: 0.40, railH: 0.10, railW: 0.06,
    ...params,
  };
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
  const { mergeGeometries } = addons.BufferGeometryUtils;
  const M = (color, roughness, metalness) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  const mat = {
    frame: M(0x3d4147, 0.55, 0.7), tube: M(0x555a61, 0.5, 0.75), arm: M(0x5a4fc0, 0.35, 0.8), steel: M(0x8d9096, 0.45, 0.9),
    iron: M(0x55585c, 0.6, 0.8), red: M(0xc8102e, 0.35, 0.3), pad: M(0x3a3632, 0.9, 0), billet: M(0xc5c9cf, 0.3, 0.9),
    shock: M(0x1f6fd0, 0.3, 0.7), spring: M(0x23252b, 0.5, 0.5), chrome: M(0xe6e8ea, 0.12, 1), poly: M(0xd4a017, 0.6, 0),
    carbon: M(0x17181a, 0.35, 0.3), alu: M(0xb9bdc3, 0.4, 0.85), blue: M(0x1b5fd0, 0.35, 0.6), black: M(0x141414, 0.85, 0),
    exhaust: M(0x9a9488, 0.4, 0.85), braid: M(0x8f949a, 0.5, 0.7),
  };
  const root = new THREE.Group();
  root.name = 'rolling_chassis';
  const add = (name, geo, material, extras = {}) => { const m = new THREE.Mesh(geo, material); m.name = name; m.userData = extras; root.add(m); return m; };
  const side = (sx) => (sx < 0 ? 'left' : 'right');
  const F = (name, seat, dir, d, grip, opts) => addons.hardware.fasten(add, name, seat, dir, d, grip, opts); // separate bolt_/washer_/nut_ meshes

  // ---------- helpers ----------
  const Y = V3(0, 1, 0), FWD = V3(0, 0, 1), XA = V3(1, 0, 0);
  const merge = (arr) => mergeGeometries(arr.map((g) => (g.index ? g.toNonIndexed() : g)));
  const cyl = (p, q, r, seg = 20) => {
    const d = q.clone().sub(p), len = d.length();
    const g = new THREE.CylinderGeometry(r, r, len, seg);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(Y, d.normalize()));
    return g.translate((p.x + q.x) / 2, (p.y + q.y) / 2, (p.z + q.z) / 2);
  };
  const box = (cx, cy, cz, sx, sy, sz) => new THREE.BoxGeometry(sx, sy, sz).translate(cx, cy, cz);
  const ball = (p, r) => new THREE.SphereGeometry(r, 20, 14).translate(p.x, p.y, p.z);
  // rectangular beam from p to q (w across, h vertical), ends extended by half a width so joints overlap
  const beam = (p, q, w, h) => {
    const d = q.clone().sub(p), len = d.length() + w;
    const g = new THREE.BoxGeometry(w, h, len);
    const zAxis = d.clone().normalize(), xAxis = new THREE.Vector3().crossVectors(Y, zAxis).normalize(), yAxis = new THREE.Vector3().crossVectors(zAxis, xAxis);
    g.applyMatrix4(new THREE.Matrix4().makeBasis(xAxis, yAxis, zAxis));
    return g.translate((p.x + q.x) / 2, (p.y + q.y) / 2, (p.z + q.z) / 2);
  };
  const lathe = (loop, o, axis, seg = 48) => {
    let area = 0;
    for (let i = 0; i < loop.length; i++) { const [r0, a0] = loop[i], [r1, a1] = loop[(i + 1) % loop.length]; area += r0 * a1 - r1 * a0; }
    const pts = (area < 0 ? [...loop].reverse() : loop).map(([r, a]) => new THREE.Vector2(r, a));
    const g = new THREE.LatheGeometry(pts, seg);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(Y, axis.clone().normalize()));
    return g.translate(o.x, o.y, o.z);
  };
  const ring = (rIn, rOut, a0, a1) => [[rIn, a1], [rOut, a1], [rOut, a0], [rIn, a0], [rIn, a1]];
  const tube = (pts, r, radial = 12, tubular = 0, curveType = 'centripetal') => {
    const curve = pts.isCurve ? pts : new THREE.CatmullRomCurve3(pts, false, curveType);
    const n = tubular || Math.max(8, Math.round(curve.getLength() / 0.015));
    const g = new THREE.TubeGeometry(curve, n, r, radial, false);
    const idx = Array.from(g.index.array), verts = Array.from(g.getAttribute('position').array);
    const nrm = Array.from(g.getAttribute('normal').array), uv = Array.from(g.getAttribute('uv').array);
    for (const [i, t, end] of [[0, 0, false], [n, 1, true]]) {
      const c = curve.getPointAt(t), d = curve.getTangentAt(t).multiplyScalar(end ? 1 : -1), ci = verts.length / 3;
      verts.push(c.x, c.y, c.z); nrm.push(d.x, d.y, d.z); uv.push(0.5, 0.5);
      for (let k = 0; k < radial; k++) { const a = i * (radial + 1) + k, b = a + 1; if (end) idx.push(ci, b, a); else idx.push(ci, a, b); }
    }
    const out = new THREE.BufferGeometry();
    out.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    out.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
    out.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    out.setIndex(idx);
    return out;
  };
  // coil spring between two points along an axis
  const coil = (p, q, radius, wire, coils) => {
    const u = q.clone().sub(p), L = u.length(); u.normalize();
    const e1 = new THREE.Vector3().crossVectors(u, Math.abs(u.z) < 0.9 ? FWD : XA).normalize(), e2 = new THREE.Vector3().crossVectors(u, e1);
    class Helix extends THREE.Curve {
      getPoint(t, target = new THREE.Vector3()) {
        const a = t * coils * Math.PI * 2;
        return target.copy(p).addScaledVector(u, 0.75 * wire + (L - 1.5 * wire) * t).addScaledVector(e1, Math.cos(a) * radius).addScaledVector(e2, Math.sin(a) * radius);
      }
    }
    const h = new Helix(); h.isCurve = true;
    return tube(h, wire, 8, coils * 40);
  };
  // coilover between a lower eye point and a top mount point; returns nothing, adds parts with a name prefix
  const coilover = (prefix, lo, hi, sc = 1, eye = null) => {
    const u = hi.clone().sub(lo), L = u.length(); u.normalize();
    const at = (s) => lo.clone().addScaledVector(u, s * L);
    const eyeAxis = eye || FWD;
    add(`${prefix}_lower_eye`, cyl(lo.clone().addScaledVector(eyeAxis, -0.02), lo.clone().addScaledVector(eyeAxis, 0.02), 0.019 * sc), mat.steel);
    add(`${prefix}_body`, cyl(at(0.02), at(0.60), 0.026 * sc, 28), mat.shock);
    add(`${prefix}_rod`, cyl(at(0.59), at(1.0), 0.009 * sc, 14), mat.chrome);
    const s0 = 0.40, s1 = 0.93, pr = 0.058 * sc, t = 0.012;
    add(`${prefix}_perch_lower`, cyl(at(s0).addScaledVector(u, -t), at(s0), pr, 28), mat.billet);
    add(`${prefix}_perch_upper`, cyl(at(s1), at(s1).addScaledVector(u, t), pr, 28), mat.billet);
    add(`${prefix}_spring`, coil(at(s0), at(s1), 0.045 * sc, 0.0065 * sc, 8), mat.spring);
    add(`${prefix}_top_eye`, cyl(hi.clone().addScaledVector(eyeAxis, -0.02), hi.clone().addScaledVector(eyeAxis, 0.02), 0.019 * sc), mat.steel);
  };
  // vented, cross-drilled disc about the X axis centred at c; a0..a1 = axial (outboard +) extent relative to c.x * sign
  const disc = (name, c, sx, r, a0, a1, hubR) => {
    const o = V3(c.x, c.y, c.z), ax = V3(sx, 0, 0), t = a1 - a0, plate = t * 0.3;
    const parts = [lathe(ring(r * 0.55, r, a0, a0 + plate), o, ax, 72), lathe(ring(r * 0.55, r, a1 - plate, a1), o, ax, 72), lathe(ring(hubR - 0.004, r * 0.60, a1 - plate, a1 + 0.006), o, ax, 48)];
    for (let i = 0; i < 30; i++) parts.push(new THREE.BoxGeometry(t - 2 * plate + 0.002, r * 0.40, 0.005).translate(sx * (a0 + a1) / 2, r * 0.775, 0).rotateX((i / 30) * Math.PI * 2).translate(c.x, c.y, c.z));
    add(name, merge(parts), mat.iron);
    const marks = []; // cross-drilling: shallow dark plugs on the outboard face (3 per radial row)
    for (let i = 0; i < 18; i++) for (let k = 0; k < 3; k++) {
      const phi = (i / 18) * Math.PI * 2 + k * 0.09, rr = r * (0.66 + k * 0.12);
      marks.push(cyl(V3(c.x + sx * (a1 - 0.003), c.y + rr * Math.cos(phi), c.z + rr * Math.sin(phi)), V3(c.x + sx * (a1 + 0.0012), c.y + rr * Math.cos(phi), c.z + rr * Math.sin(phi)), 0.0045, 8));
    }
    add(`${name}_drilling`, merge(marks), mat.black);
  };
  // fixed multi-piston caliper straddling a disc; zc = centre offset along Z from the hub (sign picks front/rear of the disc)
  const caliper = (name, c, sx, r, a0, a1, zOff, pistons) => {
    const padT = 0.011, gap = 0.0006, half = 0.024, zc = c.z + zOff, sg = Math.sign(zOff);
    const inA = a0 - gap - padT, outA = a1 + gap + padT, X = (a) => c.x + sx * a, bridgeZ = c.z + sg * (r + 0.011);
    add(name, merge([
      box(X(inA - half / 2), c.y, zc, half, 0.17, 0.08), box(X(outA + half / 2), c.y, zc, half, 0.17, 0.08),
      box(X((inA + outA) / 2), c.y + 0.055, bridgeZ, outA - inA + 2 * half, 0.03, 0.013), box(X((inA + outA) / 2), c.y - 0.055, bridgeZ, outA - inA + 2 * half, 0.03, 0.013),
      ...Array.from({ length: pistons }, (_, i) => cyl(V3(X(outA + half - 0.001), c.y + (i - (pistons - 1) / 2) * 0.05, zc), V3(X(outA + half + 0.005), c.y + (i - (pistons - 1) / 2) * 0.05, zc), 0.017, 20)),
    ]), mat.red, { bevel: 0.002 });
    add(`${name}_pad_inner`, box(X(a0 - gap - padT / 2), c.y, c.z + sg * (r - 0.034), padT, 0.12, 0.058), mat.pad);
    add(`${name}_pad_outer`, box(X(a1 + gap + padT / 2), c.y, c.z + sg * (r - 0.034), padT, 0.12, 0.058), mat.pad);
    return { inA, half, zc };
  };

  // =====================================================================================
  // FRAME
  // =====================================================================================
  const RY = P.railY, RH = P.railH, RW = P.railW, KY = 0.58; // KY = rail height over the rear axle (kick-up)
  const railPts = (sx) => [V3(sx * 0.36, RY, 1.85), V3(sx * 0.36, RY, 0.95), V3(sx * 0.44, RY, 0.55), V3(sx * 0.44, RY, -0.65), V3(sx * 0.40, KY, -1.0), V3(sx * 0.40, KY, -2.05)];
  for (const sx of [-1, 1]) {
    const p = railPts(sx), segs = [];
    for (let i = 0; i < p.length - 1; i++) segs.push(beam(p[i], p[i + 1], RW, RH));
    add(`frame_rail_${side(sx)}`, merge(segs), mat.frame, { bevel: 0.003 });
  }
  const xmember = (name, z, y, halfX, w = 0.05, h = 0.08) => add(name, beam(V3(-halfX, y, z), V3(halfX, y, z), w, h), mat.frame, { bevel: 0.003 });
  xmember('crossmember_front', 1.82, RY, 0.36);
  add('crossmember_mid', tube([V3(-0.44, RY, -0.65), V3(-0.22, RY, -0.65), V3(-0.12, RY + 0.075, -0.65), V3(0, RY + 0.095, -0.65), V3(0.12, RY + 0.075, -0.65), V3(0.22, RY, -0.65), V3(0.44, RY, -0.65)], 0.025, 14), mat.frame);
  xmember('crossmember_kickup', -1.0, KY, 0.40);
  xmember('crossmember_rear', -2.03, KY, 0.40);
  // front suspension crossmember: dropped below the rails, hangs from them on two uprights each side
  const FZ = P.frontZ, sub = [box(0, 0.27, FZ, 0.76, 0.06, 0.42)];
  for (const sx of [-1, 1]) sub.push(box(sx * 0.36, 0.325, FZ, 0.06, 0.06, 0.42));
  add('front_subframe', merge(sub), mat.frame, { bevel: 0.003 });
  // gearbox crossmember: dropped, with a mount pad
  add('crossmember_gearbox', merge([beam(V3(-0.44, 0.24, 0.45), V3(0.44, 0.24, 0.45), 0.06, 0.05), box(-0.44, 0.31, 0.45, 0.06, 0.09, 0.06), box(0.44, 0.31, 0.45, 0.06, 0.09, 0.06)]), mat.frame, { bevel: 0.003 });
  // hourglass bracing + driveshaft safety loop
  const loopZ = -0.25;
  for (const sx of [-1, 1]) {
    add(`brace_front_${side(sx)}`, cyl(V3(sx * 0.42, RY, 0.50), V3(sx * 0.145, RY, loopZ + 0.02), 0.02), mat.tube);
    add(`brace_rear_${side(sx)}`, cyl(V3(sx * 0.145, RY, loopZ - 0.02), V3(sx * 0.42, RY, -0.62), 0.02), mat.tube);
  }
  add('driveshaft_loop', merge([
    new THREE.TorusGeometry(0.085, 0.012, 10, 40).translate(0, 0.405, loopZ),
    box(-0.125, RY, loopZ, 0.07, 0.03, 0.05), box(0.125, RY, loopZ, 0.07, 0.03, 0.05),
  ]), mat.tube);

  // ---------- tubular back-half ----------
  const T = 0.022, hoopA = -0.72, hoopB = -1.42, topA = 1.02, topB = 0.95;
  const hoop = (name, z, yBase, xBase, xTop, yTop) => add(name, merge([
    cyl(V3(-xBase, yBase, z), V3(-xTop, yTop, z), T), cyl(V3(xBase, yBase, z), V3(xTop, yTop, z), T), cyl(V3(-xTop, yTop, z), V3(xTop, yTop, z), T),
    ball(V3(-xTop, yTop, z), T), ball(V3(xTop, yTop, z), T),
  ]), mat.tube);
  hoop('cage_main_hoop', hoopA, RY + 0.05, 0.44, 0.40, topA);
  hoop('cage_rear_hoop', hoopB, KY + 0.05, 0.40, 0.38, topB);
  for (const sx of [-1, 1]) {
    add(`cage_top_bar_${side(sx)}`, cyl(V3(sx * 0.40, topA, hoopA), V3(sx * 0.38, topB, hoopB), T), mat.tube);
    add(`cage_rear_stay_${side(sx)}`, cyl(V3(sx * 0.38, topB, hoopB), V3(sx * 0.40, KY + 0.05, -2.0), T), mat.tube);
    add(`cage_fwd_brace_${side(sx)}`, cyl(V3(sx * 0.40, topA, hoopA), V3(sx * 0.44, RY + 0.05, -0.05), T), mat.tube);
    add(`cage_diagonal_${side(sx)}`, cyl(V3(sx * 0.40, topA - 0.02, hoopA), V3(sx * 0.40, KY + 0.05, hoopB + 0.02), T * 0.85), mat.tube);
  }
  add('cage_cross_diagonal', cyl(V3(-0.39, topA - 0.01, hoopA), V3(0.375, topB - 0.01, hoopB), T * 0.85), mat.tube);

  // =====================================================================================
  // FRONT SUSPENSION, STEERING, BRAKES
  // =====================================================================================
  const HY = P.hubY, HX = P.hubX;
  const RKY = 0.335; // rack / tie-rod height: the rack sits on saddles on top of the subframe
  const swayEnd = (sx) => V3(sx * 0.50, 0.372, P.frontZ + 0.10);
  for (const sx of [-1, 1]) {
    const s = side(sx), W = V3(sx * (HX - 0.02), HY, FZ), ax = (a) => sx * (HX - 0.02 + a); // a = axial offset from the wheel centre plane
    const LBJ = V3(ax(-0.135), 0.20, FZ), UBJ = V3(ax(-0.135), 0.50, FZ), TRE = V3(ax(-0.135), RKY, FZ + 0.14);
    const LF = V3(sx * 0.405, 0.27, FZ + 0.17), LR = V3(sx * 0.405, 0.27, FZ - 0.19);
    const UF = V3(sx * 0.455, 0.52, FZ + 0.21), UR = V3(sx * 0.455, 0.52, FZ - 0.21);
    const CT = V3(sx * 0.475, 0.75, FZ);
    // hub with studs, disc, caliper (behind the axle: the rack is in front)
    add(`front_hub_${s}`, merge([
      cyl(V3(ax(-0.075), HY, FZ), V3(ax(0.02), HY, FZ), 0.07, 40), cyl(V3(ax(0.02), HY, FZ), V3(ax(0.035), HY, FZ), 0.035, 24),
    ]), mat.steel);
    for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; addons.hardware.stud(add, `wheel_front_${s}_${i + 1}`, V3(ax(0.012), HY + 0.057 * Math.cos(a), FZ + 0.057 * Math.sin(a)), V3(ax(0.05), HY + 0.057 * Math.cos(a), FZ + 0.057 * Math.sin(a)), 0.012); }
    const dA0 = -0.061, dA1 = -0.029, R = 0.19;
    disc(`front_disc_${s}`, W, sx, R, dA0, dA1, 0.07);
    const cal = caliper(`front_caliper_${s}`, W, sx, R, dA0, dA1, -(R - 0.03), 3);
    // billet knuckle
    const kx = ax(-0.095);
    add(`front_knuckle_${s}`, merge([
      box(kx, HY, FZ, 0.044, 0.15, 0.10),
      cyl(V3(kx, HY + 0.06, FZ), UBJ.clone().add(V3(0, -0.012, 0)), 0.02, 14), cyl(V3(kx, HY - 0.06, FZ), LBJ.clone().add(V3(0, 0.012, 0)), 0.022, 14),
      cyl(V3(kx, HY - 0.01, FZ + 0.04), TRE.clone().add(V3(0, 0, -0.012)), 0.014, 12),          // steering arm (front-steer)
      box(ax((cal.inA - cal.half - 0.118) / 2), HY, FZ - 0.12, Math.abs(cal.inA - cal.half + 0.118), 0.09, 0.13), // caliper ear: its outboard face is the caliper mounting face
    ]), mat.billet, { bevel: 0.002 });
    // ball joints: pressed-in body + tapered stud into the knuckle; proud of the arm cup top and bottom
    add(`ball_joint_lower_${s}`, merge([cyl(V3(LBJ.x, LBJ.y - 0.019, LBJ.z), V3(LBJ.x, LBJ.y + 0.019, LBJ.z), 0.021, 20), cyl(V3(LBJ.x, LBJ.y + 0.015, LBJ.z), V3(LBJ.x, LBJ.y + 0.034, LBJ.z), 0.011, 12)]), mat.steel);
    add(`ball_joint_upper_${s}`, merge([cyl(V3(UBJ.x, UBJ.y - 0.017, UBJ.z), V3(UBJ.x, UBJ.y + 0.017, UBJ.z), 0.019, 20), cyl(V3(UBJ.x, UBJ.y - 0.034, UBJ.z), V3(UBJ.x, UBJ.y - 0.012, UBJ.z), 0.011, 12)]), mat.steel);
    add(`tie_rod_end_${s}`, ball(TRE, 0.016), mat.steel);
    // tubular arms
    const lerp = (a, b, t) => a.clone().lerp(b, t);
    const CLf = lerp(LBJ, LF, 0.34), CLr = lerp(LBJ, LR, 0.34), CL = lerp(CLf, CLr, 0.5);
    // arm legs stop at the bushing sleeve (welded to it); sleeves are shorter than the bushings so the washers bear on the bushing
    const leg = (a, b, r, sleeveR) => cyl(a, b.clone().addScaledVector(b.clone().sub(a).normalize(), -(sleeveR - 0.003)), r);
    const sleeve = (p, r) => cyl(V3(p.x, p.y, p.z - 0.022), V3(p.x, p.y, p.z + 0.022), r, 24);
    const cup = (p, r, h) => cyl(V3(p.x, p.y - h, p.z), V3(p.x, p.y + h, p.z), r, 24);
    add(`lower_arm_${s}`, merge([leg(LBJ, LF, 0.016, 0.031), leg(LBJ, LR, 0.016, 0.031), sleeve(LF, 0.031), sleeve(LR, 0.031),
      cyl(lerp(LBJ, LF, 0.72), lerp(LBJ, LR, 0.72), 0.013), cyl(CLf, CLr, 0.012), cup(LBJ, 0.028, 0.015)]), mat.arm);
    // U-shaped upper arm: each leg runs back, then turns to meet its sleeve square-on (so the pivot hardware has room)
    const elbow = (p) => V3(p.x + sx * 0.075, p.y, p.z);
    add(`upper_arm_${s}`, merge([cyl(UBJ, elbow(UF), 0.013), cyl(UBJ, elbow(UR), 0.013), ball(elbow(UF), 0.013), ball(elbow(UR), 0.013),
      leg(elbow(UF), UF, 0.013, 0.027), leg(elbow(UR), UR, 0.013, 0.027), sleeve(UF, 0.027), sleeve(UR, 0.027), cup(UBJ, 0.026, 0.013)]), mat.arm, { chamfer: false }); // interpenetrating weld shells: chamfering them opens the mesh
    for (const dy of [-0.03, 0.03]) F(`caliper_front_${s}_${dy < 0 ? 'lower' : 'upper'}`, V3(ax(-0.118), HY + dy, FZ - 0.15), V3(sx, 0, 0), 0.010, Math.abs(cal.inA - cal.half + 0.118), { nut: false });
    for (const [n, p, r, low] of [['lower_front', LF, 0.026, true], ['lower_rear', LR, 0.026, true], ['upper_front', UF, 0.022, false], ['upper_rear', UR, 0.022, false]]) {
      add(`bushing_${n}_${s}`, cyl(V3(p.x, p.y, p.z - 0.026), V3(p.x, p.y, p.z + 0.026), r), mat.poly);
      F(`pivot_${n}_${s}`, V3(p.x, p.y, p.z + 0.026), V3(0, 0, -1), 0.012, 0.052);
      if (!low) add(`arm_bracket_${n}_${s}`, box(sx * 0.41, (RY + RH / 2 + p.y + r) / 2 - 0.005, p.z, 0.09, p.y + r - (RY + RH / 2) + 0.01, 0.05), mat.frame); // stands on the rail
    }
    // shock tower: two legs from the rail up to a top plate
    add(`shock_tower_${s}`, merge([
      cyl(V3(sx * 0.36, RY + 0.04, FZ + 0.10), V3(sx * 0.455, 0.775, FZ + 0.05), 0.018), cyl(V3(sx * 0.36, RY + 0.04, FZ - 0.10), V3(sx * 0.455, 0.775, FZ - 0.05), 0.018),
      box(sx * 0.47, 0.782, FZ, 0.09, 0.014, 0.14), box(sx * 0.475, 0.762, FZ + 0.0235, 0.05, 0.04, 0.008), box(sx * 0.475, 0.762, FZ - 0.0235, 0.05, 0.04, 0.008),
    ]), mat.frame);
    coilover(`front_coilover_${s}`, CL, CT);
    F(`shock_top_front_${s}`, V3(CT.x, CT.y, FZ + 0.0275), V3(0, 0, -1), 0.012, 0.055);
    // steering tie rod with adjuster
    const TRI = V3(sx * 0.36, RKY, FZ + 0.14);
    add(`tie_rod_${s}`, merge([cyl(TRE, TRI, 0.008, 12), cyl(lerp(TRE, TRI, 0.25), lerp(TRE, TRI, 0.45), 0.012, 6)]), mat.billet);
    add(`rack_boot_${s}`, lathe([[0, 0.24], [0.022, 0.24], [0.03, 0.26], [0.022, 0.28], [0.03, 0.30], [0.022, 0.32], [0.03, 0.34], [0.012, 0.365], [0, 0.365]], V3(0, RKY, FZ + 0.14), V3(sx, 0, 0), 24), mat.black);
    // sway bar end link + braided brake hose
    const SP = lerp(LBJ, LF, 0.57).add(V3(0, 0.014, 0)), SB = swayEnd(sx); // link: lower-arm front leg -> sway bar end (above the tie rod)
    add(`sway_link_${s}`, merge([cyl(SB, SP, 0.006, 10), ball(SB, 0.011), ball(SP, 0.011)]), mat.billet);
    add(`front_brake_hose_${s}`, tube([V3(ax(cal.inA - cal.half + 0.002), HY + 0.02, cal.zc), V3(sx * 0.60, 0.37, FZ - 0.24), V3(sx * 0.47, 0.41, FZ - 0.27), V3(sx * 0.386, RY + 0.01, FZ - 0.29)], 0.005, 8), mat.braid);
  }
  add('steering_rack', merge([
    cyl(V3(-0.25, RKY, FZ + 0.14), V3(0.25, RKY, FZ + 0.14), 0.026, 24),
    cyl(V3(0.12, RKY, FZ + 0.14), V3(0.14, RKY + 0.09, FZ + 0.10), 0.02, 16),                     // pinion housing
  ]), mat.billet);
  for (const [k, x] of [['left', -0.16], ['right', 0.16]]) {
    add(`rack_saddle_${k}`, box(x, 0.3175, FZ + 0.14, 0.04, 0.035, 0.09), mat.billet);            // stands flat on the subframe
    F(`rack_saddle_${k}_front`, V3(x, 0.335, FZ + 0.176), V3(0, -1, 0), 0.008, 0.035, { nut: false });
    F(`rack_saddle_${k}_rear`, V3(x, 0.335, FZ + 0.104), V3(0, -1, 0), 0.008, 0.035, { nut: false });
  }
  add('steering_shaft', cyl(V3(0.14, RKY + 0.085, FZ + 0.10), V3(0.30, 0.62, 0.98), 0.009, 12), mat.steel);
  add('steering_shaft_support', box(0.315, 0.535, 0.975, 0.03, 0.19, 0.03), mat.frame);
  // front sway bar: across the front, arms run back to the end links; clamped under the frame horns
  add('front_sway_bar', tube([swayEnd(-1), V3(-0.495, 0.368, FZ + 0.30), V3(-0.44, 0.345, FZ + 0.395), V3(-0.25, 0.33, FZ + 0.41), V3(0.25, 0.33, FZ + 0.41), V3(0.44, 0.345, FZ + 0.395), V3(0.495, 0.368, FZ + 0.30), swayEnd(1)], 0.012, 12), mat.steel);
  for (const sx of [-1, 1]) add(`sway_bar_mount_${side(sx)}`, merge([box(sx * 0.36, 0.3335, FZ + 0.41, 0.05, 0.033, 0.075), cyl(V3(sx * 0.335, 0.33, FZ + 0.41), V3(sx * 0.385, 0.33, FZ + 0.41), 0.019, 16)]), mat.poly);
  for (const sx of [-1, 1]) for (const dz of [-0.028, 0.028]) F(`sway_mount_${side(sx)}_${dz < 0 ? 'rear' : 'front'}`, V3(sx * 0.36, 0.317, FZ + 0.41 + dz), V3(0, 1, 0), 0.008, 0.033, { nut: false });

  // =====================================================================================
  // DRIVELINE
  // =====================================================================================
  const GA = V3(0, 0.43, 0); // gearbox axis height
  add('mid_plate', box(0, 0.44, 0.962, 0.72 + RW, 0.40, 0.012), mat.alu);
  add('bellhousing', lathe([[0.10, 0.956], [0.205, 0.956], [0.205, 0.93], [0.195, 0.92], [0.15, 0.80], [0.10, 0.80], [0.10, 0.956]], GA, FWD, 56), mat.alu);
  add('gearbox', merge([
    lathe([[0, 0.81], [0.135, 0.81], [0.135, 0.55], [0.11, 0.40], [0.09, 0.30], [0, 0.30]], GA, FWD, 40),
    box(0, 0.555, 0.60, 0.16, 0.03, 0.22),                                                        // top cover
    ...Array.from({ length: 6 }, (_, i) => box(0, 0.43, 0.76 - i * 0.045, 0.285, 0.02, 0.008)),   // case ribs
    box(0, 0.33, 0.45, 0.14, 0.08, 0.10),                                                         // mount foot
  ]), mat.alu);
  for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2 + 0.39; F(`bellhousing_${i + 1}`, V3(0.185 * Math.cos(a), 0.43 + 0.185 * Math.sin(a), 0.968), V3(0, 0, -1), 0.010, 0.012, { nut: false }); }
  for (const x of [-0.04, 0.04]) F(`gearbox_mount_${x < 0 ? 'left' : 'right'}`, V3(x, 0.215, 0.45), V3(0, 1, 0), 0.010, 0.075, { nut: false });
  add('gearbox_mount', box(0, 0.2775, 0.45, 0.12, 0.025, 0.09), mat.black);
  add('gearbox_tailhousing', lathe([[0, 0.31], [0.085, 0.31], [0.07, 0.20], [0.055, 0.10], [0, 0.10]], GA, FWD, 32), mat.alu);
  add('shifter', merge([cyl(V3(0, 0.56, 0.52), V3(0, 0.70, 0.47), 0.008, 10), ball(V3(0, 0.71, 0.467), 0.02)]), mat.billet);
  const pin = V3(0, 0.34, P.rearZ + 0.193); // pinion yoke centre
  const dsA = V3(0, 0.43, 0.06), dsB = pin.clone().add(V3(0, 0.003, 0.05));
  add('driveshaft', cyl(dsA, dsB, 0.045, 32), mat.carbon);
  add('driveshaft_yoke_front', merge([cyl(V3(0, 0.43, 0.11), V3(0, 0.43, 0.05), 0.035, 20), cyl(V3(-0.04, 0.43, 0.075), V3(0.04, 0.43, 0.075), 0.012, 10)]), mat.steel);
  add('driveshaft_yoke_rear', merge([cyl(dsB.clone().add(V3(0, 0, 0.01)), pin, 0.035, 20), cyl(pin.clone().add(V3(-0.04, 0, 0.02)), pin.clone().add(V3(0.04, 0, 0.02)), 0.012, 10)]), mat.steel);

  // =====================================================================================
  // REAR AXLE, 4-LINK, TRACK BAR, COILOVERS, ANTI-ROLL BAR
  // =====================================================================================
  const RZ = P.rearZ, AC = V3(0, HY, RZ);
  add('axle_housing', merge([
    cyl(V3(-0.70, HY, RZ), V3(0.70, HY, RZ), 0.042, 28),                                                               // axle tubes
    lathe([[0, -0.085], [0.13, -0.085], [0.168, -0.05], [0.172, 0.0], [0.165, 0.06], [0.12, 0.10], [0, 0.10]], AC, FWD, 56),   // banjo centre
    lathe([[0, 0.09], [0.075, 0.09], [0.06, 0.17], [0.045, 0.20], [0, 0.20]], AC, FWD, 28),                                   // pinion snout
    cyl(V3(-0.30, HY, RZ), V3(-0.17, HY, RZ), 0.055, 24), cyl(V3(0.17, HY, RZ), V3(0.30, HY, RZ), 0.055, 24),                 // tube reinforcement
  ]), mat.frame);
  add('diff_cover', merge([
    lathe([[0, -0.085], [0.135, -0.085], [0.135, -0.097], [0.105, -0.097], [0.09, -0.125], [0, -0.13]], AC, FWD, 48),
    ...Array.from({ length: 5 }, (_, i) => box((i - 2) * 0.03, HY, RZ - 0.12, 0.012, 0.15, 0.014)),   // billet fins
  ]), mat.billet);
  for (let i = 0; i < 10; i++) { const a = (i / 10) * Math.PI * 2 + 0.1; F(`diff_cover_${i + 1}`, V3(0.12 * Math.cos(a), HY + 0.12 * Math.sin(a), RZ - 0.097), V3(0, 0, 1), 0.008, 0.012, { nut: false }); }
  for (const sx of [-1, 1]) {
    const s = side(sx), Wc = V3(sx * (HX - 0.02), HY, RZ), ax = (a) => sx * (HX - 0.02 + a);
    add(`rear_hub_${s}`, merge([
      cyl(V3(sx * 0.69, HY, RZ), V3(ax(0.02), HY, RZ), 0.065, 36), cyl(V3(ax(0.02), HY, RZ), V3(ax(0.035), HY, RZ), 0.035, 24),
    ]), mat.steel);
    for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; addons.hardware.stud(add, `wheel_rear_${s}_${i + 1}`, V3(ax(0.012), HY + 0.057 * Math.cos(a), RZ + 0.057 * Math.sin(a)), V3(ax(0.05), HY + 0.057 * Math.cos(a), RZ + 0.057 * Math.sin(a)), 0.012); }
    const dA0 = -0.057, dA1 = -0.029, R = 0.17;
    disc(`rear_disc_${s}`, Wc, sx, R, dA0, dA1, 0.065);
    const cal = caliper(`rear_caliper_${s}`, Wc, sx, R, dA0, dA1, -(R - 0.03), 2);
    add(`rear_caliper_bracket_${s}`, box(ax(cal.inA - cal.half - 0.01), HY, RZ - 0.07, 0.02, 0.10, 0.16), mat.frame); // outboard face = caliper mounting face
    for (const dy of [-0.03, 0.03]) F(`caliper_rear_${s}_${dy < 0 ? 'lower' : 'upper'}`, V3(ax(cal.inA - cal.half - 0.02), HY + dy, RZ - 0.125), V3(sx, 0, 0), 0.010, 0.02, { nut: false });
    // 4-link: lower bars under the axle, upper bars above it, all with spherical rod ends
    const LA = V3(sx * 0.45, 0.25, RZ + 0.05), LFp = V3(sx * 0.44, 0.305, -0.55);
    const UA = V3(sx * 0.30, 0.445, RZ + 0.02), UFp = V3(sx * 0.36, 0.475, -0.69);
    add(`axle_bracket_lower_${s}`, merge([box(sx * 0.425, 0.275, RZ + 0.035, 0.008, 0.11, 0.09), box(sx * 0.475, 0.275, RZ + 0.035, 0.008, 0.11, 0.09)]), mat.frame);
    add(`axle_bracket_upper_${s}`, merge([box(sx * 0.275, 0.415, RZ + 0.015, 0.008, 0.10, 0.08), box(sx * 0.325, 0.415, RZ + 0.015, 0.008, 0.10, 0.08)]), mat.frame);
    add(`frame_bracket_lower_${s}`, merge([box(sx * 0.415, 0.315, -0.55, 0.008, 0.09, 0.08), box(sx * 0.465, 0.315, -0.55, 0.008, 0.09, 0.08)]), mat.frame);
    add(`frame_bracket_upper_${s}`, merge([box(sx * 0.335, 0.455, -0.69, 0.008, 0.07, 0.07), box(sx * 0.385, 0.455, -0.69, 0.008, 0.07, 0.07), box(sx * 0.36, 0.425, -0.675, 0.058, 0.012, 0.05)]), mat.frame);
    for (const [n, a, b, r] of [['lower', LA, LFp, 0.016], ['upper', UA, UFp, 0.014]]) {
      add(`link_${n}_${s}`, merge([cyl(a, b, r, 16), cyl(a.clone().lerp(b, 0.08), a.clone().lerp(b, 0.16), r + 0.005, 6), cyl(a.clone().lerp(b, 0.84), a.clone().lerp(b, 0.92), r + 0.005, 6)]), mat.arm);
      // spherical rod end with misalignment spacers that fill the bracket (21 mm each side), bolted through
      add(`rod_end_${n}_axle_${s}`, merge([ball(a, 0.02), cyl(V3(a.x - 0.021, a.y, a.z), V3(a.x + 0.021, a.y, a.z), 0.01, 12)]), mat.chrome);
      add(`rod_end_${n}_frame_${s}`, merge([ball(b, 0.02), cyl(V3(b.x - 0.021, b.y, b.z), V3(b.x + 0.021, b.y, b.z), 0.01, 12)]), mat.chrome);
      F(`link_${n}_axle_${s}`, V3(a.x + 0.029, a.y, a.z), V3(-1, 0, 0), 0.012, 0.058);
      F(`link_${n}_frame_${s}`, V3(b.x + 0.029, b.y, b.z), V3(-1, 0, 0), 0.012, 0.058);
    }
    // rear coilover: behind the axle, up to a tab on the rear hoop; remote reservoir on the hoop leg
    const SL = V3(sx * 0.565, 0.275, RZ - 0.10), ST = V3(sx * 0.505, 0.86, RZ - 0.11);
    add(`shock_bracket_lower_${s}`, merge([box(SL.x, 0.295, RZ - 0.065, 0.058, 0.012, 0.09), box(SL.x - 0.0235, 0.285, RZ - 0.085, 0.008, 0.06, 0.07), box(SL.x + 0.0235, 0.285, RZ - 0.085, 0.008, 0.06, 0.07)]), mat.frame);
    { const zm = (ST.z + hoopB) / 2, zl = Math.abs(hoopB - ST.z) + 0.05; // outrigger tube from the hoop corner + two tabs forward to the shock eye
      add(`shock_bracket_upper_${s}`, merge([
        cyl(V3(sx * 0.37, topB - 0.005, hoopB), V3(sx * 0.54, 0.915, hoopB), 0.02),
        box(ST.x - 0.0235, 0.885, zm, 0.008, 0.09, zl), box(ST.x + 0.0235, 0.885, zm, 0.008, 0.09, zl),
      ]), mat.frame); }
    coilover(`rear_coilover_${s}`, SL, ST, 1.0, XA);
    F(`shock_lower_rear_${s}`, V3(SL.x + 0.0275, SL.y, SL.z), V3(-1, 0, 0), 0.012, 0.055);
    F(`shock_upper_rear_${s}`, V3(ST.x + 0.0275, ST.y, ST.z), V3(-1, 0, 0), 0.012, 0.055);
    const RV = V3(sx * 0.392, 0.80, hoopB - 0.045);
    add(`shock_reservoir_${s}`, merge([cyl(V3(RV.x, RV.y - 0.08, RV.z), V3(RV.x, RV.y + 0.08, RV.z), 0.024, 20), cyl(V3(RV.x, RV.y + 0.08, RV.z), V3(RV.x, RV.y + 0.095, RV.z), 0.015, 12),
      box(RV.x, RV.y - 0.04, RV.z + 0.022, 0.06, 0.012, 0.03), box(RV.x, RV.y + 0.04, RV.z + 0.022, 0.06, 0.012, 0.03)]), mat.shock);
    add(`reservoir_hose_${s}`, tube([V3(RV.x, RV.y + 0.09, RV.z), V3(sx * 0.42, 0.955, hoopB - 0.035), V3(sx * 0.49, 0.95, RZ - 0.17), ST.clone().add(V3(0, 0.02, -0.03)), ST.clone().add(V3(0, -0.035, -0.012))], 0.005, 8), mat.braid);
    // rear anti-roll bar links (bar itself below) and wheelie-bar brackets
    add(`rear_arb_link_${s}`, merge([cyl(V3(sx * 0.385, 0.265, -1.02), V3(sx * 0.385, KY - RH / 2 - 0.008, -1.02), 0.006, 10), ball(V3(sx * 0.385, 0.265, -1.02), 0.011), ball(V3(sx * 0.385, KY - RH / 2 - 0.008, -1.02), 0.012)]), mat.billet);
    add(`rear_arb_mount_${s}`, merge([box(sx * 0.22, 0.26, RZ - 0.10, 0.03, 0.09, 0.19), cyl(V3(sx * 0.20, 0.22, RZ - 0.17), V3(sx * 0.24, 0.22, RZ - 0.17), 0.02, 14)]), mat.poly);
    add(`wheelie_bar_bracket_${s}`, merge([box(sx * 0.33, 0.30, RZ - 0.085, 0.008, 0.09, 0.11), box(sx * 0.36, 0.30, RZ - 0.085, 0.008, 0.09, 0.11), cyl(V3(sx * 0.325, 0.27, RZ - 0.125), V3(sx * 0.365, 0.27, RZ - 0.125), 0.008, 8)]), mat.frame);
    add(`rear_brake_hose_${s}`, tube([V3(ax(cal.inA - cal.half + 0.002), HY + 0.03, cal.zc), V3(sx * 0.60, 0.42, RZ - 0.10), V3(sx * 0.50, 0.50, RZ - 0.04), V3(sx * 0.425, KY - 0.02, RZ + 0.05)], 0.005, 8), mat.braid);
  }
  // track bar (panhard): axle tab on the left, frame drop bracket on the right, behind the diff cover
  const PA = V3(-0.50, 0.415, RZ - 0.16), PF = V3(0.375, 0.47, RZ - 0.16);
  add('track_bar', merge([cyl(PA, PF, 0.014, 16), cyl(PA.clone().lerp(PF, 0.06), PA.clone().lerp(PF, 0.12), 0.019, 6)]), mat.arm);
  // clevis brackets: two plates across the bar, rod end with spacers between them, bolt in double shear
  add('track_bar_axle_bracket', merge([box(-0.50, 0.372, RZ - 0.105, 0.05, 0.012, 0.17), box(-0.50, 0.40, PA.z + 0.0235, 0.05, 0.055, 0.008), box(-0.50, 0.40, PA.z - 0.0235, 0.05, 0.055, 0.008)]), mat.frame);
  add('track_bar_frame_bracket', merge([box(0.385, 0.49, PF.z + 0.0235, 0.05, 0.10, 0.008), box(0.385, 0.49, PF.z - 0.0235, 0.05, 0.10, 0.008)]), mat.frame);
  add('track_bar_rod_ends', merge([ball(PA, 0.019), cyl(V3(PA.x, PA.y, PA.z - 0.02), V3(PA.x, PA.y, PA.z + 0.02), 0.01, 12), ball(PF, 0.019), cyl(V3(PF.x, PF.y, PF.z - 0.02), V3(PF.x, PF.y, PF.z + 0.02), 0.01, 12)]), mat.chrome);
  F('track_bar_axle', V3(PA.x, PA.y, PA.z + 0.0275), V3(0, 0, -1), 0.012, 0.055);
  F('track_bar_frame', V3(PF.x, PF.y, PF.z + 0.0275), V3(0, 0, -1), 0.012, 0.055);
  // rear anti-roll bar: behind/below the axle on axle-mounted bushings, arms run forward to the frame links
  add('rear_anti_roll_bar', tube([V3(-0.385, 0.265, -1.02), V3(-0.385, 0.245, RZ - 0.06), V3(-0.355, 0.22, RZ - 0.17), V3(-0.2, 0.22, RZ - 0.17), V3(0.2, 0.22, RZ - 0.17), V3(0.355, 0.22, RZ - 0.17), V3(0.385, 0.245, RZ - 0.06), V3(0.385, 0.265, -1.02)], 0.011, 12), mat.steel);

  // =====================================================================================
  // EXHAUST, FUEL, SAFETY
  // =====================================================================================
  for (const sx of [-1, 1]) {
    const s = side(sx);
    add(`exhaust_pipe_${s}`, merge([
      tube([V3(sx * 0.27, 0.30, 0.94), V3(sx * 0.262, 0.312, 0.60), V3(sx * 0.255, 0.30, 0.20), V3(sx * 0.255, 0.29, -0.10)], 0.036, 16),
      lathe([[0, -0.10], [0.036, -0.10], [0.062, -0.14], [0.062, -0.56], [0.036, -0.60], [0, -0.60]], V3(sx * 0.255, 0.29, 0), FWD, 28),   // muffler
      tube([V3(sx * 0.255, 0.29, -0.59), V3(sx * 0.26, 0.295, -0.80), V3(sx * 0.30, 0.27, -0.90), V3(sx * 0.36, 0.215, -0.94)], 0.036, 16), // turn-out
    ]), mat.exhaust, { smooth: true });
    add(`exhaust_flange_${s}`, cyl(V3(sx * 0.27, 0.30, 0.956), V3(sx * 0.27, 0.30, 0.93), 0.064, 6), mat.steel);
    for (let i = 0; i < 3; i++) { const a = (i / 3) * Math.PI * 2 + Math.PI / 6; F(`exhaust_flange_${s}_${i + 1}`, V3(sx * 0.27 + 0.047 * Math.cos(a), 0.30 + 0.047 * Math.sin(a), 0.93), V3(0, 0, 1), 0.008, 0.038); }
    add(`exhaust_hanger_${s}`, merge([cyl(V3(sx * 0.255, 0.35, -0.35), V3(sx * 0.425, RY - 0.02, -0.35), 0.006, 8), box(sx * 0.255, 0.352, -0.35, 0.03, 0.012, 0.04)]), mat.steel);
  }
  // fuel cell in a cradle between the rear rails, surge tank beside it
  add('fuel_cell_cradle', merge([beam(V3(-0.40, KY - 0.02, -1.60), V3(0.40, KY - 0.02, -1.60), 0.03, 0.03), beam(V3(-0.40, KY - 0.02, -1.90), V3(0.40, KY - 0.02, -1.90), 0.03, 0.03),
    box(-0.262, KY + 0.05, -1.75, 0.004, 0.11, 0.33), box(0.262, KY + 0.05, -1.75, 0.004, 0.11, 0.33)]), mat.frame);
  add('fuel_cell', new addons.RoundedBoxGeometry(0.52, 0.24, 0.38, 3, 0.012).translate(0, KY - 0.005 + 0.12, -1.75), mat.alu);
  add('fuel_cell_cap', merge([cyl(V3(0, KY + 0.23, -1.75), V3(0, KY + 0.255, -1.75), 0.05, 24), cyl(V3(0, KY + 0.255, -1.75), V3(0, KY + 0.265, -1.75), 0.03, 6)]), mat.blue);
  add('fuel_cell_strap', merge([box(-0.12, KY + 0.237, -1.75, 0.03, 0.004, 0.40), box(0.12, KY + 0.237, -1.75, 0.03, 0.004, 0.40)]), mat.steel);
  add('surge_tank', merge([cyl(V3(0.325, KY - 0.008, -1.62), V3(0.325, KY + 0.19, -1.62), 0.04, 24), cyl(V3(0.325, KY + 0.19, -1.62), V3(0.325, KY + 0.205, -1.62), 0.018, 6)]), mat.alu);
  const lineRun = (sx, start) => [...start, V3(sx * 0.34, 0.64, -1.02), V3(sx * 0.36, 0.535, -0.72), V3(sx * 0.404, RY + 0.035, -0.50), V3(sx * 0.404, RY + 0.035, 0.50), V3(sx * 0.375, RY + 0.035, 0.74)];
  add('fuel_line', tube(lineRun(1, [V3(0.325, KY + 0.20, -1.62), V3(0.33, KY + 0.13, -1.47)]), 0.006, 8), mat.braid);
  add('rear_brake_line', tube(lineRun(-1, [V3(-0.366, KY + 0.02, -1.16)]), 0.004, 8), mat.steel);
  // parachute mount at the back
  add('parachute_mount', merge([box(0, KY + 0.075, -2.045, 0.16, 0.07, 0.012), cyl(V3(0, KY + 0.08, -2.045), V3(0, KY + 0.08, -2.12), 0.016, 12), cyl(V3(0, KY + 0.08, -2.11), V3(0, KY + 0.08, -2.125), 0.024, 16)]), mat.frame);
  // material names drive the surface finish in the Blender stage (cast_*, rubber_*, carbon_*, braid_*, brushed_*)
  const FIN = { iron: 'cast', carbon: 'carbon', black: 'rubber', pad: 'rubber', braid: 'braid', alu: 'brushed', billet: 'brushed', exhaust: 'brushed', frame: 'cast' };
  for (const [k, m] of Object.entries(mat)) m.name = (FIN[k] ? FIN[k] + '_' : '') + k;
  return root;
}
