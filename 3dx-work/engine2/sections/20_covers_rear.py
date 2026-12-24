"""Section 20 — covers & rear: valve cover, timing cover, bellhousing, flywheel + ring gear, clutch, starter.

Engine coordinates (x right, y up, z front), metres.  Numbers come from PARTS.md.
"""
import math

# ----------------------------------------------------------------------------- datums
CY = 0.250                                  # crank axis height (x = 0)
CYL_Z = (0.20, 0.07, -0.06, -0.19)          # cylinder centres

# valve cover
VC_SEAT = 0.620                             # head top face
VC_FL_TOP = 0.630                           # flange thickness 10 mm
VC_HX, VC_Z0, VC_Z1 = 0.145, -0.265, 0.245  # footprint
VC_CZ = (VC_Z0 + VC_Z1) / 2
VC_BODY_HX, VC_BODY_HZ = 0.126, 0.238       # raised body (inside the bolt flange)
VC_DECK = 0.708                             # lower tier top (lettering deck)
VC_SPINE = 0.733                            # central spine top
VC_BOSS = 0.640                             # bolt boss top (bolt seat)
VC_BOLT_X = 0.136

# timing cover
TC_Z0, TC_FACE = 0.250, 0.315
TC_FL = 0.261                               # flange front
TC_BOSS = 0.266                             # bolt boss front (seat)
CAM = ((-0.065, 0.545), (0.065, 0.545))

# bellhousing / rear
BH_Z = -0.270                               # mating face
BH_FL_T = 0.012
BH_R = 0.215
BH_BOLT_R = 0.201

# starter
ST_B = (-0.222, 0.178)                      # motor axis
ST_N = (-0.198, 0.128)                      # pinion nose axis (offset gear reduction)
ST_S = (-0.212, 0.2305)                     # solenoid axis


# ----------------------------------------------------------------------------- mesh helpers (all through kit)
def _mesh(k, name, pts, faces, material):
    return k._new(name, [k.V(*p) for p in pts], faces, material)


def _extrude(k, name, outline, axis, a0, a1, material):
    """Prism: outline of (u, v) swept from a0 to a1 along `axis`.
    axis 'z': (u,v)=(x,y);  axis 'y': (u,v)=(x,z);  axis 'x': (u,v)=(z,y)."""
    def P(u, v, w):
        return {"z": (u, v, w), "y": (u, w, v), "x": (w, v, u)}[axis]
    n = len(outline)
    pts = [P(u, v, a0) for u, v in outline] + [P(u, v, a1) for u, v in outline]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [tuple(range(n)), tuple(range(n, 2 * n))]
    return _mesh(k, name, pts, faces, material)


def _loft(k, name, rings, material):
    n = len(rings[0])
    pts = [p for r in rings for p in r]
    faces = []
    for a in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((a * n + i, a * n + j, (a + 1) * n + j, (a + 1) * n + i))
    faces.append(tuple(range(n)))
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return _mesh(k, name, pts, faces, material)


def _rrect(cu, cv, hu, hv, r, n=6):
    """Rounded rectangle outline, counter-clockwise."""
    r = max(min(r, hu - 1e-4, hv - 1e-4), 1e-4)
    out = []
    for qi, (su, sv) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for s in range(n + 1):
            a = math.pi / 2 * (qi + s / n)
            out.append((cu + su * (hu - r) + r * math.cos(a), cv + sv * (hv - r) + r * math.sin(a)))
    return out


def _round_poly(pts, r, n=4):
    out = []
    m = len(pts)
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % m]
        la = math.hypot(a[0] - p[0], a[1] - p[1])
        lb = math.hypot(b[0] - p[0], b[1] - p[1])
        d = min(r, 0.45 * la, 0.45 * lb)
        p0 = (p[0] + (a[0] - p[0]) / la * d, p[1] + (a[1] - p[1]) / la * d)
        p1 = (p[0] + (b[0] - p[0]) / lb * d, p[1] + (b[1] - p[1]) / lb * d)
        for s in range(n + 1):
            t = s / n
            out.append(tuple((1 - t) ** 2 * p0[c] + 2 * t * (1 - t) * p[c] + t * t * p1[c] for c in (0, 1)))
    return out


def _cast_block(k, name, cx, cz, hx, hz, y0, y1, draft, cr, fil, material, steps=5):
    """A cast boss/tier standing on y0: drafted walls, rounded plan corners, filleted top edge."""
    rings = []

    def ring(y, inset):
        return [(u, y, v) for u, v in _rrect(cx, cz, hx - inset, hz - inset, max(cr - inset, 0.002), 7)]
    rings.append(ring(y0, 0.0))
    rings.append(ring(y1 - fil, draft))
    for s in range(1, steps + 1):
        a = math.pi / 2 * s / steps
        rings.append(ring(y1 - fil + fil * math.sin(a), draft + fil * (1 - math.cos(a))))
    return k.smooth(_loft(k, name, rings, material), 40)


def _polar(c, rho, tau, th):
    return (c[0] + rho * math.cos(th) - tau * math.sin(th), c[1] + rho * math.sin(th) + tau * math.cos(th))


