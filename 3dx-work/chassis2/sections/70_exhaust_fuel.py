"""Section 70 — twin exhaust, fuel cell + fuel system, brake hard line.

Model coordinates: x right, y up, z front (metres). Everything is built to PARTS.md
("Frame <-> exhaust & fuel, driveline <-> exhaust"). Left/right exhaust come from one function (sx = +-1).
"""
import math

# ----------------------------------------------------------------------------- numbers (PARTS.md)
PLATE_REAR, PLATE_FRONT = 0.956, 0.968          # mid-plate faces (driveline)
FLANGE_C = (0.270, 0.300)                       # exhaust hole centre in the plate
FLANGE_T = 0.012
PIPE_R = 0.036
BOLT_PCD_R = 0.047
VB1_Z = 0.640                                   # V-band 1 joint plane
MID_X, MID_Y_HI, MID_Y_LO = 0.262, 0.320, 0.290
MUF_X = 0.150                                   # mufflers flank the driveshaft (refs/plan.png 'Custom exhaust routing')
SBEND_Z0, SBEND_Z1 = 0.340, 0.090               # inward S-bend of the mid pipe
SLIP_END_Z = -0.060
MUF_NECK_Z0 = -0.020
VB2_Z = -0.605                                  # V-band 2 joint plane
TIP_END = (0.360, 0.215, -0.940)                # end-face centre of the turn-out
HANGER = (0.440, 0.365, -0.350)                 # frame tab hole (PARTS v3)
TAB_HALF_T = 0.0025

CELL_X, CELL_Y0, CELL_Y1, CELL_Z0, CELL_Z1 = 0.260, 0.575, 0.815, -1.940, -1.560
STRAP_X = 0.120
PAD_Z_F, PAD_Z_R = -1.540, -1.960
SURGE = (0.325, 0.575, -1.600)
SURGE_R, SURGE_H = 0.035, 0.200

RAIL = [(0.36, 0.40, 1.85), (0.36, 0.40, 0.95), (0.52, 0.40, 0.55), (0.52, 0.40, -0.65),
        (0.40, 0.58, -1.00), (0.40, 0.58, -2.05)]          # PARTS v3: middle run widened to |x| 0.52
RAIL_HALF_W, RAIL_HALF_H = 0.030, 0.050
MID_FACE = 0.490                                # rail inner face |x| on the middle run

FUEL_R = 0.0065
BRAKE_R = 0.0025


