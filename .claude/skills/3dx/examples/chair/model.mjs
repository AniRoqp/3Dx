// Example: wooden dining chair. Every dimension is a named parameter in metres and every
// position is DERIVED from its neighbours, so parts touch by construction.
export default function build({ THREE, addons, params }) {
  const P = {
    seatW: 0.44, seatD: 0.42, seatT: 0.035, seatTop: 0.46,
    leg: 0.04, backH: 0.44, backTilt: 0, slats: 3, slatW: 0.05, slatT: 0.016, railH: 0.07,
    stretcherH: 0.022, stretcherY: 0.16, ...params,
  };
  const wood = new THREE.MeshStandardMaterial({ color: 0x8a5a2b, roughness: 0.65, metalness: 0 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x5e3b1a, roughness: 0.7, metalness: 0 });
  const root = new THREE.Group();
  root.name = 'chair';
  const add = (name, geo, mat, x, y, z, extras = {}) => {
    const m = new THREE.Mesh(geo, mat);
    m.name = name;
    m.position.set(x, y, z);
    m.userData = extras; // read by the Blender stage (bevel / subdivision / smooth)
    root.add(m);
    return m;
  };
  const seatBottom = P.seatTop - P.seatT;
  // seat: rounded slab, top at seatTop
  add('seat', new addons.RoundedBoxGeometry(P.seatW, P.seatT, P.seatD, 3, 0.008), wood, 0, seatBottom + P.seatT / 2, 0);

  // legs: inset by half a leg from the seat edge; front legs stop under the seat,
  // back legs run up to carry the backrest. +Z is the front.
  const lx = P.seatW / 2 - P.leg / 2, lz = P.seatD / 2 - P.leg / 2;
  const backTop = P.seatTop + P.backH;
  for (const sx of [-1, 1]) {
    const side = sx < 0 ? 'left' : 'right';
    add(`leg_front_${side}`, new THREE.BoxGeometry(P.leg, seatBottom, P.leg), dark, sx * lx, seatBottom / 2, lz, { bevel: 0.003 });
    add(`leg_back_${side}`, new THREE.BoxGeometry(P.leg, backTop, P.leg), dark, sx * lx, backTop / 2, -lz, { bevel: 0.003 });
    // side stretchers span exactly between the inner faces of front and back legs
    add(`stretcher_${side}`, new THREE.BoxGeometry(P.leg * 0.5, P.stretcherH, 2 * lz - P.leg), dark, sx * lx, P.stretcherY, 0);
  }
  // backrest: top rail between the back legs, slats from the seat top up to the rail
  const innerW = 2 * lx - P.leg;
  const railY = backTop - P.railH / 2;
  add('back_rail_top', new THREE.BoxGeometry(innerW, P.railH, P.leg * 0.6), wood, 0, railY, -lz, { bevel: 0.004 });
  const slatBottom = P.seatTop, slatTop = backTop - P.railH;
  for (let i = 0; i < P.slats; i++) {
    const x = (i - (P.slats - 1) / 2) * (innerW / P.slats);
    add(`back_slat_${i + 1}`, new THREE.BoxGeometry(P.slatW, slatTop - slatBottom, P.slatT), wood, x, (slatTop + slatBottom) / 2, -lz);
  }
  return root;
}