def _ring_gear(k, name, c, z0, z1, r_in, r_root, r_tip, teeth, material):
    outer, inner = [], []
    for t in range(teeth):
        for frac, rr in ((0.10, r_root), (0.33, r_tip), (0.67, r_tip), (0.90, r_root)):
            a = 2 * math.pi * (t + frac) / teeth
            outer.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
            inner.append((c[0] + r_in * math.cos(a), c[1] + r_in * math.sin(a)))
    n = len(outer)
    pts = ([(x, y, z0) for x, y in outer] + [(x, y, z1) for x, y in outer] +
           [(x, y, z0) for x, y in inner] + [(x, y, z1) for x, y in inner])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j, n + i), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i),
                  (i, j, 2 * n + j, 2 * n + i), (n + i, n + j, 3 * n + j, 3 * n + i)]
    return _mesh(k, name, pts, faces, material)


def _clean(k):
    """Weld coincident vertices and drop zero-area slivers left by boolean + bevel (keeps every part a closed solid)."""
    import bmesh
    for ob in k.objects(k.SECTION):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1.5e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1.5e-5)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()


# ----------------------------------------------------------------------------- valve cover
def _valve_cover(k, M):
    silver, bright, black, blue, steel = M["silver"], M["bright"], M["black"], M["blue"], M["steel"]
    pcs = []
    # bolt flange on the head
    fl = _extrude(k, "_vc_flange", _rrect(0, VC_CZ, VC_HX, (VC_Z1 - VC_Z0) / 2, 0.014), "y", VC_SEAT, VC_FL_TOP, silver)
    pcs.append(k.bevel(fl, 0.0015, 2))
    # lower tier, spine, front cam-gear hump (stepped top)
    pcs.append(_cast_block(k, "_vc_body", 0, -0.010, VC_BODY_HX, VC_BODY_HZ, VC_SEAT, VC_DECK, 0.005, 0.024, 0.008, silver))
    pcs.append(_cast_block(k, "_vc_spine", 0, -0.016, 0.044, 0.220, 0.700, VC_SPINE, 0.003, 0.018, 0.005, silver))
    pcs.append(_cast_block(k, "_vc_hump", 0, 0.208, 0.100, 0.015, 0.700, 0.722, 0.002, 0.010, 0.004, silver))
    # machined lettering plinths on the deck, either side of the spine
    for nm, cx, cz, hz in (("l", -0.079, -0.010, 0.185), ("r", 0.0815, 0.011, 0.127)):
        p = _extrude(k, f"_vc_plinth_{nm}", _rrect(cx, cz, 0.0295, hz, 0.006), "y", 0.7065, 0.7098, M["panel"])
        pcs.append(k.bevel(p, 0.0008, 1))
    # lettering: reads toward -z, letter tops toward -x
    pcs.append(k.text("_vc_text_isuzu", "ISUZU 3.0 Ddi 16V", (-0.064, 0.7094, 0.158), (0, 0, -1), (-1, 0, 0), 0.030, 0.0034, bright))
    pcs.append(k.text("_vc_text_tuned", "4JJ1-TUNED", (0.0985, 0.7094, 0.128), (0, 0, -1), (-1, 0, 0), 0.032, 0.0034, bright))
    # injector/coil cap bosses on the spine, transverse ribs between them
    for i, zc in enumerate(CYL_Z):
        b = k.lathe(f"_vc_capboss_{i}", [(0, 0), (0.024, 0), (0.024, 0.0025), (0.022, 0.0045), (0, 0.0045)],
                    (0, VC_SPINE - 0.001, zc), (0, 1, 0), silver, 48)
        pcs.append(k.smooth(b))
    for i, zc in enumerate((0.135, 0.005, -0.125)):
        for dz in (-0.009, 0.009):
            r = k.box(f"_vc_spinerib_{i}_{'a' if dz < 0 else 'b'}", (0, VC_SPINE + 0.0005, zc + dz), (0.074, 0.004, 0.005), silver, r=0.0012)
            pcs.append(r)
    # ribs down the spine flanks to the deck (between the caps)
    for i, zc in enumerate((0.135, 0.005, -0.125, -0.226)):
        for s in (-1, 1):
            g = _extrude(k, f"_vc_spinegusset_{i}_{'l' if s < 0 else 'r'}",
                         [(s * 0.040, 0.705), (s * 0.052, 0.705), (s * 0.052, 0.709), (s * 0.043, 0.731), (s * 0.040, 0.731)],
                         "z", zc - 0.003, zc + 0.003, silver)
            pcs.append(k.bevel(g, 0.0008, 1))
    # bolt bosses
    side_z = (0.222, 0.106, -0.010, -0.126, -0.242)
    bolts = [(s * VC_BOLT_X, z) for s in (-1, 1) for z in side_z]
    bolts += [(-0.055, 0.2365), (0.055, 0.2365), (-0.055, -0.2565), (0.055, -0.2565)]
    for i, (x, z) in enumerate(bolts):
        b = k.cyl(f"_vc_boltboss_{i}", (x, VC_SEAT, z), (x, VC_BOSS, z), 0.009, silver, seg=32)
        pcs.append(k.smooth(k.bevel(b, 0.0012, 2)))
    # cast gusset ribs from the flange up the walls
    for i, zc in enumerate((0.193, 0.164, 0.135, 0.077, 0.048, 0.019, -0.039, -0.068, -0.097, -0.155, -0.184, -0.213)):
        for s in (-1, 1):
            g = _extrude(k, f"_vc_rib_{i}_{'l' if s < 0 else 'r'}",
                         [(s * 0.143, 0.629), (s * 0.143, 0.634), (s * 0.1265, 0.672), (s * 0.1240, 0.699), (s * 0.1170, 0.7100),
                          (s * 0.1115, 0.7100), (s * 0.1115, 0.700), (s * 0.118, 0.690), (s * 0.118, 0.629)],
                         "z", zc - 0.003, zc + 0.003, silver)
            pcs.append(k.bevel(g, 0.001, 1))
    for i, xc in enumerate((-0.108, -0.083, -0.027, 0.0, 0.027, 0.083, 0.108)):
        g = _extrude(k, f"_vc_rib_front_{i}", [(0.243, 0.629), (0.243, 0.634), (0.2255, 0.674), (0.220, 0.674), (0.220, 0.629)],
                     "x", xc - 0.003, xc + 0.003, silver)
        pcs.append(k.bevel(g, 0.001, 1))
        g = _extrude(k, f"_vc_rib_rear_{i}", [(-0.263, 0.629), (-0.263, 0.634), (-0.2455, 0.674), (-0.240, 0.674), (-0.240, 0.629)],
                     "x", xc - 0.003, xc + 0.003, silver)
        pcs.append(k.bevel(g, 0.001, 1))
    # long cast bead along each wall just under the shoulder
    for s in (-1, 1):
        pcs.append(k.box(f"_vc_bead_{'l' if s < 0 else 'r'}", (s * 0.1215, 0.676, -0.010), (0.006, 0.005, 0.420), silver, r=0.0018))
    # oil filler neck
    OF = (0.078, 0.165)
    n = k.lathe("_vc_fillneck", [(0, 0), (0.027, 0), (0.027, 0.006), (0.024, 0.009), (0, 0.009)], (OF[0], 0.707, OF[1]), (0, 1, 0), silver, 48)
    pcs.append(k.smooth(n))
    # breather (PCV) box at the rear right with a barbed hose spigot
    pcs.append(_cast_block(k, "_vc_pcv_box", 0.079, -0.186, 0.027, 0.028, 0.700, 0.724, 0.002, 0.008, 0.003, silver))
    sp = k.lathe("_vc_pcv_spigot", [(0, 0), (0.0075, 0), (0.0075, 0.012), (0.0085, 0.013), (0.0070, 0.018), (0.0085, 0.019),
                                      (0.0070, 0.024), (0.0085, 0.025), (0.0065, 0.030), (0.0045, 0.030), (0.0045, 0.022), (0, 0.022)],
                 (0.079, 0.7155, -0.212), (0, 0, -1), silver, 32)
    pcs.append(k.smooth(sp))
    cover = k.join("valve_cover", pcs)

    # PCV lid (stamped) with four screws
    lid = _extrude(k, "pcv_breather_lid", _rrect(0.079, -0.186, 0.0225, 0.0235, 0.006), "y", 0.724, 0.7265, steel)
    k.bevel(lid, 0.0008, 1)
    for i, (dx, dz) in enumerate(((-0.016, -0.017), (0.016, -0.017), (-0.016, 0.017), (0.016, 0.017))):
        k.fasten(f"pcv_lid_{i}", (0.079 + dx, 0.7265, -0.186 + dz), (0, -1, 0), 0.004, 0.0025, nut=False, thread=0.006)

    # perimeter bolts
    for i, (x, z) in enumerate(bolts):
        k.fasten(f"valve_cover_{i:02d}", (x, VC_BOSS, z), (0, -1, 0), 0.006, VC_BOSS - VC_SEAT, nut=False)

    # four black injector/coil caps (pressed into their bosses) with a connector lug
    for i, zc in enumerate(CYL_Z):
        c = k.lathe(f"_cap_body_{i}", [(0, 0), (0.0195, 0), (0.0195, 0.0035), (0.0165, 0.0050), (0.0165, 0.0105), (0.0180, 0.0115),
                                       (0.0180, 0.0150), (0.0150, 0.0175), (0.0090, 0.0175), (0.0080, 0.0160), (0, 0.0160)],
                    (0, VC_SPINE + 0.003, zc), (0, 1, 0), black, 40)
        k.smooth(c)
        lug = k.box(f"_cap_lug_{i}", (0.0, 0.7500, zc - 0.0185), (0.016, 0.0085, 0.012), black, r=0.0012)
        grips = [k.box(f"_cap_grip_{i}_{j}", (0.0185 * math.cos(a), 0.7495, zc + 0.0185 * math.sin(a)), (0.004, 0.0085, 0.004), black, r=0.001)
                 for j, a in enumerate(math.radians(d) for d in (0, 60, 120, 180))]
        k.join(f"injector_cap_{i + 1}", [c, lug] + grips)

    # blue oil filler cap
    cap = k.lathe("_oilcap_body", [(0, 0), (0.0245, 0), (0.0245, 0.0030), (0.0215, 0.0045), (0.0215, 0.0150), (0.0190, 0.0175),
                                   (0.0110, 0.0175), (0.0100, 0.0160), (0, 0.0160)], (OF[0], 0.7155, OF[1]), (0, 1, 0), blue, 48)
    k.smooth(cap)
    lobes = []
    for j in range(10):
        a = 2 * math.pi * j / 10
        lobes.append(k.cyl(f"_oilcap_lobe_{j}", (OF[0] + 0.0215 * math.cos(a), 0.7205, OF[1] + 0.0215 * math.sin(a)),
                           (OF[0] + 0.0215 * math.cos(a), 0.7310, OF[1] + 0.0215 * math.sin(a)), 0.0032, blue, seg=12))
    bar = k.box("_oilcap_bar", (OF[0], 0.7335, OF[1]), (0.034, 0.006, 0.007), blue, r=0.0015)
    k.join("oil_filler_cap", [cap, bar] + lobes)

    # cam position sensor on the front hump
    sb = k.lathe("_camsens_body", [(0, 0), (0.0085, 0), (0.0085, 0.012), (0.0070, 0.0135), (0, 0.0135)], (-0.062, 0.722, 0.208), (0, 1, 0), black, 24)
    st = k.box("_camsens_tab", (-0.050, 0.7240, 0.208), (0.030, 0.004, 0.013), black, r=0.001)
    sc = k.box("_camsens_plug", (-0.062, 0.7315, 0.2005), (0.011, 0.008, 0.016), black, r=0.001)
    k.join("cam_position_sensor", [sb, st, sc])
    k.fasten("cam_sensor", (-0.040, 0.7260, 0.208), (0, -1, 0), 0.004, 0.004, nut=False, thread=0.006)
    return cover


