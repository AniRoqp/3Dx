// Isuzu 4JJ1-style 3.0 L inline-4 diesel, tuned, quad-turbo — built from the 6-view reference sheet.
// Metres. +Z = front of engine (pulleys), +Y up, +X = intake side (viewer's right in the front view),
// -X = exhaust / turbo side. Ground (bottom of oil pan) y = 0. Crank axis: x = 0, y = CY.
export default function build({ THREE, addons, params }) {
  const P = {
    H: 0.80, CY: 0.25,
    blockHalfW: 0.17, blockZ0: -0.27, blockZ1: 0.25, deckY: 0.50, headTopY: 0.62,
    coverHalfW: 0.13, coverTopY: 0.735,
    ports: [0.20, 0.07, -0.06, -0.19],   // cylinder 1..4 centres along Z
    ...params,
  };
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
  const { mergeGeometries } = addons.BufferGeometryUtils;
  const M = (color, roughness, metalness) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  const mat = {
    teal: M(0x1f8aa6, 0.45, 0.5), silver: M(0xc9ccd1, 0.35, 0.85), darkSilver: M(0x8e9298, 0.45, 0.8),
    titan: M(0xa59d8f, 0.35, 0.85), turbine: M(0x8a7a66, 0.55, 0.8), purple: M(0x8a3fd1, 0.35, 0.6),
    gold: M(0xc9a227, 0.35, 0.8), blue: M(0x1b5fd0, 0.35, 0.6), black: M(0x151515, 0.8, 0.1),
    steel: M(0x777b80, 0.5, 0.8), clutch: M(0x4a4640, 0.6, 0.6),
  };
  const root = new THREE.Group();
  root.name = 'engine_4jj1_quad_turbo';
  const add = (name, geo, material, extras = {}) => {
    const m = new THREE.Mesh(geo, material);
    m.name = name; m.userData = extras; root.add(m); return m;
  };

  // ---------- helpers ----------
  const Y = V3(0, 1, 0), FWD = V3(0, 0, 1), BACK = V3(0, 0, -1);
  const cyl = (p, q, r, seg = 24) => {
    const d = q.clone().sub(p), len = d.length();
    const g = new THREE.CylinderGeometry(r, r, len, seg);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(Y, d.normalize()));
    return g.translate((p.x + q.x) / 2, (p.y + q.y) / 2, (p.z + q.z) / 2);
  };
  const box = (cx, cy, cz, sx, sy, sz) => new THREE.BoxGeometry(sx, sy, sz).translate(cx, cy, cz);
  const rbox = (cx, cy, cz, sx, sy, sz, r) => new addons.RoundedBoxGeometry(sx, sy, sz, 3, r).translate(cx, cy, cz);
  // solid of revolution: loop of [radius, axial] around `axis` through `o` (axial 0 at o)
  const lathe = (loop, o, axis, seg = 48) => {
    // outward normals need a counter-clockwise loop in the (radius, axial) plane: orient automatically
    let area = 0;
    for (let i = 0; i < loop.length; i++) { const [r0, a0] = loop[i], [r1, a1] = loop[(i + 1) % loop.length]; area += r0 * a1 - r1 * a0; }
    const pts = (area < 0 ? [...loop].reverse() : loop).map(([r, a]) => new THREE.Vector2(r, a));
    const g = new THREE.LatheGeometry(pts, seg);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(Y, axis.clone().normalize()));
    return g.translate(o.x, o.y, o.z);
  };
  // capped tube through points (a closed solid)
  const tube = (pts, r, radial = 14, tubular = 0, fn = null) => {
    const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
    const n = tubular || Math.max(12, Math.round(curve.getLength() / 0.012));
    const g = new THREE.TubeGeometry(curve, n, r, radial, false);
    const idx = Array.from(g.index.array), verts = Array.from(g.getAttribute('position').array);
    if (fn) for (let i = 0; i <= n; i++) { // taper: scale each ring about its centre
      const c = curve.getPointAt(i / n), f = fn(i / n);
      for (let k = 0; k <= radial; k++) { const j = (i * (radial + 1) + k) * 3;
        verts[j] = c.x + (verts[j] - c.x) * f; verts[j + 1] = c.y + (verts[j + 1] - c.y) * f; verts[j + 2] = c.z + (verts[j + 2] - c.z) * f; }
    }
    const nrm = Array.from(g.getAttribute('normal').array), uv = Array.from(g.getAttribute('uv').array);
    for (const [i, t, end] of [[0, 0, false], [n, 1, true]]) {
      const c = curve.getPointAt(t), d = curve.getTangentAt(t).multiplyScalar(end ? 1 : -1), ci = verts.length / 3;
      verts.push(c.x, c.y, c.z); nrm.push(d.x, d.y, d.z); uv.push(0.5, 0.5);
      for (let k = 0; k < radial; k++) {
        const a = i * (radial + 1) + k, b = a + 1;
        if (end) idx.push(ci, b, a); else idx.push(ci, a, b);
      }
    }
    const out = new THREE.BufferGeometry();
    out.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    out.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
    out.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    out.setIndex(idx);
    return out;
  };
  const merge = (arr) => mergeGeometries(arr.map((g) => (g.index ? g.toNonIndexed() : g)));
  // fabricated pipe: capped tube with a weld bead every `step` metres (pie-cut look)
  const pipe = (pts, r, step = 0.045, radial = 16) => {
    const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
    const parts = [tube(pts, r, radial)], n = Math.floor(curve.getLength() / step);
    for (let i = 1; i < n; i++) {
      const t = i / n, c = curve.getPointAt(t), d = curve.getTangentAt(t);
      const ring = new THREE.TorusGeometry(r + 0.0005, 0.003, 6, 20);
      ring.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(FWD, d));
      parts.push(ring.translate(c.x, c.y, c.z));
    }
    return merge(parts);
  };
  // 5x7 bitmap lettering, each lit pixel a small raised block
  const FONT = { I: [14, 4, 4, 4, 4, 4, 14], S: [15, 16, 16, 14, 1, 1, 30], U: [17, 17, 17, 17, 17, 17, 14], Z: [31, 1, 2, 4, 8, 16, 31],
    3: [30, 1, 1, 14, 1, 1, 30], '.': [0, 0, 0, 0, 0, 0, 4], 0: [14, 17, 19, 21, 25, 17, 14], D: [30, 17, 17, 17, 17, 17, 30],
    1: [4, 12, 4, 4, 4, 4, 14], 6: [6, 8, 16, 30, 17, 17, 14], V: [17, 17, 17, 17, 17, 10, 4], 4: [2, 6, 10, 18, 31, 2, 2],
    J: [7, 2, 2, 2, 2, 18, 12], '-': [0, 0, 0, 14, 0, 0, 0], T: [31, 4, 4, 4, 4, 4, 4], N: [17, 25, 21, 19, 17, 17, 17], E: [31, 16, 16, 30, 16, 16, 31], ' ': [0, 0, 0, 0, 0, 0, 0] };
  // text lies on a horizontal face at height y, reads toward -Z (rear), glyph tops toward -X
  const lettering = (text, xc, y, zStart, px, h) => {
    const out = [];
    [...text].forEach((ch, c) => (FONT[ch] || FONT[' ']).forEach((bits, row) => {
      for (let col = 0; col < 5; col++) if ((bits >> (4 - col)) & 1) out.push(box(xc + (row - 3) * px, y + h / 2 - 0.002, zStart - (c * 6 + col) * px, px, h + 0.004, px));
    }));
    return merge(out);
  };
  const hw = P.blockHalfW, Z0 = P.blockZ0, Z1 = P.blockZ1, zc = (Z0 + Z1) / 2, zl = Z1 - Z0;

  // ---------- oil pan (side profile extruded across the engine) ----------
  const panShape = new THREE.Shape();
  [[-0.265, 0.15], [-0.265, 0.115], [-0.19, 0.10], [-0.17, 0.0], [0.12, 0.0], [0.15, 0.10], [0.215, 0.115], [0.215, 0.15]]
    .forEach(([z, y], i) => (i ? panShape.lineTo(z, y) : panShape.moveTo(z, y)));
  const panW = 0.28;
  add('oil_pan', mergeGeometries([
    new THREE.ExtrudeGeometry(panShape, { depth: panW, bevelEnabled: false }).rotateY(-Math.PI / 2).translate(panW / 2, 0, 0).toNonIndexed(),
    box(0, 0.146, -0.025, 0.33, 0.012, 0.49).toNonIndexed(),            // flange
  ]), mat.silver, { bevel: 0.004 });
  { const g = [];
    for (const sx of [-1, 1]) for (let i = 0; i < 6; i++) g.push(box(sx * (panW / 2 + 0.002), 0.05, -0.14 + i * 0.048, 0.008, 0.085, 0.006)); // sump cooling ribs
    for (const sx of [-1, 1]) for (let i = 0; i < 9; i++) g.push(cyl(V3(sx * 0.153, 0.138, -0.25 + i * 0.056), V3(sx * 0.153, 0.126, -0.25 + i * 0.056), 0.006, 6)); // flange bolts
    add('oil_pan_details', merge(g), mat.silver); }
  add('drain_plug', cyl(V3(0.138, 0.035, 0.05), V3(0.158, 0.035, 0.05), 0.014, 6), mat.blue);

  // ---------- block, head, covers ----------
  const blockParts = [box(0, (0.15 + P.deckY) / 2, zc, 2 * hw, P.deckY - 0.15, zl)];
  for (const sx of [-1, 1]) {
    for (let i = 0; i < 5; i++) blockParts.push(box(sx * (hw + 0.004), 0.33, Z0 + 0.06 + i * 0.10, 0.012, 0.30, 0.014)); // side webs
    blockParts.push(box(sx * (hw + 0.004), 0.19, zc, 0.012, 0.03, zl - 0.04));                                            // skirt rail
    for (const z of [-0.14, 0.0, 0.14]) blockParts.push(cyl(V3(sx * hw, 0.40, z), V3(sx * (hw + 0.006), 0.40, z), 0.022, 20)); // core plugs
  }
  for (const sx of [-1, 1]) {
    blockParts.push(box(sx * (hw + 0.004), 0.47, zc, 0.012, 0.022, zl - 0.02));                           // deck rail
    for (let i = 0; i < 5; i++) blockParts.push(box(sx * (hw + 0.003), 0.25, Z0 + 0.06 + i * 0.10, 0.01, 0.014, 0.085)); // main-bearing webs
    for (let i = 0; i < 6; i++) blockParts.push(cyl(V3(sx * hw, 0.16, Z0 + 0.03 + i * 0.092), V3(sx * (hw + 0.008), 0.16, Z0 + 0.03 + i * 0.092), 0.008, 6)); // pan-rail bolts
    for (let i = 0; i < 4; i++) blockParts.push(cyl(V3(sx * hw, 0.29, Z0 + 0.11 + i * 0.10), V3(sx * (hw + 0.007), 0.29, Z0 + 0.11 + i * 0.10), 0.011, 12));  // bosses
  }
  add('block', merge(blockParts), mat.teal, { bevel: 0.002 });
  add('cylinder_head', mergeGeometries([
    box(0, (P.deckY + P.headTopY) / 2, zc, 2 * hw - 0.02, P.headTopY - P.deckY, zl),
    box(0, P.deckY + 0.004, zc, 2 * hw + 0.004, 0.008, zl + 0.004),      // head gasket line
  ]), mat.teal);
  const cw = P.coverHalfW, coverH = P.coverTopY - P.headTopY;
  { const top = P.coverTopY, g = [
      rbox(0, P.headTopY + coverH / 2 - 0.01, zc, 2 * cw, coverH + 0.02, zl - 0.01, 0.022),
      box(0, P.headTopY + 0.008, zc, 2 * cw + 0.03, 0.016, zl - 0.002),                    // perimeter flange
      rbox(-0.085, top + 0.001, -0.01, 0.05, 0.008, 0.44, 0.003),                           // raised pad under line 1
      rbox(0.035, top + 0.001, -0.03, 0.05, 0.008, 0.25, 0.003),                            // raised pad under line 2
    ];
    for (const z of [Z1 - 0.03, Z1 - 0.05, Z0 + 0.03, Z0 + 0.05]) g.push(box(0, top - 0.004, z, 2 * cw - 0.05, 0.014, 0.008)); // end ribs
    for (const sx of [-1, 1]) for (let i = 0; i < 9; i++) g.push(box(sx * (cw - 0.004), P.headTopY + coverH * 0.5, Z0 + 0.06 + i * 0.05, 0.012, coverH * 0.7, 0.008)); // side fins
    add('valve_cover', merge(g), mat.silver);
    add('cover_lettering', merge([
      lettering('ISUZU 3.0 DDI 16V', -0.085, top + 0.005, 0.165, 0.0034, 0.0025),
      lettering('4JJ1-TUNED', 0.035, top + 0.005, 0.07, 0.0034, 0.0025),
    ]), mat.black); }
  P.ports.forEach((z, i) => add(`injector_cap_${i + 1}`, cyl(V3(-0.028, P.coverTopY - 0.004, z), V3(-0.028, P.coverTopY + 0.016, z), 0.017, 20), mat.black));
  add('oil_filler_cap', cyl(V3(0.07, P.coverTopY - 0.004, 0.18), V3(0.07, P.coverTopY + 0.022, 0.18), 0.026, 24), mat.blue);
  let nb = 0;
  for (const sx of [-1, 1]) for (const z of [-0.23, -0.12, 0.0, 0.12, 0.23]) {
    add(`cover_bolt_${++nb}`, cyl(V3(sx * (cw + 0.006), P.headTopY + 0.012, z - 0.01), V3(sx * (cw + 0.006), P.headTopY + 0.026, z - 0.01), 0.007, 6), mat.steel);
  }
  const tcZ = 0.31; // front face of the timing cover
  add('timing_cover', rbox(0, 0.375, (Z1 + tcZ) / 2, 2 * hw - 0.01, 0.45, tcZ - Z1 + 0.01, 0.01), mat.teal);

  for (const [n, x] of [['left', -0.065], ['right', 0.065]]) add(`cam_cap_${n}`, lathe([[0, tcZ - 0.004], [0.05, tcZ - 0.004], [0.05, tcZ + 0.006], [0.04, tcZ + 0.012], [0, tcZ + 0.012]], V3(x, 0.545, 0), FWD, 40), mat.purple);
  { const g = [];
    for (const sx of [-1, 1]) for (let i = 0; i < 7; i++) g.push(cyl(V3(sx * (hw - 0.02), 0.18 + i * 0.062, tcZ - 0.003), V3(sx * (hw - 0.02), 0.18 + i * 0.062, tcZ + 0.006), 0.006, 6));
    add('timing_cover_bolts', merge(g), mat.steel); }

  // ---------- flywheel housing, flywheel, clutch ----------
  const C = V3(0, P.CY, 0);
  add('bellhousing', lathe([[0.14, -0.27], [0.20, -0.27], [0.20, -0.295], [0.193, -0.30], [0.183, -0.40], [0.170, -0.40], [0.180, -0.30], [0.14, -0.30], [0.14, -0.27]], C, FWD, 72), mat.silver);
  add('flywheel', lathe([[0.03, -0.335], [0.03, -0.30], [0.162, -0.30], [0.167, -0.31], [0.167, -0.325], [0.162, -0.335], [0.03, -0.335]], C, FWD, 96), mat.steel);
  add('clutch_cover', lathe([[0.035, -0.335], [0.155, -0.335], [0.155, -0.36], [0.12, -0.385], [0.07, -0.375], [0.035, -0.36], [0.035, -0.335]], C, FWD, 64), mat.clutch);
  add('clutch_hub', lathe([[0, -0.33], [0.036, -0.33], [0.036, -0.365], [0.02, -0.375], [0, -0.375]], C, FWD, 32), mat.steel);
  { const ribs = [], teeth = [], fingers = [], pb = [];
    for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI * 2;
      ribs.push(box(0, 0.188, -0.35, 0.008, 0.014, 0.095).rotateZ(a).translate(0, P.CY, 0)); }
    for (let i = 0; i < 72; i++) { const a = (i / 72) * Math.PI * 2;
      teeth.push(box(0, 0.168, -0.3175, 0.007, 0.008, 0.013).rotateZ(a).translate(0, P.CY, 0)); }
    for (let i = 0; i < 18; i++) { const a = (i / 18) * Math.PI * 2;
      fingers.push(box(0, 0.068, -0.378, 0.011, 0.062, 0.005).rotateZ(a).translate(0, P.CY, 0)); }
    for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2 + 0.3;
      pb.push(cyl(V3(0.142 * Math.cos(a), P.CY + 0.142 * Math.sin(a), -0.358), V3(0.142 * Math.cos(a), P.CY + 0.142 * Math.sin(a), -0.37), 0.007, 6)); }
    add('bellhousing_ribs', merge(ribs), mat.silver);
    add('ring_gear', merge(teeth), mat.steel);
    add('clutch_fingers', merge(fingers), mat.steel);
    add('clutch_bolts', merge(pb), mat.steel); }
  for (let i = 0; i < 8; i++) { // bellhousing bolts
    const a = (i / 8) * Math.PI * 2 + 0.2, x = 0.19 * Math.cos(a), y = P.CY + 0.19 * Math.sin(a);
    add(`bell_bolt_${i + 1}`, cyl(V3(x, y, -0.296), V3(x, y, -0.31), 0.008, 6), mat.steel);
  }

  // ---------- front accessory drive ----------
  const pz0 = tcZ - 0.004, beltZ0 = 0.328, beltZ1 = 0.348;
  const pulleys = [ // name, x, y, radius, front face z, material, belt?
    ['crank_pulley', 0, P.CY, 0.085, 0.40, mat.silver, true],
    ['pump_pulley_left', -0.125, 0.465, 0.064, 0.362, mat.silver, true],
    ['water_pump_pulley', 0.0, 0.43, 0.048, 0.362, mat.silver, false],
    ['cam_pulley_right', 0.11, 0.465, 0.06, 0.362, mat.silver, true],
    ['idler_pulley', -0.085, 0.33, 0.034, 0.36, mat.purple, false],
    ['tensioner_pulley', 0.078, 0.345, 0.045, 0.36, mat.purple, false],
    ['alternator_pulley', -0.235, 0.40, 0.034, 0.362, mat.silver, true],
    ['ac_pulley', 0.225, 0.36, 0.05, 0.362, mat.silver, true],
  ];
  const { Brush, Evaluator, SUBTRACTION } = addons.CSG;
  const windowed = (geo, x, y, r) => { // cut 5 lightening windows through the pulley web
    const ev = new Evaluator(); ev.attributes = ['position', 'normal'];
    let cur = new Brush(geo); cur.updateMatrixWorld();
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * Math.PI * 2 + 0.3;
      const h = new Brush(cyl(V3(x + r * 0.5 * Math.cos(a), y + r * 0.5 * Math.sin(a), 0.30), V3(x + r * 0.5 * Math.cos(a), y + r * 0.5 * Math.sin(a), 0.42), r * 0.15, 20)); h.updateMatrixWorld();
      cur = ev.evaluate(cur, h, SUBTRACTION);
    }
    const g = cur.geometry.clone(); g.clearGroups(); return g;
  };
  for (const [name, x, y, r, zf, m] of pulleys) {
    const o = V3(x, y, 0);
    const holes = name === 'pump_pulley_left' || name === 'cam_pulley_right';
    const shape = (g) => (holes ? windowed(g, x, y, r) : g);
    add(name, shape(lathe([ // shaft boss -> web -> grooved rim -> recessed face
      [0, pz0], [r * 0.32, pz0], [r * 0.32, beltZ0 - 0.006], [r, beltZ0 - 0.006], [r, beltZ0], [r - 0.004, beltZ0 + 0.003],
      [r - 0.004, beltZ1 - 0.003], [r, beltZ1], [r, zf - 0.004], [r - 0.006, zf], [r * 0.72, zf], [r * 0.66, zf - 0.012],
      [r * 0.3, zf - 0.012], [r * 0.24, zf], [0, zf],
    ], o, FWD, 48)), m);
  }
  { // hub bolts on the crank damper, spoke windows hinted by raised bosses on the upper pulleys
    const g = [];
    for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2; g.push(cyl(V3(0.03 * Math.cos(a), P.CY + 0.03 * Math.sin(a), 0.385), V3(0.03 * Math.cos(a), P.CY + 0.03 * Math.sin(a), 0.396), 0.006, 6)); }
    add('pulley_details', merge(g), mat.darkSilver); }
  { // serpentine belt: convex hull around the driven pulleys, 5 mm thick
    const hull = (off) => {
      const pts = [];
      for (const [, x, y, r, , , on] of pulleys) if (on) for (let k = 0; k < 40; k++) {
        const a = (k / 40) * Math.PI * 2; pts.push([x + (r - 0.004 + off) * Math.cos(a), y + (r - 0.004 + off) * Math.sin(a)]);
      }
      pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
      const lo = [], up = [];
      for (const p of pts) { while (lo.length > 1 && cr(lo.at(-2), lo.at(-1), p) <= 0) lo.pop(); lo.push(p); }
      for (const p of pts.reverse()) { while (up.length > 1 && cr(up.at(-2), up.at(-1), p) <= 0) up.pop(); up.push(p); }
      return lo.slice(0, -1).concat(up.slice(0, -1));
    };
    const outer = hull(0.005), inner = hull(0.0005);
    const s = new THREE.Shape(outer.map(([x, y]) => new THREE.Vector2(x, y)));
    s.holes.push(new THREE.Path(inner.reverse().map(([x, y]) => new THREE.Vector2(x, y))));
    add('drive_belt', new THREE.ExtrudeGeometry(s, { depth: beltZ1 - beltZ0 - 0.008, bevelEnabled: false }).translate(0, 0, beltZ0 + 0.004), mat.black);
  }
  const finned = (r, z0, z1, n) => { // ribbed cylindrical case profile
    const loop = [[0, z0]];
    for (let i = 0; i < n; i++) {
      const a = z0 + ((z1 - z0) * i) / n, b = z0 + ((z1 - z0) * (i + 1)) / n, g = (b - a) * 0.3;
      loop.push([r, a], [r, b - g], [r - 0.006, b - g], [r - 0.006, b]);
    }
    loop.push([0, z1]);
    return loop;
  };
  add('alternator', mergeGeometries([
    lathe(finned(0.062, 0.19, pz0 + 0.002, 6), V3(-0.235, 0.40, 0), FWD, 32),
    box(-0.185, 0.40, 0.25, 0.05, 0.05, 0.08),                           // bracket to the block
    ...Array.from({ length: 16 }, (_, i) => box(0, 0.058, 0.205, 0.006, 0.014, 0.022).rotateZ((i / 16) * Math.PI * 2).translate(-0.235, 0.40, 0)), // rear vent fins
    cyl(V3(-0.235, 0.40, 0.17), V3(-0.235, 0.40, 0.192), 0.02, 16),                                              // regulator cap
  ].map((g) => g.index ? g.toNonIndexed() : g)), mat.silver);
  add('ac_compressor', mergeGeometries([
    lathe(finned(0.056, 0.15, pz0 + 0.002, 4), V3(0.225, 0.36, 0), FWD, 32),
    box(0.18, 0.36, 0.23, 0.04, 0.06, 0.10),
  ].map((g) => g.toNonIndexed())), mat.silver);

  // ---------- mounts, pump, filter, starter ----------
  for (const sx of [-1, 1]) {
    const side = sx < 0 ? 'exhaust' : 'intake';
    add(`engine_mount_${side}`, mergeGeometries([
      box(sx * (hw + 0.03), 0.275, 0.04, 0.06, 0.07, 0.10), box(sx * (hw + 0.045), 0.235, 0.04, 0.05, 0.03, 0.08),
    ]), mat.darkSilver, { bevel: 0.003 });
    add(`mount_rubber_${side}`, cyl(V3(sx * (hw + 0.042), 0.17, 0.04), V3(sx * (hw + 0.042), 0.222, 0.04), 0.03, 24), mat.black);
  }
  add('injection_pump', mergeGeometries([
    rbox(hw + 0.045, 0.34, -0.12, 0.09, 0.10, 0.13, 0.008), cyl(V3(hw + 0.045, 0.39, -0.15), V3(hw + 0.045, 0.42, -0.15), 0.022, 16),
    cyl(V3(hw + 0.045, 0.39, -0.09), V3(hw + 0.045, 0.42, -0.09), 0.022, 16),
  ].map((g) => g.toNonIndexed())), mat.silver);
  add('oil_filter', mergeGeometries([cyl(V3(hw - 0.002, 0.23, -0.20), V3(hw + 0.02, 0.23, -0.20), 0.03, 24), cyl(V3(hw + 0.02, 0.23, -0.20), V3(hw + 0.075, 0.23, -0.20), 0.038, 24)]), mat.blue);
  add('starter_motor', mergeGeometries([cyl(V3(-hw - 0.042, 0.17, -0.272), V3(-hw - 0.042, 0.17, -0.12), 0.04, 24), cyl(V3(-hw - 0.042, 0.225, -0.25), V3(-hw - 0.042, 0.225, -0.17), 0.022, 16)]), mat.darkSilver);

  // ---------- intake side (+X): plenum, runners, fuel ----------
  const plX = 0.30, plY = 0.615, plR = 0.042;
  add('intake_plenum', mergeGeometries([
    cyl(V3(plX, plY, -0.215), V3(plX, plY, 0.315), plR, 32),
    lathe([[0, 0.315], [plR, 0.315], [plR * 0.8, 0.33], [0, 0.335]], V3(plX, plY, 0), FWD, 32),  // domed ends
    lathe([[0, 0.215], [plR, 0.215], [plR * 0.8, 0.23], [0, 0.235]], V3(plX, plY, 0), BACK, 32),
  ].map((g) => g.toNonIndexed())), mat.titan, { smooth: true });
  P.ports.forEach((z, i) => add(`intake_runner_${i + 1}`,
    tube([V3(plX - 0.005, plY - 0.025, z), V3(0.25, 0.56, z), V3(0.21, 0.552, z), V3(hw - 0.016, 0.555, z)], 0.021, 16), mat.darkSilver));
  add('blow_off_valve', mergeGeometries([ // purple, horizontal on the outer side of the plenum (plan view)
    cyl(V3(plX + plR - 0.006, plY, -0.03), V3(plX + 0.062, plY, -0.03), 0.018, 20), cyl(V3(plX + 0.058, plY, -0.03), V3(plX + 0.085, plY, -0.03), 0.03, 24),
  ]), mat.purple);
  add('fuel_rail', mergeGeometries([
    cyl(V3(hw + 0.012, 0.515, -0.22), V3(hw + 0.012, 0.515, 0.22), 0.011, 16),
    ...P.ports.map((z) => box(hw - 0.002, 0.515, z + 0.045, 0.02, 0.016, 0.02)),
  ].map((g) => g.toNonIndexed())), mat.silver);
  add('fuel_line_pump_rail', tube([V3(hw + 0.045, 0.415, -0.15), V3(hw + 0.06, 0.46, -0.16), V3(hw + 0.04, 0.50, -0.17), V3(hw + 0.014, 0.515, -0.18)], 0.005, 8), mat.steel);
  add('fuel_line_feed', tube([V3(hw + 0.045, 0.415, -0.09), V3(hw + 0.075, 0.45, -0.02), V3(hw + 0.07, 0.44, 0.10), V3(hw + 0.02, 0.47, 0.20), V3(hw - 0.004, 0.47, 0.22)], 0.006, 8), mat.blue);

  // ---------- turbochargers ----------
  // o = compressor wheel centre, axis points from the compressor toward the turbine, s = compressor radius
  // snail-shell housing: a tube whose section grows around the wheel, ending in a tangential outlet.
  // Axis is +/-Z here, so the scroll lives in the world XY plane at axial offset a.
  const volute = (o, axis, s, a, rc, r0, r1, stub) => {
    const pts = [], c = o.clone().addScaledVector(axis, a * s), N = 22, span = 5.6;
    for (let i = 0; i <= N; i++) {
      const t = i / N, th = -Math.PI / 2 - span * (1 - t), rr = (rc + r0 + (r1 - r0) * t) * s;
      pts.push(V3(c.x + rr * Math.cos(th), c.y + rr * Math.sin(th), c.z));
    }
    const end = pts[N];
    pts.push(V3(end.x + stub * s * 0.5, end.y, end.z), V3(end.x + stub * s, end.y, end.z)); // outlet leaves toward +X at the bottom
    return tube(pts, r1 * s, 14, 90, (t) => Math.min(1, (r0 + (r1 - r0) * Math.min(1, t * 1.12)) / r1));
  };
  const turbo = (n, o, axis, s) => {
    // put a geometry modelled around +Z onto the turbo axis at axial offset a
    const place = (g, a) => { g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(FWD, axis)); const p = o.clone().addScaledVector(axis, a); return g.translate(p.x, p.y, p.z); };
    add(`turbo_${n}_compressor`, mergeGeometries([
      lathe([[0.30 * s, -0.8 * s], [0.44 * s, -0.8 * s], [0.47 * s, -0.36 * s], [0.66 * s, -0.30 * s], [0.66 * s, 0.04 * s],
        [0.60 * s, 0.12 * s], [0.22 * s, 0.12 * s], [0.22 * s, -0.04 * s], [0.30 * s, -0.10 * s], [0.30 * s, -0.8 * s]], o, axis, 48),
      lathe([[0, -0.50 * s], [0.07 * s, -0.47 * s], [0.10 * s, -0.36 * s], [0.27 * s, -0.10 * s], [0.27 * s, 0.0], [0, 0.0]], o, axis, 24), // wheel + nut
      volute(o, axis, s, -0.11, 0.52, 0.09, 0.24, 0.35),                                              // volute scroll + outlet
      ...Array.from({ length: 9 }, (_, i) => place(new THREE.BoxGeometry(0.2 * s, 0.045 * s, 0.26 * s).translate(0.17 * s, 0, 0).rotateZ((i / 9) * Math.PI * 2 + 0.3), -0.22 * s)), // blades
    ].map((g) => g.index ? g.toNonIndexed() : g)), mat.silver, { smooth: true });
    add(`turbo_${n}_clamps`, merge([place(new THREE.TorusGeometry(0.40 * s, Math.max(0.045 * s, 0.0045), 8, 32), 0.11 * s), place(new THREE.TorusGeometry(0.40 * s, Math.max(0.045 * s, 0.0045), 8, 32), 0.47 * s)]), mat.steel);
    add(`turbo_${n}_core`, lathe([[0, 0.10 * s], [0.38 * s, 0.10 * s], [0.38 * s, 0.22 * s], [0.30 * s, 0.26 * s], [0.30 * s, 0.36 * s], [0.38 * s, 0.40 * s], [0.38 * s, 0.50 * s], [0, 0.50 * s]], o, axis, 32), mat.darkSilver);
    add(`turbo_${n}_turbine`, lathe([[0.26 * s, 0.46 * s], [0.60 * s, 0.46 * s], [0.68 * s, 0.56 * s], [0.68 * s, 0.82 * s], [0.60 * s, 0.94 * s],
      [0.42 * s, 0.98 * s], [0.40 * s, 1.25 * s], [0.30 * s, 1.25 * s], [0.30 * s, 0.80 * s], [0.26 * s, 0.70 * s], [0.26 * s, 0.46 * s]], o, axis, 48), mat.turbine, { smooth: true });
    add(`turbo_${n}_scroll`, volute(o, axis, s, 0.70, 0.50, 0.10, 0.215, 0.05), mat.turbine, { smooth: true });
    return { o, s, outlet: o.clone().addScaledVector(axis, 1.2 * s), turbineC: o.clone().addScaledVector(axis, 0.7 * s) };
  };
  const T1 = turbo(1, V3(-0.255, 0.63, 0.26), BACK, 0.10);
  const T2 = turbo(2, V3(-0.25, 0.655, 0.03), BACK, 0.07);
  const T3 = turbo(3, V3(-0.275, 0.655, -0.18), BACK, 0.095);
  const T4 = turbo(4, V3(0.215, 0.70, 0.20), BACK, 0.055);

  // ---------- exhaust side (-X): manifold, risers, downpipes, collector ----------
  const logX = -0.215, logY = 0.50;
  add('exhaust_manifold', mergeGeometries([
    cyl(V3(logX, logY, -0.225), V3(logX, logY, 0.225), 0.026, 24),
    ...P.ports.map((z) => tube([V3(-hw + 0.016, 0.555, z), V3(-0.185, 0.548, z), V3(logX, logY + 0.004, z)], 0.021, 14).toNonIndexed()),
  ].map((g) => g.index ? g.toNonIndexed() : g)), mat.turbine);
  [T1, T2, T3].forEach((t, i) => add(`turbine_feed_${i + 1}`,
    tube([V3(logX, logY + 0.01, t.turbineC.z), V3(logX - 0.02, (logY + t.turbineC.y - 0.8 * t.s) / 2, t.turbineC.z), V3(t.turbineC.x, t.turbineC.y - 0.62 * t.s, t.turbineC.z)], 0.022, 14), mat.turbine));
  const col = V3(-0.27, 0.21, -0.33);
  add('downpipe_1', pipe([T1.outlet, V3(-0.315, 0.58, 0.09), V3(-0.342, 0.45, -0.03), V3(-0.335, 0.30, -0.21), col], 0.034), mat.titan);
  add('downpipe_2', pipe([T2.outlet, V3(-0.32, 0.635, -0.06), V3(-0.34, 0.50, -0.12), V3(-0.325, 0.31, -0.27), col], 0.027), mat.titan);
  add('downpipe_3', pipe([T3.outlet, V3(-0.335, 0.60, -0.345), V3(-0.335, 0.40, -0.36), V3(-0.30, 0.27, -0.352), col], 0.03), mat.titan);
  add('exhaust_collector', mergeGeometries([
    cyl(V3(-0.273, 0.215, -0.30), V3(-0.262, 0.20, -0.405), 0.045, 28), cyl(V3(-0.262, 0.20, -0.405), V3(-0.261, 0.199, -0.415), 0.05, 28),
  ]), mat.titan);
  const wgZ = T2.turbineC.z;
  add('wastegate_1', mergeGeometries([ // purple, standing on the inboard top of turbo 2's turbine housing
    cyl(V3(-0.20, 0.69, wgZ), V3(-0.192, 0.755, wgZ), 0.016, 16), cyl(V3(-0.193, 0.75, wgZ), V3(-0.19, 0.785, wgZ), 0.03, 24),
    lathe([[0, 0], [0.03, 0], [0.019, 0.014], [0, 0.014]], V3(-0.19, 0.785, wgZ), V3(0.08, 1, 0), 24),
  ].map((g) => g.toNonIndexed())), mat.purple);
  add('wastegate_2', mergeGeometries([ // purple, sticks out sideways from downpipe 2 (widest point of the plan view)
    cyl(V3(-0.34, 0.50, -0.12), V3(-0.385, 0.50, -0.12), 0.015, 16), cyl(V3(-0.378, 0.50, -0.12), V3(-0.41, 0.50, -0.12), 0.027, 24),
  ]), mat.purple);

  // ---------- 4th turbo plumbing + charge pipes ----------
  add('exhaust_crossover', tube([V3(logX, logY, -0.21), V3(-0.20, 0.57, -0.295), V3(0.0, 0.585, -0.30), V3(0.17, 0.60, -0.295),
    V3(0.212, 0.645, -0.20), V3(0.212, 0.640, 0.10), V3(0.214, 0.652, 0.148), V3(0.215, 0.672, T4.turbineC.z)], 0.018, 14), mat.turbine);
  // turbo 4 dumps over the plenum and down the intake side; gold external wastegate on it
  add('downpipe_4', pipe([T4.outlet, V3(0.235, 0.716, 0.095), V3(0.30, 0.715, 0.07), V3(0.364, 0.647, 0.06), V3(0.36, 0.50, 0.05), V3(0.335, 0.405, 0.035), V3(0.275, 0.378, 0.025), V3(0.225, 0.385, 0.02)], 0.025), mat.titan);
  add('wastegate_gold', mergeGeometries([
    cyl(V3(0.36, 0.50, 0.05), V3(0.36, 0.50, 0.11), 0.014, 16), cyl(V3(0.36, 0.50, 0.105), V3(0.36, 0.50, 0.15), 0.026, 24),
  ]), mat.gold);
  add('charge_pipe_front', pipe([V3(-0.255, 0.555, 0.25), V3(-0.205, 0.61, 0.322), V3(-0.10, 0.642, 0.332), V3(0.14, 0.642, 0.332),
    V3(0.24, 0.635, 0.325), V3(plX - 0.015, plY, 0.30)], 0.024), mat.titan);
  add('charge_pipe_rear', pipe([V3(-0.205, 0.675, -0.185), V3(-0.18, 0.69, -0.27), V3(0.0, 0.69, -0.30), V3(0.24, 0.67, -0.285), V3(plX - 0.01, plY + 0.015, -0.19)], 0.02), mat.titan);
  // two-stage link: turbo 2's compressor feeds turbo 3's inlet
  add('charge_pipe_mid', tube([V3(-0.30, 0.66, 0.03), V3(-0.335, 0.70, -0.03), V3(-0.305, 0.705, -0.08), V3(-0.277, 0.66, -0.125)], 0.013, 12), mat.titan);
  add('charge_pipe_4', tube([V3(0.25, 0.68, 0.20), V3(0.285, 0.655, 0.195), V3(0.297, 0.635, 0.19)], 0.016, 14), mat.titan);
  // ---------- finishing detail ----------
  mat.tint = M(0x5b4bd6, 0.3, 0.9); mat.braid = M(0x8f949a, 0.5, 0.7); mat.red = M(0xc0222b, 0.4, 0.5);
  // heat-tinted titanium at the plenum ends and the front crossover (blue/purple in the reference)
  add('plenum_tint_front', cyl(V3(plX, plY, 0.275), V3(plX, plY, 0.312), plR + 0.0015, 32), mat.tint);
  add('plenum_tint_rear', cyl(V3(plX, plY, -0.212), V3(plX, plY, -0.175), plR + 0.0015, 32), mat.tint);
  add('crossover_tint', tube([V3(0.02, 0.642, 0.332), V3(0.08, 0.642, 0.332), V3(0.14, 0.642, 0.332)], 0.0255, 16), mat.tint);
  // braided oil feed lines with AN fittings: block gallery -> each turbo core
  [[T1, -1], [T2, -1], [T3, -1], [T4, 1]].forEach(([t, sx], i) => {
    const core = t.o.clone().addScaledVector(BACK, 0.3 * t.s), top = core.clone().add(V3(0, 0.36 * t.s, 0));
    const src = V3(sx * (hw - 0.012), 0.60, core.z + 0.02);
    add(`oil_feed_${i + 1}`, tube([src, V3(sx * (hw + 0.012), 0.625, core.z + 0.015), V3((src.x + top.x) / 2, top.y + 0.03, core.z + 0.008), top.clone().add(V3(0, 0.012, 0)), top], 0.0045, 8), mat.braid);
    add(`oil_fitting_${i + 1}`, cyl(top.clone().add(V3(0, -0.004, 0)), top.clone().add(V3(0, 0.014, 0)), 0.008, 6), i % 2 ? mat.red : mat.blue);
  });
  // injector hard lines from the rail up to the head, dipstick, breather
  P.ports.forEach((z, i) => add(`injector_line_${i + 1}`, tube([V3(hw + 0.012, 0.52, z - 0.03), V3(hw + 0.02, 0.56, z - 0.035), V3(hw + 0.002, 0.60, z - 0.04), V3(hw - 0.02, 0.612, z - 0.04)], 0.0045, 8), mat.steel));
  add('dipstick', merge([tube([V3(-hw + 0.01, 0.20, 0.13), V3(-hw - 0.03, 0.30, 0.135), V3(-hw - 0.028, 0.45, 0.14), V3(-hw - 0.02, 0.535, 0.14)], 0.005, 8),
    new THREE.TorusGeometry(0.012, 0.0045, 8, 20).rotateY(Math.PI / 2).translate(-hw - 0.02, 0.549, 0.14)]), mat.gold);
  add('breather_hose', tube([V3(0.09, P.coverTopY - 0.01, -0.20), V3(0.11, P.coverTopY + 0.02, -0.215), V3(0.19, 0.70, -0.235), V3(0.265, 0.655, -0.20), V3(plX - 0.02, plY + 0.02, -0.15)], 0.009, 10), mat.black);
  return root;
}