# ----------------------------------------------------------------------------- small vector helpers
def A(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def S(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def M(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def D(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def X(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def L(a):
    return math.sqrt(D(a, a))


def N(a):
    n = L(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def fillet_path(pts, rad, step=math.radians(9)):
    """Polyline -> polyline with circular-arc corners (mandrel bends)."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = out[-1], pts[i], pts[i + 1]
        u, v = N(S(p0, p1)), N(S(p2, p1))
        c = max(-1.0, min(1.0, D(u, v)))
        ang = math.acos(c)
        if ang > math.pi - 0.03:
            out.append(p1)
            continue
        t = rad / math.tan(ang / 2)
        t = min(t, 0.47 * L(S(p0, p1)), 0.47 * L(S(pts[i + 1], p1)))
        r = t * math.tan(ang / 2)
        a = A(p1, M(u, t))
        b = A(p1, M(v, t))
        cen = A(p1, M(N(A(u, v)), r / math.sin(ang / 2)))
        ea = N(S(a, cen))
        bb = S(b, cen)
        eb = N(S(bb, M(ea, D(bb, ea))))
        sweep = math.pi - ang
        n = max(2, int(math.ceil(sweep / step)))
        for j in range(n + 1):
            th = sweep * j / n
            out.append(A(cen, A(M(ea, r * math.cos(th)), M(eb, r * math.sin(th)))))
    out.append(pts[-1])
    return out


def resample(pts, step):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = L(S(b, a))
        n = max(1, int(round(d / step)))
        for j in range(1, n + 1):
            out.append(A(a, M(S(b, a), j / n)))
    return out


def at_z(path, z):
    """Point and unit tangent of a z-monotonic path where it crosses z."""
    for a, b in zip(path, path[1:]):
        if (a[2] - z) * (b[2] - z) <= 0 and a[2] != b[2]:
            f = (z - a[2]) / (b[2] - a[2])
            return A(a, M(S(b, a), f)), N(S(b, a))
    raise ValueError("z %.3f not on path" % z)


# ----------------------------------------------------------------------------- rail geometry (frame datum)
# The frame builds each rail as a box swept through RAIL with mitre planes at the nodes; its inner face is one
# plane per run (vertical on the level runs, skewed on the kick-up, which slopes in x AND y).  The same planes
# are rebuilt here so lines and clips sit exactly on the faces.
def _rail_rings():
    rings = []
    for i, P in enumerate(RAIL):
        if i in (0, len(RAIL) - 1):
            mm = (0.0, 0.0, 1.0)
        else:
            mm = N(A(N(S(P, RAIL[i - 1])), N(S(RAIL[i + 1], P))))
        rings.append([(P[0] + a, P[1] + b, P[2] - (a * mm[0] + b * mm[1]) / mm[2])
                      for a, b in ((-RAIL_HALF_W, -RAIL_HALF_H), (RAIL_HALF_W, -RAIL_HALF_H),
                                   (RAIL_HALF_W, RAIL_HALF_H), (-RAIL_HALF_W, RAIL_HALF_H))])
    return rings


def _inner_planes():
    rings, out = _rail_rings(), []
    for i in range(len(RAIL) - 1):
        a, b, c = rings[i][0], rings[i][3], rings[i + 1][0]
        n = N(X(S(b, a), S(c, a)))
        out.append((a, n if n[0] < 0 else M(n, -1)))        # normal points inboard (right-hand rail)
    return out


PLANES = _inner_planes()


def run_of(z):
    for i in range(len(RAIL) - 1):
        if RAIL[i + 1][2] <= z <= RAIL[i][2]:
            return i
    raise ValueError(z)


def rail_cy(z):
    a, b = RAIL[run_of(z)], RAIL[run_of(z) + 1]
    return a[1] + (b[1] - a[1]) * (a[2] - z) / (a[2] - b[2])


def face_pt(z, y, off, sx):
    """Point `off` inboard of the rail inner face at height y, station z."""
    a, n = PLANES[run_of(z)]
    x = a[0] - (n[1] * (y - a[1]) + n[2] * (z - a[2])) / n[0]
    return (sx * (x + n[0] * off), y + n[1] * off, z + n[2] * off)


def rail_pt(z, off, dy, sx):
    """Point `off` inboard of the rail inner face, dy above the rail centreline."""
    return face_pt(z, rail_cy(z) + dy, off, sx)


def rail_nt(z, sx):
    """Inner face at z: unit normal pointing INTO the rail, unit tangent along the run (towards the rear)."""
    i = run_of(z)
    _, n = PLANES[i]
    d = N(S(RAIL[i + 1], RAIL[i]))
    t = N(S(d, M(n, D(d, n))))
    return (-sx * n[0], -n[1], -n[2]), (sx * t[0], t[1], t[2])


def rail_path(z0, z1, off, dy, sx):
    """Offset polyline along the inner face from z0 to z1 (either direction), mitred at the rail corners."""
    pts = []
    for i in range(1, len(RAIL) - 1):
        if min(z0, z1) < RAIL[i][2] < max(z0, z1):
            (a1, n1), (a2, n2) = PLANES[i - 1], PLANES[i]
            y = RAIL[i][1] + dy
            r1, r2 = off + D(a1, n1) - n1[1] * y, off + D(a2, n2) - n2[1] * y
            det = n1[0] * n2[2] - n1[2] * n2[0]
            pts.append((sx * (r1 * n2[2] - n1[2] * r2) / det, y, (n1[0] * r2 - r1 * n2[0]) / det))
    if z1 > z0:
        pts.reverse()
    return [rail_pt(z0, off, dy, sx)] + pts + [rail_pt(z1, off, dy, sx)]


# ----------------------------------------------------------------------------- shape helpers
def torus(k, name, c, axis, R, r, mat, seg=48, n=10):
    prof = [(R + r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return k.lathe(name, prof, c, axis, mat, seg)


def weld(k, name, c, axis, R, mat, r=0.0024, seed=0, amp=0.0005):
    """Lumpy TIG weld bead around a round section."""
    ob = torus(k, name, c, axis, R, r, mat, seg=72, n=8)
    k.displace_noise(ob, amp, 0.004, seed)
    return k.smooth(ob, 60)


def pipe(k, name, pts, r, mat, seg=24):
    return k.tube(name, pts, r, mat, seg=seg, smooth_path=False)


def vband_flange(k, name, c, axis, mat):
    """Male V-band ring welded on a pipe end; its mating face is at c, the taper runs along axis."""
    return k.lathe(name, [(0.0355, 0), (0.044, 0), (0.044, 0.002), (0.0375, 0.006), (0.0355, 0.006)], c, axis, mat, 64)


def vband_clamp(k, name, c, sx, mat):
    """V-band clamp (axis z) with split trunnion on top and a real T-bolt."""
    prof = [(0.0395, -0.0085), (0.0465, -0.0062), (0.0480, -0.0030), (0.0480, 0.0030), (0.0465, 0.0062),
            (0.0395, 0.0085), (0.0395, 0.0070), (0.0437, 0.0052), (0.0437, -0.0052), (0.0395, -0.0070)]
    ring = k.lathe(name, prof, c, (0, 0, 1), mat, 72)
    lug = k.box("_lug_" + name, (c[0], c[1] + 0.053, c[2]), (0.030, 0.014, 0.014), mat, r=0.0015)
    k.boolean(ring, lug, "UNION")
    slot = k.box("_slot_" + name, (c[0], c[1] + 0.054, c[2]), (0.006, 0.022, 0.03), mat)
    k.boolean(ring, slot)
    k.smooth(ring)
    k.fasten(name, (c[0] - sx * 0.015, c[1] + 0.053, c[2]), (sx, 0, 0), 0.006, 0.030)
    return ring


def an_straight(k, name, p, d, m_body, m_nut, s=1.0):
    """Straight AN hose end screwed onto a port at p (flat face), pointing along d. Returns (part, hose entry)."""
    d = N(d)
    pcs = [k.lathe("_a_" + name, [(0, 0), (0.0085 * s, 0), (0.0085 * s, 0.006 * s), (0, 0.006 * s)], p, d, m_body, 6),
           k.cyl("_b_" + name, A(p, M(d, 0.005 * s)), A(p, M(d, 0.011 * s)), 0.0056 * s, m_body, seg=20),
           k.lathe("_c_" + name, [(0, 0.010 * s), (0.0080 * s, 0.010 * s), (0.0096 * s, 0.0115 * s), (0.0096 * s, 0.019 * s),
                                  (0.0082 * s, 0.0205 * s), (0, 0.0205 * s)], p, d, m_nut, 6),
           k.lathe("_d_" + name, [(0, 0.020 * s), (0.0088 * s, 0.020 * s), (0.0088 * s, 0.0325 * s), (0.0078 * s, 0.034 * s),
                                  (0, 0.034 * s)], p, d, m_body, 6)]
    return k.join(name, pcs), A(p, M(d, 0.034 * s))


def an_elbow(k, name, p, d1, d2, m_body, m_nut, s=1.0, leg1=0.014, leg2=0.012):
    """90 degree AN hose end: hex on the port at p along d1, bent tube, nut + socket along d2."""
    d1, d2 = N(d1), N(d2)
    c = A(p, M(d1, leg1 * s))
    q = A(c, M(d2, leg2 * s))
    bend = fillet_path([A(p, M(d1, 0.003 * s)), c, A(q, M(d2, 0.002 * s))], 0.009 * s)
    pcs = [k.lathe("_a_" + name, [(0, 0), (0.0085 * s, 0), (0.0085 * s, 0.006 * s), (0, 0.006 * s)], p, d1, m_body, 6),
           pipe(k, "_b_" + name, bend, 0.0054 * s, m_body, seg=16),
           k.lathe("_c_" + name, [(0, 0), (0.0080 * s, 0), (0.0096 * s, 0.0015 * s), (0.0096 * s, 0.009 * s),
                                  (0.0082 * s, 0.0105 * s), (0, 0.0105 * s)], q, d2, m_nut, 6),
           k.lathe("_d_" + name, [(0, 0.010 * s), (0.0088 * s, 0.010 * s), (0.0088 * s, 0.0225 * s), (0.0078 * s, 0.024 * s),
                                  (0, 0.024 * s)], q, d2, m_body, 6)]
    return k.join(name, pcs), A(q, M(d2, 0.024 * s)), d2


def tube_nut(k, name, p, d, mat, r=0.0048, ln=0.010):
    """Flare tube nut seated on a port face at p, body along d (the line comes out of its end)."""
    return k.lathe(name, [(0, 0), (r, 0), (r, ln * 0.8), (r * 0.8, ln), (0, ln)], p, N(d), mat, 6)


def pclip(k, name, p, t, n, r_line, d_screw, mat, up=False):
    """P-clip around a line at p (tangent t), ear flat on the surface whose inward normal is n
    (n points from the line into the frame member), screwed down with its own screw."""
    t, n = N(t), N(n)
    e = N(X(n, t))
    if (e[1] > 0) != up:
        e = M(e, -1)
    r_in, r_out = r_line - 0.0003, r_line + 0.0016
    w = max(0.004, r_line * 0.9)
    band = k.lathe("_pb_" + name, [(r_in, -w), (r_out, -w), (r_out, w), (r_in, w)], p, t, mat, 32)
    r_ear = 1.05 * d_screw + 0.0022
    ec = r_out + 0.0010 + 1.05 * d_screw
    f = A(A(p, M(n, r_out)), M(e, ec))
    ear = k.cyl("_pe_" + name, f, S(f, M(n, 0.002)), r_ear, mat, seg=28)
    base = A(p, M(n, r_out - 0.0015))
    neck = k.tube("_pn_" + name, [A(base, M(e, r_out * 0.3)), A(base, M(e, ec - 1.05 * d_screw - 0.0006))],
                  0.0015, mat, seg=8, smooth_path=False)
    clip = k.join(name, [band, ear, neck])
    k.smooth(clip)
    k.fasten(name, S(f, M(n, 0.002)), n, d_screw, 0.002, nut=False)
    return clip


# ============================================================================= exhaust (one side)
def exhaust(k, sx, m):
    sd = "left" if sx < 0 else "right"
    ti, tint, rub, steel = m["ti"], m["tint"], m["rubber"], m["steel"]
    fx, fy = sx * FLANGE_C[0], FLANGE_C[1]

    # ---- front pipe weldment: 3-bolt flange + pipe + welds + V-band ring + O2 bung
    fl = k.cyl(f"exhaust_front_pipe_{sd}", (fx, fy, PLATE_REAR), (fx, fy, PLATE_REAR - FLANGE_T), 0.057, ti, seg=96)
    for i, ang in enumerate((90, 210, 330)):        # scallops between the three bolt lobes
        a = math.radians(ang)
        cx, cy = fx + 0.120 * math.cos(a), fy + 0.120 * math.sin(a)
        k.boolean(fl, k.cyl(f"_sc{i}_{sd}", (cx, cy, PLATE_REAR + 0.01), (cx, cy, PLATE_REAR - 0.03), 0.077, ti, seg=96))
    bolt_xy = []
    for i, ang in enumerate((30, 150, 270)):
        a = math.radians(ang)
        bx, by = fx + BOLT_PCD_R * math.cos(a), fy + BOLT_PCD_R * math.sin(a)
        bolt_xy.append((bx, by))
        k.boolean(fl, k.cyl(f"_bh{i}_{sd}", (bx, by, PLATE_REAR + 0.01), (bx, by, PLATE_REAR - 0.03), 0.0038, ti, seg=20))
    k.bevel(fl, 0.0012, 2)
    fpath = fillet_path([(fx, fy, PLATE_REAR - 0.006), (fx, fy, 0.870), (sx * MID_X, MID_Y_HI, 0.700),
                         (sx * MID_X, MID_Y_HI, VB1_Z)], 0.110)
    k.boolean(fl, pipe(k, f"_fp_{sd}", fpath, PIPE_R, ti), "UNION")
    k.boolean(fl, k.cyl(f"_fbore_{sd}", (fx, fy, PLATE_REAR + 0.01), (fx, fy, 0.892), 0.0335, ti, seg=40))
    k.smooth(fl)
    pcs = [fl, weld(k, f"_fw0_{sd}", (fx, fy, PLATE_REAR - FLANGE_T - 0.0002), (0, 0, 1), PIPE_R + 0.0004, ti, r=0.0013, seed=1, amp=0.0002)]
    for i, z in enumerate((0.880, 0.858, 0.714, 0.692)):
        p, t = at_z(fpath, z)
        pcs.append(weld(k, f"_fw{i + 10}_{sd}", p, t, PIPE_R + 0.0004, ti, r=0.0020, seed=2 + i))
    pcs.append(vband_flange(k, f"_fvb_{sd}", (sx * MID_X, MID_Y_HI, VB1_Z), (0, 0, 1), ti))
    pcs.append(weld(k, f"_fw3_{sd}", (sx * MID_X, MID_Y_HI, VB1_Z + 0.0065), (0, 0, 1), PIPE_R + 0.0008, ti, r=0.0018, seed=5))
    po, _ = at_z(fpath, 0.790)                       # O2 sensor bung
    pcs.append(k.cyl(f"_o2b_{sd}", A(po, (0, 0.028, 0)), A(po, (0, 0.046, 0)), 0.0115, ti, seg=32))
    pcs.append(weld(k, f"_o2w_{sd}", A(po, (0, 0.0362, 0)), (0, 1, 0), 0.0120, ti, r=0.0018, seed=6))
    k.join(f"exhaust_front_pipe_{sd}_w", pcs).name = f"exhaust_header_pipe_{sd}"
    o2 = [k.lathe(f"_o2a_{sd}", [(0, 0), (0.0095, 0), (0.0095, 0.008), (0.0075, 0.0095), (0, 0.0095)], A(po, (0, 0.046, 0)), (0, 1, 0), steel, 6),
          k.lathe(f"_o2c_{sd}", [(0, 0.009), (0.0062, 0.009), (0.0062, 0.026), (0.0045, 0.028), (0.0045, 0.034), (0, 0.034)],
                  A(po, (0, 0.046, 0)), (0, 1, 0), steel, 24)]
    k.join(f"exhaust_o2_sensor_{sd}", o2)
    # sensor pigtail: braided lead up and across to a connector P-clipped on the rail inner face
    top = A(po, (0, 0.080, 0))
    CR, CZ = 0.006, 0.720
    rn, rt = rail_nt(CZ, sx)
    pc = rail_pt(CZ, CR + 0.0016, 0.0, sx)
    cf = S(pc, M(rt, 0.024))                         # connector front end (rt points to the rear)
    lead = k.tube(f"_o2l_{sd}", [S(top, (0, 0.0005, 0)), A(top, (0, 0.012, 0)), (top[0] + sx * 0.022, top[1] + 0.026, top[2] - 0.008),
                                 (cf[0] - sx * 0.030, cf[1] + 0.012, cf[2] + 0.030), S(cf, M(rt, 0.014)), A(cf, M(rt, 0.001))],
                  0.003, m["braid"], seg=10)
    boot = k.lathe(f"_o2boot_{sd}", [(0, -0.002), (0.0052, -0.002), (0.0062, 0.004), (0.0062, 0.012), (0.0040, 0.016), (0, 0.016)],
                   top, (0, 1, 0), m["rubber"], 20)
    conn = [k.lathe(f"_o2ca_{sd}", [(0, -0.007), (0.0042, -0.007), (0.0042, 0), (CR, 0), (CR, 0.022), (0, 0.022)], cf, rt, m["black"], 24),
            k.lathe(f"_o2cb_{sd}", [(0, 0.022), (0.0052, 0.022), (0.0052, 0.0235), (CR, 0.0235), (CR, 0.046), (0.0045, 0.048), (0, 0.048)],
                    cf, rt, m["alu"], 24),
            k.box(f"_o2cl_{sd}", (cf[0] + rt[0] * 0.021 - sx * rn[0] * 0.0 , cf[1] - CR - 0.0006, cf[2] + rt[2] * 0.021), (0.005, 0.0022, 0.012), m["black"], r=0.0005)]
    k.join(f"exhaust_o2_lead_{sd}", [lead, boot] + conn)
    pclip(k, f"exhaust_o2_lead_clip_{sd}", A(cf, M(rt, 0.034)), rt, rn, CR, 0.004, steel, up=True)
    for i, (bx, by) in enumerate(bolt_xy):           # flange bolts: head on the flange, nut on the plate front face
        k.fasten(f"exhaust_flange_{sd}_{i + 1}", (bx, by, PLATE_REAR - FLANGE_T), (0, 0, 1), 0.008, FLANGE_T + (PLATE_FRONT - PLATE_REAR))

    # ---- V-band 1
    vband_clamp(k, f"exhaust_vband_front_{sd}", (sx * MID_X, MID_Y_HI, VB1_Z), sx, steel)

    # ---- mid pipe: V-band ring, mandrel bends, expanded slotted slip socket
    mx, my = sx * MUF_X, MID_Y_LO
    mpath = fillet_path([(sx * MID_X, MID_Y_HI, VB1_Z), (sx * MID_X, MID_Y_HI, SBEND_Z0), (mx, my, SBEND_Z1), (mx, my, 0.010)], 0.110)
    radii = [PIPE_R] * len(mpath) + [PIPE_R, 0.0385, 0.0385]
    mfull = mpath + [(mx, my, -0.006), (mx, my, -0.015), (mx, my, SLIP_END_Z)]
    mid = pipe(k, f"exhaust_mid_pipe_{sd}", mfull, radii, ti)
    k.boolean(mid, k.cyl(f"_mbore_{sd}", (mx, my, SLIP_END_Z - 0.002), (mx, my, -0.017), 0.0357, ti, seg=48))
    k.boolean(mid, k.box(f"_mslot1_{sd}", (mx, my, SLIP_END_Z + 0.010), (0.10, 0.003, 0.030), ti))
    k.boolean(mid, k.box(f"_mslot2_{sd}", (mx, my, SLIP_END_Z + 0.010), (0.003, 0.10, 0.030), ti))
    k.smooth(mid)
    pcs = [mid, vband_flange(k, f"_mvb_{sd}", (sx * MID_X, MID_Y_HI, VB1_Z), (0, 0, -1), ti),
           weld(k, f"_mw0_{sd}", (sx * MID_X, MID_Y_HI, VB1_Z - 0.0065), (0, 0, 1), PIPE_R + 0.0008, ti, r=0.0018, seed=7)]
    for i, z in enumerate((0.352, 0.328, 0.215, 0.102, 0.078)):
        p, t = at_z(mpath, z)
        pcs.append(weld(k, f"_mw{i + 1}_{sd}", p, t, PIPE_R + 0.0004, ti, r=0.0020, seed=8 + i))
    k.join(f"exhaust_mid_pipe_{sd}_w", pcs).name = f"exhaust_mid_pipe_{sd}"

    # ---- slip-joint band clamp
    zc = -0.040
    band = k.lathe(f"exhaust_slip_clamp_{sd}", [(0.0382, -0.008), (0.0405, -0.008), (0.0405, 0.008), (0.0382, 0.008)],
                   (mx, my, zc), (0, 0, 1), steel, 64)
    k.boolean(band, k.box(f"_sl_lug_{sd}", (mx, my + 0.0465, zc), (0.026, 0.014, 0.014), steel, r=0.0015), "UNION")
    k.boolean(band, k.box(f"_sl_slot_{sd}", (mx, my + 0.047, zc), (0.005, 0.022, 0.03), steel))
    k.smooth(band)
    k.fasten(f"exhaust_slip_clamp_{sd}", (mx - sx * 0.013, my + 0.0465, zc), (sx, 0, 0), 0.006, 0.026)

    # ---- muffler weldment (neck, coned end caps with rolled seams, swaged shell, seam strip, hanger rod, V-band ring)
    prof = [(0, 0), (0.036, 0), (0.036, 0.120), (0.0555, 0.160), (0.0595, 0.162), (0.0595, 0.170), (0.057, 0.172)]
    for a0 in (0.215, 0.330, 0.445):
        prof += [(0.057, a0), (0.0586, a0 + 0.003), (0.0586, a0 + 0.009), (0.057, a0 + 0.012)]
    prof += [(0.057, 0.488), (0.0595, 0.490), (0.0595, 0.498), (0.0555, 0.500), (0.036, 0.540), (0.036, 0.585), (0, 0.585)]
    body = k.lathe(f"exhaust_muffler_{sd}", prof, (mx, my, MUF_NECK_Z0), (0, 0, -1), ti, 72)
    k.smooth(body)
    hz = -0.420
    hx, hy = sx * HANGER[0], 0.315
    rod = fillet_path([(mx + sx * 0.040, my + 0.027, hz), (hx, hy, hz), (hx, hy, HANGER[2] - TAB_HALF_T)], 0.014)
    pcs = [body,
           weld(k, f"_uw0_{sd}", (mx, my, -0.1405), (0, 0, 1), 0.0372, ti, seed=11),
           weld(k, f"_uw1_{sd}", (mx, my, -0.5595), (0, 0, 1), 0.0372, ti, seed=12),
           k.box(f"_useam_{sd}", (mx, my + 0.0573, -0.350), (0.014, 0.0026, 0.290), ti, r=0.0008),
           k.box(f"_ubadge_{sd}", (mx - sx * 0.030, my + 0.0492, -0.270), (0.022, 0.003, 0.050), m["billet"], r=0.0008),
           vband_flange(k, f"_uvb_{sd}", (mx, my, VB2_Z), (0, 0, 1), ti),
           weld(k, f"_uw2_{sd}", (mx, my, VB2_Z + 0.0065), (0, 0, 1), PIPE_R + 0.0008, ti, r=0.0018, seed=13),
           pipe(k, f"_urod_{sd}", rod, 0.005, steel, seg=16),
           weld(k, f"_uw3_{sd}", (mx + sx * 0.0468, my + 0.0316, hz), (sx, 0, 0), 0.0058, ti, r=0.0022, seed=14)]
    k.join(f"exhaust_muffler_{sd}_w", pcs).name = f"exhaust_muffler_{sd}"

    # ---- hanger: rubber isolator on the frame tab's rear face, bolt through tab + isolator
    z1, z0 = HANGER[2] - TAB_HALF_T, HANGER[2] - TAB_HALF_T - 0.020
    iso = k.cyl(f"exhaust_hanger_isolator_{sd}", (hx, HANGER[1], z1), (hx, HANGER[1], z0), 0.016, rub, seg=40)
    k.boolean(iso, k.cyl(f"_iso_b_{sd}", (hx, hy, z1), (hx, hy, z0), 0.016, rub, seg=40), "UNION")
    k.boolean(iso, k.box(f"_iso_w_{sd}", (hx, (HANGER[1] + hy) / 2, (z0 + z1) / 2), (0.021, HANGER[1] - hy, 0.020), rub), "UNION")
    k.boolean(iso, k.cyl(f"_iso_h1_{sd}", (hx, HANGER[1], z1 + 0.01), (hx, HANGER[1], z0 - 0.01), 0.0037, rub, seg=20))
    k.boolean(iso, k.cyl(f"_iso_h2_{sd}", (hx, hy, z1 + 0.01), (hx, hy, z0 - 0.01), 0.0047, rub, seg=20))
    for i, dx in enumerate((-0.0085, 0.0085)):      # relief windows of the rubber
        k.boolean(iso, k.cyl(f"_iso_r{i}_{sd}", (hx + dx, 0.340, z1 + 0.01), (hx + dx, 0.340, z0 - 0.01), 0.0032, rub, seg=16))
    k.bevel(iso, 0.0012, 2)
    k.fasten(f"exhaust_hanger_{sd}", (hx, HANGER[1], z0), (0, 0, 1), 0.008, 2 * TAB_HALF_T + 0.020)   # nut on the tab front face

    # ---- V-band 2 + tail pipe + slash-cut hollow turn-out tip
    vband_clamp(k, f"exhaust_vband_rear_{sd}", (mx, my, VB2_Z), sx, steel)
    E = (sx * TIP_END[0], TIP_END[1], TIP_END[2])
    P2 = (mx, my, -0.655)                            # one swept turn-out from beside the shaft to the tip
    d = N(S(E, P2))
    tend = S(E, M(d, 0.030))
    tpath = fillet_path([(mx, my, VB2_Z), P2, tend], 0.085)
    tail = pipe(k, f"exhaust_tail_pipe_{sd}", tpath, PIPE_R, ti)
    k.boolean(tail, k.cyl(f"_tbore_{sd}", A(tend, M(d, 0.005)), S(tend, M(d, 0.095)), 0.0335, ti, seg=40))
    k.smooth(tail)
    pcs = [tail, vband_flange(k, f"_tvb_{sd}", (mx, my, VB2_Z), (0, 0, -1), ti),
           weld(k, f"_tw0_{sd}", (mx, my, VB2_Z - 0.0065), (0, 0, 1), PIPE_R + 0.0008, ti, r=0.0018, seed=15)]
    for i, z in enumerate((-0.632, -0.644, -0.656, -0.668, -0.680)):     # pie-cut bend
        p, t = at_z(tpath, z)
        pcs.append(weld(k, f"_tw{i + 1}_{sd}", p, t, PIPE_R + 0.0004, ti, r=0.0020, seed=16 + i))
    k.join(f"exhaust_tail_pipe_{sd}_w", pcs).name = f"exhaust_tail_pipe_{sd}"
    o = S(E, M(d, 0.095))
    tprof = [(0.0355, 0), (0.0385, 0), (0.0385, 0.026), (0.0400, 0.040), (0.0400, 0.150), (0.0372, 0.150),
             (0.0372, 0.044), (0.0355, 0.034)]
    tip = k.lathe(f"exhaust_tip_{sd}", tprof, o, d, ti, 72)
    k.boolean(tip, k.box(f"_tipcut_{sd}", (E[0], E[1], E[2] - 0.1), (0.4, 0.4, 0.2), ti))   # slash cut: end face on z = -0.940
    k.smooth(tip)
    # plain titanium tip; the heat colour is only a narrow band at the weld (blue 12 mm, then straw 9 mm)
    band1 = k.lathe(f"_tipb1_{sd}", [(0.0380, 0.0015), (0.03885, 0.0015), (0.03885, 0.0135), (0.0380, 0.0135)], o, d, tint, 72)
    band2 = k.lathe(f"_tipb2_{sd}", [(0.0380, 0.0135), (0.03875, 0.0135), (0.03875, 0.0225), (0.0380, 0.0225)], o, d, m["straw"], 72)
    k.join(f"exhaust_tip_{sd}_w", [tip, k.smooth(band1), k.smooth(band2),
                                   weld(k, f"_tipw_{sd}", o, d, 0.0372, tint, r=0.0020, seed=19)]).name = f"exhaust_tip_{sd}"


# ============================================================================= fuel cell
def fuel_cell(k, m):
    alu, billet, blue, rub, steel = m["alu"], m["billet"], m["blue"], m["rubber"], m["steel"]
    cy, cz = (CELL_Y0 + CELL_Y1) / 2, (CELL_Z0 + CELL_Z1) / 2
    cell = k.box("fuel_cell", (0, cy, cz), (2 * CELL_X, CELL_Y1 - CELL_Y0, CELL_Z1 - CELL_Z0), alu, r=0.006)
    SUMP = (0.0, -1.750)
    n = 0
    for zf in (CELL_Z1, CELL_Z0):                    # pressed stiffening panels, front and rear faces
        for (xa, xb) in ((-0.243, -0.157), (-0.083, 0.083), (0.157, 0.243)):
            k.boolean(cell, k.box(f"_pan{n}", ((xa + xb) / 2, 0.695, zf), (xb - xa, 0.180, 0.0044), alu, r=0.0021))
            n += 1
    for xf in (-CELL_X, CELL_X):                     # and the end panels
        k.boolean(cell, k.box(f"_pan{n}", (xf, 0.695, cz), (0.0044, 0.180, 0.300), alu, r=0.0021))
        n += 1
    k.boolean(cell, k.cyl("_sump", (SUMP[0], CELL_Y0 + 0.01, SUMP[1]), (SUMP[0], 0.545, SUMP[1]), 0.055, alu, seg=72), "UNION")
    k.smooth(cell)
    pcs = [cell]
    ins = 0.0042
    for i, sx in enumerate((-1, 1)):                 # welded end panels
        x = sx * (CELL_X - ins)
        loop = [(x, cy, CELL_Z1 - ins), (x, CELL_Y1 - ins, CELL_Z1 - ins), (x, CELL_Y1 - ins, CELL_Z0 + ins),
                (x, CELL_Y0 + ins, CELL_Z0 + ins), (x, CELL_Y0 + ins, CELL_Z1 - ins), (x, cy, CELL_Z1 - ins)]
        bead = k.tube(f"_cbead{i}", resample(fillet_path(loop, 0.004), 0.004), 0.0033, alu, seg=8, smooth_path=False)
        k.displace_noise(bead, 0.0005, 0.004, 30 + i)
        pcs.append(bead)
    for i, (y, z) in enumerate(((CELL_Y1 - ins, CELL_Z1 - ins), (CELL_Y1 - ins, CELL_Z0 + ins), (CELL_Y0 + ins, CELL_Z1 - ins),
                                (CELL_Y0 + ins, CELL_Z0 + ins))):      # long seams of the wrapped shell
        bead = k.tube(f"_clong{i}", resample([(-(CELL_X - 0.006), y, z), (CELL_X - 0.006, y, z)], 0.004), 0.0033, alu, seg=8, smooth_path=False)
        k.displace_noise(bead, 0.0005, 0.004, 36 + i)
        pcs.append(bead)
    pcs.append(weld(k, "_sumpw", (SUMP[0], CELL_Y0 - 0.0012, SUMP[1]), (0, 1, 0), 0.0556, alu, r=0.0024, seed=33))
    # bosses welded on the top: vent (left) and return (right); baffle plug welds
    VENT, RET = (-0.200, -1.620), (0.200, -1.620)
    for nm, (bx, bz) in (("vent", VENT), ("ret", RET)):
        pcs.append(k.lathe(f"_boss_{nm}", [(0, -0.002), (0.014, -0.002), (0.014, 0.004), (0.012, 0.006), (0, 0.006)],
                           (bx, CELL_Y1, bz), (0, 1, 0), alu, 32))
        pcs.append(weld(k, f"_bossw_{nm}", (bx, CELL_Y1 + 0.0004, bz), (0, 1, 0), 0.0142, alu, r=0.0016, seed=34))
    n = 0
    for x in (-0.170, 0.190):
        for j in range(4):
            pcs.append(k.lathe(f"_plug{n}", [(0, -0.001), (0.0055, -0.001), (0.0055, 0.0003), (0.003, 0.0009), (0, 0.0010)],
                               (x, CELL_Y1, -1.700 - 0.045 * j), (0, 1, 0), alu, 16))
            n += 1
    for j in range(5):
        pcs.append(k.lathe(f"_plug{n}", [(0, -0.001), (0.0055, -0.001), (0.0055, 0.0003), (0.003, 0.0009), (0, 0.0010)],
                           (-0.072 + 0.036 * j, CELL_Y1, -1.772), (0, 1, 0), alu, 16))
        n += 1
    k.join("fuel_cell_w", pcs).name = "fuel_cell"

    # riveted data plate with raised lettering
    dp = [k.box("_dp", (0.190, CELL_Y1 + 0.0006, -1.900), (0.078, 0.0012, 0.032), billet, r=0.0004)]
    for i, dx in enumerate((-0.034, 0.034)):
        dp.append(k.lathe(f"_dpr{i}", [(0, 0), (0.0022, 0), (0.0018, 0.0008), (0, 0.0011)], (0.190 + dx, CELL_Y1 + 0.0012, -1.900), (0, 1, 0), steel, 12))
    try:
        dp.append(k.text("_dpt", "FUEL CELL 57L", (0.1635, CELL_Y1 + 0.0011, -1.8965), (1, 0, 0), (0, 0, -1), 0.0058, 0.0006, m["black"]))
    except Exception:
        pass
    k.join("fuel_cell_data_plate", dp)

    # filler neck (bolted ring) + cap
    FIL = (0.0, CELL_Y1, -1.685)
    neck = k.lathe("fuel_filler_neck", [(0, 0), (0.054, 0), (0.054, 0.004), (0.040, 0.004), (0.0375, 0.008), (0.036, 0.011),
                                        (0.036, 0.030), (0, 0.030)], FIL, (0, 1, 0), billet, 72)
    k.bevel(neck, 0.0006, 2)
    for i in range(6):
        a = math.radians(30 + 60 * i)
        k.fasten(f"fuel_filler_{i + 1}", (FIL[0] + 0.046 * math.cos(a), CELL_Y1 + 0.004, FIL[2] + 0.046 * math.sin(a)), (0, -1, 0),
                 0.005, 0.004, nut=False)
    cap = k.lathe("_cap", [(0, 0.030), (0.0366, 0.030), (0.0366, 0.023), (0.043, 0.023), (0.043, 0.044), (0.040, 0.048), (0, 0.048)],
                  FIL, (0, 1, 0), blue, 72)
    for i in range(12):                              # grip flutes
        a = math.radians(30 * i)
        px, pz = FIL[0] + 0.0455 * math.cos(a), FIL[2] + 0.0455 * math.sin(a)
        k.boolean(cap, k.cyl(f"_capfl{i}", (px, CELL_Y1 + 0.020, pz), (px, CELL_Y1 + 0.060, pz), 0.0055, blue, seg=16))
    k.smooth(cap)
    k.join("fuel_filler_cap", [cap, k.lathe("_caphex", [(0, 0.047), (0.012, 0.047), (0.012, 0.051), (0.010, 0.0525), (0, 0.0525)],
                                            FIL, (0, 1, 0), billet, 6)])

    # level sender plate + screws
    SND = (0.0, CELL_Y1, -1.855)
    k.bevel(k.lathe("fuel_sender_plate", [(0, 0), (0.034, 0), (0.034, 0.004), (0.013, 0.004), (0.013, 0.010), (0.0045, 0.010),
                                          (0.0045, 0.017), (0.0025, 0.017), (0.0025, 0.022), (0, 0.022)], SND, (0, 1, 0), billet, 48), 0.0005, 2)
    for i in range(5):
        a = math.radians(18 + 72 * i)
        k.fasten(f"fuel_sender_{i + 1}", (SND[0] + 0.027 * math.cos(a), CELL_Y1 + 0.004, SND[2] + 0.027 * math.sin(a)), (0, -1, 0),
                 0.004, 0.004, nut=False)

    # rollover vent valve + vent hose + breather
    vy = CELL_Y1 + 0.006
    vv = [k.lathe("_vv_a", [(0, 0), (0.0105, 0), (0.0105, 0.008), (0.0085, 0.009), (0.0085, 0.020), (0.0098, 0.021), (0.0098, 0.025),
                            (0.008, 0.027), (0, 0.027)], (VENT[0], vy, VENT[1]), (0, 1, 0), blue, 6),
          k.cyl("_vv_b", (VENT[0], vy + 0.0145, VENT[1]), (VENT[0], vy + 0.0145, VENT[1] - 0.022), 0.0034, billet, seg=16)]
    k.join("fuel_vent_valve", vv)
    hy = vy + 0.0145
    k.tube("fuel_vent_hose", [(VENT[0], hy, VENT[1] - 0.012), (VENT[0], hy, VENT[1] - 0.040), (-0.212, 0.8215, -1.720),
                              (-0.222, 0.8225, -1.800), (-0.225, 0.8238, -1.860)], 0.0046, rub, seg=12)
    k.lathe("fuel_vent_breather", [(0, 0), (0.006, 0), (0.009, 0.003), (0.009, 0.022), (0.007, 0.025), (0, 0.025)],
            (-0.225, 0.8238, -1.8595), (0, 0, -1), billet, 32)

    # sump pickup plate + screws + elbow
    k.bevel(k.lathe("fuel_sump_pickup_plate", [(0, 0), (0.052, 0), (0.052, 0.004), (0.014, 0.004), (0.012, 0.010), (0, 0.010)],
                    (SUMP[0], 0.545, SUMP[1]), (0, -1, 0), billet, 72), 0.0006, 2)
    for i in range(6):
        a = math.radians(60 * i)
        k.fasten(f"fuel_sump_plate_{i + 1}", (SUMP[0] + 0.043 * math.cos(a), 0.541, SUMP[1] + 0.043 * math.sin(a)), (0, 1, 0),
                 0.005, 0.004, nut=False)
    _, pe, de = an_elbow(k, "fuel_pickup_elbow", (SUMP[0], 0.535, SUMP[1]), (0, -1, 0), (1, 0, 0), billet, blue, s=1.15)

    # return elbow on the top
    _, re_, rd = an_elbow(k, "fuel_return_elbow", (RET[0], CELL_Y1 + 0.006, RET[1]), (0, 1, 0), (1, 0, 0), billet, blue)

    # straps with rubber liners, bolted to the four pads
    for sx in (-1, 1):
        sd = "left" if sx < 0 else "right"
        x = sx * STRAP_X
        lw, sw, lt, st = 0.046, 0.040, 0.002, 0.003
        lin = k.box(f"fuel_strap_liner_{sd}", (x, CELL_Y1 + lt / 2, cz), (lw, lt, CELL_Z1 - CELL_Z0 + 2 * lt), rub)
        k.boolean(lin, k.box(f"_linf_{sd}", (x, (0.600 + CELL_Y1 + lt) / 2, CELL_Z1 + lt / 2), (lw, CELL_Y1 + lt - 0.600, lt), rub), "UNION")
        k.boolean(lin, k.box(f"_linr_{sd}", (x, (0.600 + CELL_Y1 + lt) / 2, CELL_Z0 - lt / 2), (lw, CELL_Y1 + lt - 0.600, lt), rub), "UNION")
        zf, zr = CELL_Z1 + lt, CELL_Z0 - lt
        ytop = CELL_Y1 + lt
        stp = k.box(f"fuel_strap_{sd}", (x, ytop + st / 2, cz), (sw, st, zf - zr + 2 * st), steel)
        k.boolean(stp, k.box(f"_stf_{sd}", (x, (CELL_Y0 + ytop + st) / 2, zf + st / 2), (sw, ytop + st - CELL_Y0, st), steel), "UNION")
        k.boolean(stp, k.box(f"_str_{sd}", (x, (CELL_Y0 + ytop + st) / 2, zr - st / 2), (sw, ytop + st - CELL_Y0, st), steel), "UNION")
        k.boolean(stp, k.box(f"_stff_{sd}", (x, CELL_Y0 + st / 2, (zf + PAD_Z_F + 0.018) / 2), (sw, st, PAD_Z_F + 0.018 - zf), steel), "UNION")
        k.boolean(stp, k.box(f"_strf_{sd}", (x, CELL_Y0 + st / 2, (zr + PAD_Z_R - 0.018) / 2), (sw, st, zr - (PAD_Z_R - 0.018)), steel), "UNION")
        for i, z in enumerate((-1.645, -1.750, -1.855)):       # lightening holes over the top
            k.boolean(stp, k.cyl(f"_sth{i}_{sd}", (x, ytop - 0.01, z), (x, ytop + 0.02, z), 0.009, steel, seg=28))
        for i, z in enumerate((PAD_Z_F, PAD_Z_R)):             # clearance holes in the feet
            k.boolean(stp, k.cyl(f"_stb{i}_{sd}", (x, CELL_Y0 - 0.01, z), (x, CELL_Y0 + 0.02, z), 0.0038, steel, seg=20))
        k.bevel(stp, 0.0009, 2)
        k.fasten(f"fuel_strap_{sd}_front", (x, CELL_Y0 + st, PAD_Z_F), (0, -1, 0), 0.008, st, nut=False)
        k.fasten(f"fuel_strap_{sd}_rear", (x, CELL_Y0 + st, PAD_Z_R), (0, -1, 0), 0.008, st, nut=False)
    return pe, de, re_, rd


# ============================================================================= surge tank, pump, filter, hoses
def fuel_system(k, m, pe, de, re_, rd):
    alu, billet, blue, rub, steel, braid, black = m["alu"], m["billet"], m["blue"], m["rubber"], m["steel"], m["braid"], m["black"]
    sx_, sy_, sz_ = SURGE
    prof = [(0, 0), (0.033, 0), (0.035, 0.002), (0.035, 0.012), (0.0363, 0.0132), (0.0363, 0.0172), (0.035, 0.0184),
            (0.035, 0.1816), (0.0363, 0.1828), (0.0363, 0.1868), (0.035, 0.188), (0.035, 0.195), (0.030, 0.200), (0, 0.200)]
    tank = k.lathe("_surge", prof, SURGE, (0, 1, 0), alu, 72)
    k.smooth(tank)
    Y_IN, Y_OUT = 0.648, 0.705
    pcs = [tank,
           k.cyl("_sb_in", (sx_, Y_IN, sz_ - 0.030), (sx_, Y_IN, sz_ - 0.041), 0.0105, alu, seg=28),
           k.cyl("_sb_out", (sx_, Y_OUT, sz_ + 0.030), (sx_, Y_OUT, sz_ + 0.041), 0.0105, alu, seg=28),
           k.cyl("_sb_top", (sx_, sy_ + SURGE_H - 0.004, sz_), (sx_, sy_ + SURGE_H + 0.005, sz_), 0.0105, alu, seg=28),
           weld(k, "_sw_in", (sx_, Y_IN, sz_ - 0.0345), (0, 0, 1), 0.0112, alu, r=0.0016, seed=40),
           weld(k, "_sw_out", (sx_, Y_OUT, sz_ + 0.0345), (0, 0, 1), 0.0112, alu, r=0.0016, seed=41),
           weld(k, "_sw_top", (sx_, sy_ + SURGE_H - 0.0002, sz_), (0, 1, 0), 0.0112, alu, r=0.0016, seed=42)]
    k.join("fuel_surge_tank", pcs)

    # clamp: band round the tank + saddle block bolted to the right rail inner face (x = 0.370)
    RAIL_IN = 0.370
    yc = 0.605
    blk = k.box("fuel_surge_clamp", ((0.356 + RAIL_IN) / 2, yc, sz_), (RAIL_IN - 0.356, 0.036, 0.110), billet, r=0.0015)
    k.boolean(blk, k.cyl("_sc_cut", (sx_, yc - 0.03, sz_), (sx_, yc + 0.03, sz_), 0.0358, billet, seg=72))
    k.boolean(blk, k.lathe("_sc_band", [(0.0347, -0.009), (0.0368, -0.009), (0.0368, 0.009), (0.0347, 0.009)], (sx_, yc, sz_), (0, 1, 0),
                           billet, 72), "UNION")
    k.smooth(blk)
    for i, dz in enumerate((-0.047, 0.047)):
        k.fasten(f"fuel_surge_clamp_{i + 1}", (0.356, yc, sz_ + dz), (1, 0, 0), 0.006, RAIL_IN - 0.356, nut=False)

    # pump / filter carrier plate on the rail inner face (stepped: the cage rear stay passes just above its rear end)
    PX, PY = 0.334, 0.648          # pump axis
    FX, FY = 0.336, 0.590          # filter axis
    PL_X0 = 0.366
    PL_Y0, PL_Y1, PL_Y1R = 0.547, 0.690, 0.640
    PL_Z0, PL_ZS, PL_Z1 = -1.875, -1.825, -1.715
    plate = k.box("fuel_pump_bracket", ((PL_X0 + RAIL_IN) / 2, (PL_Y0 + PL_Y1) / 2, (PL_ZS + PL_Z1) / 2),
                  (RAIL_IN - PL_X0, PL_Y1 - PL_Y0, PL_Z1 - PL_ZS), steel)
    k.boolean(plate, k.box("_pl_r", ((PL_X0 + RAIL_IN) / 2, (PL_Y0 + PL_Y1R) / 2, (PL_Z0 + PL_ZS) / 2 + 0.002),
                           (RAIL_IN - PL_X0, PL_Y1R - PL_Y0, PL_ZS - PL_Z0 + 0.004), steel), "UNION")
    for i, (y, z) in enumerate(((0.668, -1.7285), (0.570, -1.7285))):    # lightening holes at the free front end
        k.boolean(plate, k.cyl(f"_pl_h{i}", (PL_X0 - 0.01, y, z), (RAIL_IN + 0.01, y, z), 0.006, steel, seg=24))
    k.bevel(plate, 0.0008, 2)
    VALLEY = 0.6165
    for i, z in enumerate((-1.840, -1.7285)):
        k.fasten(f"fuel_pump_bracket_{i + 1}", (PL_X0, VALLEY, z), (1, 0, 0), 0.006, RAIL_IN - PL_X0, nut=False)

    # pump: finned body between two anodised end caps, terminals
    pz0 = -1.740
    pcs = [k.lathe("_pp_f", [(0, -0.008), (0.009, -0.008), (0.009, 0), (0.021, 0), (0.025, 0.004), (0.025, 0.0205), (0.0238, 0.022), (0, 0.022)],
                   (PX, PY, pz0), (0, 0, -1), blue, 48)]
    bp = [(0, 0.022), (0.025, 0.022)]
    a_ = 0.026
    while a_ < 0.098:
        bp += [(0.025, a_), (0.0232, a_ + 0.001), (0.0232, a_ + 0.003), (0.025, a_ + 0.004)]
        a_ += 0.008
    bp += [(0.025, 0.103), (0, 0.103)]
    pcs.append(k.lathe("_pp_b", bp, (PX, PY, pz0), (0, 0, -1), black, 48))
    pcs.append(k.lathe("_pp_r", [(0, 0.103), (0.0238, 0.103), (0.025, 0.1045), (0.025, 0.121), (0.021, 0.125), (0.009, 0.125), (0.009, 0.133), (0, 0.133)],
                       (PX, PY, pz0), (0, 0, -1), blue, 48))
    for i, dx in enumerate((-0.013, 0.013)):
        pcs.append(k.lathe(f"_pp_t{i}", [(0, 0), (0.0035, 0), (0.0035, 0.004), (0.002, 0.004), (0.002, 0.010), (0, 0.010)],
                           (PX + dx, PY + 0.008, pz0 - 0.124), (0, 0, -1), steel, 6))
    k.join("fuel_pump", pcs)
    # filter: canister with hex end caps
    fz0 = -1.785
    pcs = [k.lathe("_ff_b", [(0, 0.010), (0.0185, 0.010), (0.020, 0.012), (0.020, 0.040), (0.0188, 0.041), (0.0188, 0.045), (0.020, 0.046),
                             (0.020, 0.078), (0.0185, 0.080), (0, 0.080)], (FX, FY, fz0), (0, 0, -1), billet, 48),
           k.lathe("_ff_f", [(0, -0.005), (0.009, -0.005), (0.009, 0), (0.0165, 0), (0.0165, 0.0105), (0, 0.0105)], (FX, FY, fz0), (0, 0, -1), blue, 6),
           k.lathe("_ff_r", [(0, 0.0795), (0.0165, 0.0795), (0.0165, 0.090), (0.009, 0.090), (0.009, 0.095), (0, 0.095)], (FX, FY, fz0), (0, 0, -1), blue, 6)]
    k.join("fuel_filter", pcs)

    def cushion_clamp(name, cx, cyy, zc, r_body, up, thread):
        k.lathe(f"{name}_liner", [(r_body - 0.0004, -0.008), (r_body + 0.0015, -0.008), (r_body + 0.0015, 0.008), (r_body - 0.0004, 0.008)],
                (cx, cyy, zc), (0, 0, 1), rub, 56)
        sg = 1 if up else -1
        ya, yb = cyy - sg * 0.006, cyy + sg * 0.041
        blk = k.box(name, ((0.358 + PL_X0) / 2, (ya + yb) / 2, zc), (PL_X0 - 0.358, abs(yb - ya), 0.012), steel, r=0.001)
        k.boolean(blk, k.cyl(f"_cc_cut_{name}", (cx, cyy, zc - 0.02), (cx, cyy, zc + 0.02), r_body + 0.0020, steel, seg=56))
        k.boolean(blk, k.lathe(f"_cc_band_{name}", [(r_body + 0.0012, -0.006), (r_body + 0.0030, -0.006), (r_body + 0.0030, 0.006),
                                                    (r_body + 0.0012, 0.006)], (cx, cyy, zc), (0, 0, 1), steel, 56), "UNION")
        k.smooth(blk)
        k.fasten(name, (0.358, cyy + sg * 0.033, zc), (1, 0, 0), 0.005, PL_X0 - 0.358, nut=False, thread=thread)

    cushion_clamp("fuel_pump_clamp_front", PX, PY, -1.752, 0.025, True, 0.004)
    cushion_clamp("fuel_pump_clamp_rear", PX, PY, -1.814, 0.025, True, 0.004)
    cushion_clamp("fuel_filter_clamp_front", FX, FY, -1.808, 0.020, False, 0.010)
    cushion_clamp("fuel_filter_clamp_rear", FX, FY, -1.852, 0.020, False, 0.010)

    # U-shaped hard tube filter -> pump at the rear, with tube nuts
    zu = -1.930
    upath = fillet_path([(FX, FY, fz0 - 0.095), (FX, FY, zu), (PX, PY, zu), (PX, PY, pz0 - 0.133)], 0.021)
    k.join("fuel_pump_inlet_tube", [pipe(k, "_ut", upath, 0.005, billet, seg=16),
                                    tube_nut(k, "_un1", (FX, FY, fz0 - 0.095), (0, 0, -1), blue, r=0.008, ln=0.011),
                                    tube_nut(k, "_un2", (PX, PY, pz0 - 0.133), (0, 0, -1), blue, r=0.008, ln=0.011)])
    # hard tube pump outlet -> surge tank inlet
    opath = fillet_path([(PX, PY, pz0 + 0.008), (PX, PY, -1.706), (sx_, Y_IN, -1.668), (sx_, Y_IN, sz_ - 0.041)], 0.020)
    k.join("fuel_pump_outlet_tube", [pipe(k, "_ot", opath, 0.005, billet, seg=16),
                                     tube_nut(k, "_on1", (PX, PY, pz0 + 0.008), (0, 0, 1), blue, r=0.008, ln=0.011),
                                     tube_nut(k, "_on2", (sx_, Y_IN, sz_ - 0.041), (0, 0, -1), blue, r=0.008, ln=0.011)])

    def hose(name, pts, r):
        return k.tube(name, pts, r, braid, seg=12)

    # sump -> filter
    _, fe, fd = an_elbow(k, "fuel_filter_inlet_elbow", (FX, FY, fz0 + 0.005), (0, 0, 1), (0, -1, 0), billet, blue, s=1.15)
    hose("fuel_hose_sump_to_filter", [S(pe, M(de, 0.0006)), A(pe, M(de, 0.025)), (0.215, pe[1], -1.756), (0.300, pe[1] + 0.003, fe[2] - 0.002),
                                      A(fe, M(fd, 0.020)), S(fe, M(fd, 0.0006))], 0.0078)
    # surge tank top -> cell return
    _, e3, d3 = an_elbow(k, "fuel_surge_return_elbow", (sx_, sy_ + SURGE_H + 0.005, sz_), (0, 1, 0), (-1, 0, 0), billet, blue)
    hose("fuel_hose_return", [S(e3, M(d3, 0.0006)), A(e3, M(d3, 0.014)), A(re_, M(rd, 0.014)), S(re_, M(rd, 0.0006))], 0.0068)

    # ---- main braided feed line along the right rail inner / top edge
    _, e4 = an_straight(k, "fuel_surge_outlet_fitting", (sx_, Y_OUT, sz_ + 0.041), (0, 0, 1), billet, blue)
    OFF, DY = FUEL_R + 0.0016, 0.040
    hop_y = 0.652
    z_end = 0.880
    pts = [S(e4, (0, 0, 0.0006)), A(e4, (0, 0, 0.016)), (0.352, 0.652, -1.468)]
    pts += rail_path(-1.425, -1.105, OFF, DY, 1)
    pts += [face_pt(-1.062, hop_y, OFF, 1), face_pt(-0.948, hop_y, OFF, 1)]          # hop over the kick-up crossmember
    pts += rail_path(-0.900, 0.835, OFF, DY, 1)
    pts += [rail_pt(0.857, OFF + 0.016, DY, 1), rail_pt(z_end, OFF + 0.016, DY, 1)]     # swing off the rail for the fitting
    fpath = fillet_path(pts, 0.030)
    k.tube("fuel_feed_line", fpath, FUEL_R, braid, seg=12, smooth_path=False)
    pend = fpath[-1]
    tend = N(S(fpath[-1], fpath[-2]))
    an_straight(k, "fuel_feed_line_end_fitting", A(pend, M(tend, 0.0334)), M(tend, -1), billet, blue)
    k.lathe("fuel_feed_line_end_cap", [(0, 0), (0.0062, 0), (0.0062, 0.004), (0.0088, 0.004), (0.0088, 0.013), (0.0072, 0.0145), (0, 0.0145)],
            A(pend, M(tend, 0.0334)), tend, blue, 6)
    for i, z in enumerate((0.800, 0.640, 0.300, 0.050, -0.200, -0.440, -0.800, -1.160, -1.330)):
        p, t = at_z(fpath, z)
        pclip(k, f"fuel_line_clip_{i + 1:02d}", p, t, rail_nt(z, 1)[0], FUEL_R, 0.005, steel)


# ============================================================================= brake hard line (left rail)
def brake_line(k, m):
    steel, billet, blue, line = m["steel"], m["billet"], m["blue"], m["chrome"]
    sx = -1
    FIT_Z = 1.1025                                   # the rear bulkhead fittings (rear suspension) start at z -1.102
    OFF, DY = BRAKE_R + 0.0016, 0.0425
    FACE = -MID_FACE                                 # left rail inner face on the middle run
    PX, PY = FACE + 0.011, 0.405                     # port axis of tee and valve
    TEE_X, PV_X = FACE + 0.022, FACE + 0.030         # inboard faces of tee and valve

    XPY, XPZ = 0.386, 0.320                          # crossover port face under the tee (the hourglass brace passes inboard)
    HOSE_X, HOSE_Y = 0.410, 0.410                    # front hose tabs (outboard of the horn, PARTS.md)
    FRONT_FIT_Z = 0.9885                             # front bulkhead fittings (brakes section) start at z 0.988: 0.5 mm thread overlap

    def hard(name, pts, rad=0.012):
        path = fillet_path(pts, rad, math.radians(12))
        return pipe(k, name, path, BRAKE_R, line, seg=12), path

    def rail_clip(name, path, z, side, up=False):
        p, t = at_z(path, z)
        pclip(k, name, p, t, rail_nt(z, side)[0], BRAKE_R, 0.004, steel, up=up)

    # junction tee (inlet from the master cylinder on top, front and rear outlets)
    tee = [k.box("_tee", ((FACE + TEE_X) / 2, 0.409, 0.320), (TEE_X - FACE, 0.038, 0.050), billet, r=0.0015),
           k.cyl("_tee_bf", (PX, PY, 0.344), (PX, PY, 0.348), 0.0075, billet, seg=24),
           k.cyl("_tee_br", (PX, PY, 0.296), (PX, PY, 0.292), 0.0075, billet, seg=24),
           k.cyl("_tee_bt", (PX, 0.427, 0.333), (PX, 0.431, 0.333), 0.0075, billet, seg=24),
           k.cyl("_tee_bx", (PX, 0.391, XPZ), (PX, XPY, XPZ), 0.0075, billet, seg=24)]      # 4th port (bottom): front crossover
    k.join("brake_junction_tee", tee)
    k.fasten("brake_junction_tee", (TEE_X, 0.418, 0.308), (-1, 0, 0), 0.006, TEE_X - FACE, nut=False)
    # proportioning valve
    body = k.box("_pv_body", ((FACE + PV_X) / 2, 0.4065, 0.190), (PV_X - FACE, 0.043, 0.080), billet, r=0.002)
    knob = k.lathe("_pv_knob", [(0, 0), (0.0075, 0), (0.0075, 0.008), (0.005, 0.008), (0.005, 0.014), (0.0115, 0.014), (0.0115, 0.028),
                                (0.0095, 0.030), (0, 0.030)], (PV_X, 0.398, 0.190), (1, 0, 0), m["black"], 40)
    for i in range(10):
        a = math.radians(36 * i)
        yy, zz = 0.398 + 0.0125 * math.cos(a), 0.190 + 0.0125 * math.sin(a)
        k.boolean(knob, k.cyl(f"_pv_fl{i}", (PV_X + 0.012, yy, zz), (PV_X + 0.035, yy, zz), 0.0022, m["black"], seg=12))
    barrel = k.lathe("_pv_barrel", [(0, -0.046), (0.0075, -0.046), (0.0075, -0.042), (0.010, -0.041), (0.010, 0.041), (0.0075, 0.042),
                                    (0.0075, 0.046), (0, 0.046)], (PX, PY, 0.190), (0, 0, 1), billet, 32)
    k.join("brake_proportioning_valve", [body, knob, barrel])
    for i, z in enumerate((0.163, 0.217)):
        k.fasten(f"brake_proportioning_valve_{i + 1}", (PV_X, 0.4195, z), (-1, 0, 0), 0.006, PV_X - FACE, nut=False)

    # tee -> valve
    k.join("brake_line_tee_to_valve", [hard("_bl_tv", [(PX, PY, 0.2925), (PX, PY, 0.2355)])[0],
                                       tube_nut(k, "_bn_tv1", (PX, PY, 0.292), (0, 0, -1), steel),
                                       tube_nut(k, "_bn_tv2", (PX, PY, 0.236), (0, 0, 1), steel)])

    # inlet from the (absent) master cylinder: out of the tee's top port, over onto the rail top, P-clipped there
    # either side of its expansion coil, ending in a capped union
    XI, YT, cz = -0.520, 0.450 + BRAKE_R + 0.0016, 0.333
    YU = YT + 0.004                                  # the union end is joggled up so its hex clears the rail top
    pts = fillet_path([(PX, 0.4305, cz), (PX, YT, cz), (XI, YT, cz), (XI, YT, 0.288)], 0.012, math.radians(12))
    for j in range(1, 33):                           # two-turn coil standing on edge above the rail
        a = 2 * math.pi * j / 16
        pts.append((XI + 0.012 * math.sin(a), YT + 0.012 * (1 - math.cos(a)), 0.288 - 0.024 * j / 32))
    pts += fillet_path([(XI, YT, 0.264), (XI, YT, 0.244), (XI, YU, 0.230), (XI, YU, 0.216)], 0.020, math.radians(6))[1:]
    k.join("brake_line_inlet", [pipe(k, "_bl_in", pts, BRAKE_R, line, seg=12),
                                tube_nut(k, "_bn_in1", (PX, 0.431, cz), (0, 1, 0), steel),
                                k.lathe("_bn_in2", [(0, 0), (0.0048, 0), (0.0048, 0.010), (0.0036, 0.012), (0, 0.012)], (XI, YU, 0.222), (0, 0, -1), blue, 6)])
    # the master cylinder is not part of the rolling chassis: the union is closed with a flare cap
    k.lathe("brake_line_inlet_cap", [(0, 0), (0.0034, 0), (0.0034, 0.003), (0.0052, 0.003), (0.0052, 0.0105), (0.0042, 0.012), (0, 0.012)],
            (XI, YU, 0.210), (0, 0, -1), billet, 6)
    for i, z in enumerate((0.304, 0.252)):
        pclip(k, f"brake_line_clip_inlet_{i + 1}", (XI, YT, z), (0, 0, -1), (0, -1, 0), BRAKE_R, 0.004, steel)

    # front branch: tee -> along the rail (middle run, then the angled transition) -> over the horn top ->
    # down its outer face -> into the front-left bulkhead fitting
    pts = [(PX, PY, 0.3475), (PX, PY, 0.366)]
    pts += rail_path(0.400, 0.868, OFF, DY, sx)      # leaves the face before the mid-plate tab legs (z 0.895 ...)
    q = rail_pt(0.890, OFF, 0, sx)
    pts += [(q[0], 0.4580, 0.890), (sx * (HOSE_X + 0.002), 0.4580, 0.928), (sx * HOSE_X, HOSE_Y, 0.958), (sx * HOSE_X, HOSE_Y, FRONT_FIT_Z - 0.0005)]
    ln, path = hard("_bl_f", pts)
    k.join("brake_line_front", [ln, tube_nut(k, "_bn_f1", (PX, PY, 0.348), (0, 0, 1), steel),
                                tube_nut(k, "_bn_f2", (sx * HOSE_X, HOSE_Y, FRONT_FIT_Z), (0, 0, -1), steel, ln=0.011)])
    for i, z in enumerate((0.470, 0.640, 0.800)):
        rail_clip(f"brake_line_clip_front_{i + 1}", path, z, sx)

    # front crossover: tee -> down to the gearbox crossmember rear face -> across -> right rail inner face (low) ->
    # under the horn -> up its outer face -> into the front-right bulkhead fitting
    BEAM_Z, BEAM_Y, BEAM_X = 0.425 - (BRAKE_R + 0.0016), 0.2225, 0.440   # below the beam's lightening holes and the mount pad
    XDY = -0.036
    pts = [(PX, XPY + 0.0005, XPZ), (PX, 0.345, XPZ), (-BEAM_X, BEAM_Y, BEAM_Z), (BEAM_X, BEAM_Y, BEAM_Z)]
    pts += rail_path(0.385, 0.865, OFF, XDY, 1)      # leaves the face before the mid-plate tab legs (z 0.895 ...)
    q = rail_pt(0.885, OFF, 0, 1)
    pts += [(q[0], 0.344, 0.885), (HOSE_X + 0.002, 0.344, 0.928), (HOSE_X, HOSE_Y, 0.958), (HOSE_X, HOSE_Y, FRONT_FIT_Z - 0.0005)]
    ln, path = hard("_bl_fx", pts)
    k.join("brake_line_front_crossover", [ln, tube_nut(k, "_bn_fx1", (PX, XPY, XPZ), (0, -1, 0), steel),
                                          tube_nut(k, "_bn_fx2", (HOSE_X, HOSE_Y, FRONT_FIT_Z), (0, 0, -1), steel, ln=0.011)])
    for i, x in enumerate((-0.370, -0.210, 0.0, 0.210, 0.370)):     # between the beam's lightening holes
        pclip(k, f"brake_line_clip_xmember_{i + 1}", (x, BEAM_Y, BEAM_Z), (1, 0, 0), (0, 0, 1), BRAKE_R, 0.004, steel, up=True)
    for i, z in enumerate((0.620, 0.800)):
        rail_clip(f"brake_line_clip_front_right_{i + 1}", path[len(path) // 3:], z, 1, up=True)

    # rear run: valve -> rail -> kick-up -> dive under the crossmember -> rear tee
    TZ = -1.079
    pts = [(PX, PY, 0.1445), (PX, PY, 0.124)]
    pts += rail_path(0.090, -0.900, OFF, DY, sx)
    XK = -(0.370 - OFF - 0.0004)                     # just off the rear-run face, round the rail's bend at z -1.00
    pts += [face_pt(-0.957, 0.540, OFF + 0.0004, sx), (XK, 0.540, -1.004), (XK, 0.540, -1.022), (-0.350, 0.550, -1.046), (-0.350, 0.550, TZ + 0.0115)]
    ln, path = hard("_bl_r", pts)                    # (crossmember bottom y 0.550)
    k.join("brake_line_rear", [ln, tube_nut(k, "_bn_r1", (PX, PY, 0.144), (0, 0, -1), steel),
                               tube_nut(k, "_bn_r2", (-0.350, 0.550, TZ + 0.012), (0, 0, 1), steel)])
    for i, z in enumerate((0.040, -0.200, -0.440, -0.800)):
        rail_clip(f"brake_line_clip_rear_{i + 1}", path, z, sx)

    # rear tee on the kicked-up rail inner face (x = -0.370), crossover to the right-hand hose tab
    k.box("brake_rear_tee", (-0.355, 0.554, TZ), (0.030, 0.042, 0.024), billet, r=0.0015)     # under the frame gusset (y 0.577)
    k.fasten("brake_rear_tee", (-0.340, 0.5655, TZ), (-1, 0, 0), 0.005, 0.030, nut=False)
    tube_nut(k, "brake_rear_tee_outlet_nut_left", (-0.350, 0.550, TZ - 0.012), (0, 0, -1), steel, ln=FIT_Z + (TZ - 0.012))
    # the crossover is tucked against the rear face of the kick-up crossmember (z -1.025), below its lightening holes
    KY, KZL = 0.5585, -1.025 - (BRAKE_R + 0.0016)
    for i, x in enumerate((-0.180, -0.060, 0.060, 0.180)):
        pclip(k, f"brake_line_clip_crossover_{i + 1}", (x, KY, KZL), (1, 0, 0), (0, 0, 1), BRAKE_R, 0.004, steel, up=True)
    k.join("brake_line_crossover", [hard("_bl_x", [(-0.3405, 0.550, TZ), (-0.318, 0.550, TZ), (-0.318, KY, KZL), (0.350, KY, KZL),
                                                   (0.350, 0.550, -1.066), (0.350, 0.550, -FIT_Z)])[0],
                                    tube_nut(k, "_bn_x1", (-0.340, 0.550, TZ), (1, 0, 0), steel),
                                    tube_nut(k, "_bn_x2", (0.350, 0.550, -FIT_Z), (0, 0, 1), steel, ln=0.011)])


# ============================================================================= entry point
def build(k):
    m = {
        "ti": k.mat("brushed_exhaust_titanium", 0x9A9488, 0.4, 0.85),
        "tint": k.mat("brushed_heat_tint", 0x5B4BD6, 0.3, 0.9),
        "straw": k.mat("brushed_heat_straw", 0xB8923A, 0.35, 0.9),
        "rubber": k.mat("rubber_black", 0x141414, 0.85, 0.0),
        "steel": k.mat("brushed_steel", 0x8D9096, 0.45, 0.9),
        "billet": k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9),
        "alu": k.mat("cast_alu_silver", 0xB9BDC3, 0.4, 0.85),
        "blue": k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        "braid": k.mat("braid_line", 0x8F949A, 0.5, 0.7),
        "chrome": k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1.0),
        "black": k.mat("cast_frame_black", 0x2B2E33, 0.55, 0.6),
    }
    for sx in (-1, 1):
        exhaust(k, sx, m)
    pe, de, re_, rd = fuel_cell(k, m)
    fuel_system(k, m, pe, de, re_, rd)
    brake_line(k, m)