# ----------------------------------------------------------------------------- timing cover
def _tc_outline(d, hump_r, a_out, a_in, y_sh):
    """Two-tier timing cover outline with twin cam humps, inset by d. Returns a CCW polygon in (x, y)."""
    L, B, U = 0.165 - d, 0.150 + d, 0.150 - d
    corner = [(0.0, B), (L, B), (L, 0.424 - 0.4 * d), (U, 0.440 - 0.4 * d), (U, y_sh)]
    half = [corner[0]]
    for i in range(1, len(corner)):
        p = corner[i]
        if i == len(corner) - 1:
            half.append(p)
            break
        a, b = corner[i - 1], corner[i + 1]
        la, lb = math.hypot(a[0] - p[0], a[1] - p[1]), math.hypot(b[0] - p[0], b[1] - p[1])
        r = min(0.020 if i == 1 else 0.010, 0.45 * la, 0.45 * lb)
        p0 = (p[0] + (a[0] - p[0]) / la * r, p[1] + (a[1] - p[1]) / la * r)
        p1 = (p[0] + (b[0] - p[0]) / lb * r, p[1] + (b[1] - p[1]) / lb * r)
        for s in range(6):
            t = s / 5
            half.append(tuple((1 - t) ** 2 * p0[c] + 2 * t * (1 - t) * p[c] + t * t * p1[c] for c in (0, 1)))
    n = 28
    for s in range(n + 1):
        a = math.radians(a_out + (a_in - a_out) * s / n)
        half.append((CAM[1][0] + hump_r * math.cos(a), CAM[1][1] + hump_r * math.sin(a)))
    return half[1:] + [(-x, y) for x, y in reversed(half[1:])]


def _tc_shape(k, name, d, z0, z1, hump_r, material, a_out=-10, a_in=200, y_sh=0.520):
    return _extrude(k, name, _tc_outline(d, hump_r, a_out, a_in, y_sh), "z", z0, z1, material)


def _timing_cover(k, M):
    teal, purple, black, steel = M["teal"], M["purple"], M["black"], M["steel"]
    pcs = []
    pcs.append(k.bevel(_tc_shape(k, "_tc_flange", 0.0, TC_Z0, TC_FL, 0.055, teal, 25, 155, 0.550), 0.001, 2))
    pcs.append(k.bevel(_tc_shape(k, "_tc_wall", 0.016, TC_Z0 + 0.002, 0.302, 0.040, teal), 0.003, 3))
    plate = _tc_shape(k, "_tc_plateau", 0.023, 0.290, TC_FACE, 0.040, teal, -10, 200, 0.512)
    for i, (cx, cy) in enumerate(CAM):                       # counterbores for the cam caps
        k.boolean(plate, k.cyl(f"_tc_cbore_{i}", (cx, cy, 0.309), (cx, cy, 0.317), 0.0365, teal, seg=64))
    cuts = []
    for i, (x, y) in enumerate(((-0.105, 0.208), (0.105, 0.208), (-0.117, 0.330), (0.117, 0.330), (-0.060, 0.400), (0.060, 0.400), (0.0, 0.462))):
        cuts.append(k.cyl(f"_tc_tap_{i}", (x, y, 0.303), (x, y, 0.317), 0.0038, teal, seg=20))      # spare tapped accessory holes
    for i, (cx, cy, sx, sy) in enumerate(((0.0, 0.432, 0.200, 0.005), (-0.095, 0.3575, 0.005, 0.115), (0.095, 0.3575, 0.005, 0.115),
                                          (-0.105, 0.185, 0.060, 0.005), (0.105, 0.185, 0.060, 0.005))):
        cuts.append(k.box(f"_tc_groove_{i}", (cx, cy, 0.3150), (sx, sy, 0.0036), teal))               # cast panel grooves
    k.bevel(plate, 0.0015, 2)
    k.boolean(plate, k.join("_tc_cuts", cuts))
    pcs.append(plate)
    # bolt bosses
    bolts = [(-0.148, 0.1585), (-0.050, 0.1585), (0.050, 0.1585), (0.148, 0.1585)]
    bolts += [(s * 0.157, y) for s in (-1, 1) for y in (0.215, 0.275, 0.335, 0.395)]
    bolts += [(s * 0.142, y) for s in (-1, 1) for y in (0.455, 0.515)]
    bolts += [(-0.118, 0.556), (0.118, 0.556), (-0.065, 0.5925), (0.065, 0.5925), (0.0, 0.553)]
    for i, (x, y) in enumerate(bolts):
        b = k.cyl(f"_tc_boss_{i}", (x, y, TC_Z0), (x, y, TC_BOSS), 0.0085, teal, seg=32)
        pcs.append(k.smooth(k.bevel(b, 0.001, 2)))
    # crank seal housing (raised ring to z 0.320)
    ring = k.lathe("_tc_sealring", [(0.040, 0), (0.057, 0), (0.057, 0.0035), (0.0545, 0.0055), (0.042, 0.0055), (0.040, 0.0040)],
                   (0, CY, TC_FACE - 0.0005), (0, 0, 1), teal, 72)
    pcs.append(k.smooth(ring))
    for j in range(6):                                        # webs from the seal housing to the plateau
        a = math.radians(30 + 60 * j)
        o = [_polar((0, CY), r, t, a) for r, t in ((0.055, -0.003), (0.072, -0.003), (0.072, 0.003), (0.055, 0.003))]
        w = _extrude(k, f"_tc_sealweb_{j}", o, "z", 0.313, 0.3175, teal)
        pcs.append(k.bevel(w, 0.0008, 1))
    cover = k.join("timing_cover", pcs)
    for i, (x, y) in enumerate(bolts):
        k.fasten(f"timing_cover_{i:02d}", (x, y, TC_BOSS), (0, 0, -1), 0.006, TC_BOSS - TC_Z0, nut=False)
    # crank seal
    seal = k.lathe("crank_front_seal", [(0.026, 0), (0.0405, 0), (0.0405, 0.0035), (0.0360, 0.0040), (0.0310, 0.0025), (0.0285, 0.0038), (0.026, 0.0030)],
                   (0, CY, TC_FACE - 0.0005), (0, 0, 1), black, 64)
    k.smooth(seal)
    # purple cam caps, three screws each
    for i, (cx, cy) in enumerate(CAM):
        side = "left" if cx < 0 else "right"
        cap = k.lathe(f"cam_cap_{side}", [(0, 0), (0.036, 0), (0.036, 0.0055), (0.0235, 0.0055), (0.0220, 0.0090), (0.0150, 0.0110),
                                          (0.0130, 0.0095), (0.0065, 0.0095), (0.0050, 0.0110), (0, 0.0110)], (cx, cy, 0.309), (0, 0, 1), purple, 64)
        k.smooth(k.bevel(cap, 0.0005, 1))
        for j in range(3):
            a = math.radians(90 + 120 * j)
            k.fasten(f"cam_cap_{side}_{j}", (cx + 0.030 * math.cos(a), cy + 0.030 * math.sin(a), 0.3145), (0, 0, -1), 0.005, 0.0055, nut=False, thread=0.006)
    # chain tensioner access plug between the cams
    plug = k.lathe("_tcplug_hex", [(0, 0), (0.0105, 0), (0.0105, 0.0032), (0.0090, 0.0042), (0, 0.0042)], (0, 0.515, 0.3155), (0, 0, 1), steel, 6)
    base = k.lathe("_tcplug_collar", [(0, 0), (0.0135, 0), (0.0135, 0.0012), (0, 0.0012)], (0, 0.515, 0.3145), (0, 0, 1), steel, 32)
    k.join("tensioner_access_plug", [base, plug])
    return cover


# ----------------------------------------------------------------------------- bellhousing
def _bellhousing(k, M):
    silver = M["silver"]
    C = (0, CY)
    bell = k.lathe("_bh_shell", [(0.150, 0), (BH_R, 0), (BH_R, BH_FL_T), (0.190, BH_FL_T), (0.186, 0.018), (0.176, 0.112),
                                 (0.180, 0.120), (0.192, 0.120), (0.192, 0.130), (0.166, 0.130), (0.166, 0.116), (0.168, 0.110),
                                 (0.177, 0.018), (0.177, BH_FL_T), (0.150, BH_FL_T)], (0, CY, BH_Z), (0, 0, -1), silver, 96)
    # clutch fork window with a cast frame on the +x side
    frame = k.box("_bh_forkframe", (0.181, CY, -0.340), (0.022, 0.064, 0.050), silver)
    k.boolean(bell, frame, "UNION")
    k.boolean(bell, k.box("_bh_forkcut", (0.182, CY, -0.340), (0.060, 0.046, 0.032), silver, r=0.004))
    # threaded holes in the gearbox face
    holes = [k.cyl(f"_bh_hole_{i}", (0.1795 * math.cos(a), CY + 0.1795 * math.sin(a), -0.4010),
                   (0.1795 * math.cos(a), CY + 0.1795 * math.sin(a), -0.3890), 0.0042, silver, seg=20)
             for i, a in enumerate(math.radians(18 + 36 * j) for j in range(10))]
    k.boolean(bell, k.join("_bh_holes", holes))
    k.smooth(k.bevel(bell, 0.0015, 2))
    pcs = [bell]
    # longitudinal ribs
    for i in range(16):
        a = math.radians(15 + 45 * (i // 2) + 15 * (i % 2))
        ca, sa = math.cos(a), math.sin(a)

        def P(r, t, z):
            return (r * ca - t * sa, CY + r * sa + t * ca, z)
        pts = [P(0.183, -0.003, -0.2815), P(0.204, -0.003, -0.2815), P(0.204, 0.003, -0.2815), P(0.183, 0.003, -0.2815),
               P(0.173, -0.003, -0.3905), P(0.1915, -0.003, -0.3905), P(0.1915, 0.003, -0.3905), P(0.173, 0.003, -0.3905)]
        rib = _mesh(k, f"_bh_rib_{i}", pts, [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], silver)
        pcs.append(k.bevel(rib, 0.0012, 2))
    # bolt pads on the flange
    bolt_xy = [(BH_BOLT_R * math.cos(math.radians(45 * j)), CY + BH_BOLT_R * math.sin(math.radians(45 * j))) for j in range(8)]
    for i, (x, y) in enumerate(bolt_xy):
        pad = k.cyl(f"_bh_pad_{i}", (x, y, BH_Z - BH_FL_T + 0.0005), (x, y, -0.286), 0.0125, silver, seg=32)
        pcs.append(k.smooth(k.bevel(pad, 0.001, 2)))
    # starter ear with pinion-nose pocket
    ear = _extrude(k, "_bh_ear", _round_poly([(-0.2195, 0.192), (-0.2195, 0.112), (-0.206, 0.099), (-0.160, 0.099), (-0.140, 0.140), (-0.170, 0.200)], 0.006),
                   "z", BH_Z - BH_FL_T, BH_Z, silver)
    k.boolean(ear, k.cyl("_bh_nosepocket", (ST_N[0], ST_N[1], -0.3005), (ST_N[0], ST_N[1], -0.2815), 0.0215, silver, seg=48), "UNION")
    k.boolean(ear, k.cyl("_bh_nosehole", (ST_N[0], ST_N[1], -0.2985), (ST_N[0], ST_N[1], -0.2690), 0.0165, silver, seg=48))
    pcs.append(k.smooth(k.bevel(ear, 0.001, 2)))
    # circumferential stiffening rings
    for i, (a0, r0) in enumerate(((0.030, 0.1825), (0.100, 0.1755))):
        ring = k.lathe(f"_bh_ring_{i}", [(r0, a0), (r0 + 0.0085, a0 + 0.001), (r0 + 0.0085, a0 + 0.005), (r0, a0 + 0.006)], (0, CY, BH_Z), (0, 0, -1), silver, 96)
        pcs.append(k.smooth(ring))
    # top locating boss + drain notch boss
    pcs.append(k.box("_bh_topboss", (0.0, CY + 0.186, -0.336), (0.034, 0.014, 0.040), silver, r=0.003))
    housing = k.join("bellhousing", pcs)
    for i, (x, y) in enumerate(bolt_xy):
        k.fasten(f"bellhousing_{i}", (x, y, -0.286), (0, 0, 1), 0.010, 0.016, nut=False, thread=0.011)
    for nm, sgn in (("left", -1), ("right", 1)):
        pin = k.cyl(f"bellhousing_dowel_{nm}", (sgn * 0.1795, CY, -0.3990), (sgn * 0.1795, CY, -0.4085), 0.0045, M["steel"], seg=24)
        k.smooth(k.bevel(pin, 0.0008, 2))
    # vent plug in the top boss
    k.lathe("bellhousing_vent_plug", [(0, 0), (0.0075, 0), (0.0075, 0.0040), (0.0062, 0.0050), (0, 0.0050)], (0.0, CY + 0.1925, -0.336), (0, 1, 0), M["steel"], 6)
    return housing


# ----------------------------------------------------------------------------- flywheel + clutch
def _flywheel_clutch(k, M):
    steel, iron, spring, black = M["steel"], M["iron"], M["spring"], M["black"]
    O = (0, CY, BH_Z)
    AX = (0, 0, -1)
    C = (0, CY)
    # crank rear flange: starts on the block rear face (z -0.258) inside the rear flange ring bore
    crank = k.lathe("crank_rear_flange", [(0, -0.012), (0.056, -0.012), (0.056, -0.003), (0.048, 0.000), (0.048, 0.016), (0, 0.016)], O, AX, steel, 64)
    k.smooth(k.bevel(crank, 0.001, 2))
    fw = k.lathe("flywheel", [(0.020, 0.016), (0.150, 0.016), (0.150, 0.042), (0.060, 0.042), (0.056, 0.032), (0.020, 0.032)], O, AX, steel, 96)
    holes = [k.cyl(f"_fw_hole_{j}", (0.090 * math.cos(a), CY + 0.090 * math.sin(a), -0.3130), (0.090 * math.cos(a), CY + 0.090 * math.sin(a), -0.2850), 0.009, steel, seg=24)
             for j, a in enumerate(math.radians(30 + 60 * j) for j in range(6))]
    k.boolean(fw, k.join("_fw_holes", holes))
    k.smooth(k.bevel(fw, 0.001, 2))
    for j in range(6):
        a = math.radians(60 * j)
        k.fasten(f"flywheel_{j}", (0.036 * math.cos(a), CY + 0.036 * math.sin(a), BH_Z - 0.032), (0, 0, 1), 0.010, 0.016, nut=False, thread=0.012)
    gear = _ring_gear(k, "flywheel_ring_gear", C, BH_Z - 0.032, BH_Z - 0.018, 0.1495, 0.1535, 0.1600, 116, steel)
    k.bevel(gear, 0.0004, 1, angle=50)
    # clutch disc with splined hub
    disc = k.lathe("clutch_disc", [(0.012, 0.040), (0.024, 0.040), (0.024, 0.044), (0.075, 0.044), (0.075, 0.042), (0.116, 0.042), (0.116, 0.050),
                                   (0.075, 0.050), (0.075, 0.048), (0.026, 0.048), (0.026, 0.062), (0.012, 0.062)], O, AX, iron, 72)
    spl = []
    for j in range(20):
        a = 2 * math.pi * j / 20
        o = [_polar(C, r, t, a) for r, t in ((0.0115, -0.0011), (0.0145, -0.0008), (0.0145, 0.0008), (0.0115, 0.0011))]
        spl.append(_extrude(k, f"_cd_spl_{j}", o, "z", BH_Z - 0.063, BH_Z - 0.039, iron))
    k.boolean(disc, k.join("_cd_splines", spl))
    k.smooth(k.bevel(disc, 0.0006, 1))
    # pressure plate with fulcrum ridge
    pp = k.lathe("clutch_pressure_plate", [(0.070, 0.050), (0.112, 0.050), (0.112, 0.064), (0.104, 0.066), (0.100, 0.0698), (0.096, 0.066), (0.070, 0.062)], O, AX, iron, 72)
    k.smooth(pp)
    # diaphragm spring with 18 fingers
    ds = k.lathe("clutch_diaphragm_spring", [(0.024, 0.0940), (0.106, 0.0675), (0.106, 0.0700), (0.024, 0.0965)], O, AX, spring, 108)
    cuts = []
    for j in range(18):
        a = 2 * math.pi * (j + 0.5) / 18
        o = [(0.016, -0.0016), (0.0690, -0.0016)]
        o += [(0.072 + 0.0045 * math.cos(t), 0.0045 * math.sin(t)) for t in (math.radians(-140 + 35 * s) for s in range(9))]
        o += [(0.0690, 0.0016), (0.016, 0.0016)]
        cuts.append(_extrude(k, f"_ds_cut_{j}", [_polar(C, r, t, a) for r, t in o], "z", -0.375, -0.330, spring))
    k.boolean(ds, k.join("_ds_cuts", cuts))
    k.smooth(k.bevel(ds, 0.0004, 1))
    # stamped cover with windows and rivets
    cov = k.lathe("_cc_shell", [(0.146, 0.042), (0.146, 0.046), (0.125, 0.046), (0.114, 0.080), (0.110, 0.084), (0.080, 0.084), (0.078, 0.082),
                                (0.078, 0.0780), (0.082, 0.0780), (0.082, 0.081), (0.108, 0.081), (0.111, 0.079), (0.122, 0.045), (0.122, 0.042)], O, AX, steel, 96)
    wins = []
    for j in range(6):
        a = math.radians(30 + 60 * j)
        o = [_polar(C, r, t, a) for r, t in _rrect(0.1070, 0, 0.0125, 0.015, 0.004, 4)]
        wins.append(_extrude(k, f"_cc_win_{j}", o, "z", BH_Z - 0.092, BH_Z - 0.052, steel))
    k.boolean(cov, k.join("_cc_wins", wins))
    k.smooth(k.bevel(cov, 0.0008, 2))
    pcs = [cov]
    for j in range(12):
        a = math.radians(30 * j + (0 if j % 2 == 0 else 0))
        if j % 2 == 1:
            continue
        for rr in (0.088, 0.101):
            x, y = _polar(C, rr, 0, a)
            pcs.append(k.smooth(k.lathe(f"_cc_rivet_{j}_{int(rr * 1000)}", [(0, 0), (0.0042, 0), (0.0036, 0.0016), (0.0018, 0.0024), (0, 0.0024)],
                                        (x, y, BH_Z - 0.0838), AX, steel, 16)))
    k.join("clutch_cover", pcs)
    for j in range(6):
        a = math.radians(60 * j)
        x, y = _polar(C, 0.134, 0, a)
        k.fasten(f"clutch_cover_{j}", (x, y, BH_Z - 0.046), (0, 0, 1), 0.008, 0.004, nut=False, thread=0.010)


# ----------------------------------------------------------------------------- starter
def _starter(k, M):
    silver, dark, black, steel = M["silver"], M["dark"], M["black"], M["steel"]
    bx, by = ST_B
    nx, ny = ST_N
    sx, sy = ST_S
    plate = _extrude(k, "_st_plate", _round_poly([(-0.262, 0.205), (-0.262, 0.140), (-0.238, 0.113), (-0.168, 0.113), (-0.168, 0.130),
                                                  (-0.186, 0.165), (-0.190, 0.205)], 0.008), "z", BH_Z, -0.256, silver)
    # relief so the flange clears the block's rear flange ring (r 0.215, z -0.270 ... -0.258)
    k.boolean(plate, k.cyl("_st_relief", (0, CY, -0.2720), (0, CY, -0.2575), 0.2158, silver, seg=128))
    k.bevel(plate, 0.0008, 1)
    nose = k.lathe("_st_nose", [(0, 0), (0.016, 0), (0.016, 0.0255), (0.014, 0.0275), (0, 0.0275)], (nx, ny, BH_Z), (0, 0, -1), silver, 40)
    cup = k.lathe("_st_cup", [(0, 0), (0.0385, 0), (0.0385, 0.0095), (0.0365, 0.0125), (0, 0.0125)], (bx, by, -0.2575), (0, 0, 1), silver, 64)
    lug = k.box("_st_sol_lug", (sx, 0.2275, -0.2510), (0.036, 0.040, 0.012), silver, r=0.003)
    web = k.box("_st_web", (-0.206, 0.150, -0.2515), (0.030, 0.050, 0.010), silver, r=0.002)
    k.join("starter_drive_housing", [plate, k.smooth(nose), k.smooth(cup), lug, web])
    yoke = k.lathe("_st_yoke", [(0, 0), (0.0355, 0), (0.0355, 0.006), (0.0365, 0.007), (0.0365, 0.011), (0.0355, 0.012),
                                          (0.0355, 0.096), (0.0365, 0.097), (0.0365, 0.101), (0.0355, 0.102), (0.0355, 0.108), (0, 0.108)],
                   (bx, by, -0.245), (0, 0, 1), dark, 64)
    k.smooth(yoke)
    tubes = [k.cyl(f"_st_tube_{j}", (bx + sgn * 0.0245, by + 0.0265 * sgn, -0.2445), (bx + sgn * 0.0245, by + 0.0265 * sgn, -0.1375), 0.0035, dark, seg=16)
             for j, sgn in enumerate((-1, 1))]
    yoke = k.join("starter_motor_yoke", [yoke] + tubes)
    cap = k.lathe("starter_end_cap", [(0, 0), (0.0365, 0), (0.0365, 0.014), (0.0330, 0.019), (0.0120, 0.019), (0.0120, 0.0225), (0.0100, 0.0245), (0, 0.0245)],
                  (bx, by, -0.137), (0, 0, 1), silver, 64)
    k.smooth(k.bevel(cap, 0.0006, 1))
    for j, s in enumerate((-1, 1)):
        k.fasten(f"starter_through_{j}", (bx + s * 0.0245, by, -0.118), (0, 0, -1), 0.005, 0.019, nut=False, thread=0.006)
    sol = k.lathe("starter_solenoid", [(0, 0), (0.017, 0), (0.017, 0.004), (0.0162, 0.005), (0.0162, 0.058), (0.017, 0.059), (0.017, 0.064), (0, 0.064)],
                  (sx, sy, -0.245), (0, 0, 1), steel, 48)
    k.smooth(sol)
    scap = k.lathe("starter_solenoid_cap", [(0, 0), (0.0165, 0), (0.0165, 0.010), (0.0145, 0.013), (0, 0.013)], (sx, sy, -0.181), (0, 0, 1), black, 48)
    k.smooth(scap)
    for j, s in enumerate((-1, 1)):
        k.fasten(f"starter_terminal_{j}", (sx + s * 0.0078, sy, -0.168), (0, 0, -1), 0.005, 0.003, nut=False, thread=0.006)
    # mounting bolts: one from the rear through the ear, one from the front through the starter flange
    k.fasten("starter_mount_upper", (-0.2095, 0.166, BH_Z - BH_FL_T), (0, 0, 1), 0.006, BH_FL_T, nut=False, thread=0.009)
    k.fasten("starter_mount_lower", (-0.176, 0.1195, -0.256), (0, 0, -1), 0.006, 0.014, nut=False, thread=0.009)


# ----------------------------------------------------------------------------- entry
def build(k):
    M = {
        "silver": k.mat("cast_alu_silver", 0xC9CCD1, 0.4, 0.85),
        "bright": k.mat("brushed_alu_machined", 0xE6E8EC, 0.28, 0.9),
        "panel": k.mat("cast_alu_blasted_grey", 0x9A9EA5, 0.65, 0.7),
        "teal": k.mat("cast_block_teal", 0x18708A, 0.5, 0.35),
        "purple": k.mat("anodized_purple", 0x8A3FD1, 0.35, 0.6),
        "blue": k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        "black": k.mat("rubber_black", 0x151515, 0.8, 0.0),
        "steel": k.mat("brushed_steel", 0x8D9096, 0.4, 0.9),
        "iron": k.mat("cast_iron_dark", 0x55585C, 0.6, 0.8),
        "spring": k.mat("brushed_spring_steel", 0x6E7278, 0.38, 0.9),
        "dark": k.mat("brushed_dark_steel", 0x3A3D42, 0.45, 0.8),
    }
    _valve_cover(k, M)
    _timing_cover(k, M)
    _bellhousing(k, M)
    _flywheel_clutch(k, M)
    _starter(k, M)
    _clean(k)
