"""10_frame — the whole welded structure of the rolling chassis.

Rails, crossmembers, front subframe, hourglass bracing + driveshaft loop, back-half cage and every
frame-side tab / clevis / tower / post / pad of PARTS.md. Model coordinates: x right, y up, z front.
Everything is written once for the right side and mirrored through `Side(sx)`.
Set FRAME_SPLIT=1 in the environment to keep the weldment pieces as separate objects (debug close-ups).
"""
import math
import os

# ------------------------------------------------------------------ datums (PARTS.md)
PATH = [(0.36, 0.40, 1.85), (0.36, 0.40, 0.95), (0.52, 0.40, 0.55),
        (0.52, 0.40, -0.65), (0.40, 0.58, -1.00), (0.40, 0.58, -2.05)]
RX = 0.52                        # rail centreline |x| on the widened middle run (PARTS v3)
RIN, ROUT = RX - 0.030, RX + 0.030
RW, RH = 0.030, 0.050            # rail half width / half height
CAGE_R = 0.022
LF = (0.405, 0.270, 1.470)
LR = (0.405, 0.270, 1.130)
UF = (0.455, 0.520, 1.510)
UR = (0.455, 0.520, 1.090)
CT = (0.400, 0.750, 1.300)
CL = (0.550, 0.224, 1.297)       # front coilover lower eye (front suspension's point; clearance only)
LFP = (0.440, 0.305, -0.550)
UFP = (0.330, 0.475, -0.690)
STP = (0.505, 0.860, -1.310)
PF = (0.375, 0.470, -1.360)
ARB = (0.385, 0.515, -1.020)
LOOP_C = (0.0, 0.4025, -0.250)
MAIN_Z, REAR_Z = -0.72, -1.42
BEAM_Z = (-1.600, -1.900)
CRADLE_Y = 0.575


# ------------------------------------------------------------------ small vector helpers (engine coords)
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def unit(a):
    n = length(a)
    return (a[0] / n, a[1] / n, a[2] / n)
def lerp(a, b, t): return add(a, mul(sub(b, a), t))


def perp_basis(a):
    a = unit(a)
    h = (0, 1, 0) if abs(a[1]) < 0.9 else (1, 0, 0)
    e1 = unit(cross(a, h))
    return e1, cross(a, e1)


def circ(cu, cv, r, n=28, a0=0.0, a1=360.0):
    full = abs(a1 - a0) >= 359.99
    m = n if full else n + 1
    return [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cv + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(m)]


def hull(points):
    pts = sorted(set((round(p[0], 7), round(p[1], 7)) for p in points))
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) -
                                     (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 1e-12:
                out.pop()
            out.append(p)
        return out
    lo, up = half(pts), half(reversed(pts))
    return lo[:-1] + up[:-1]


def fillet(pts, R, n=8):
    """Polyline through pts with every interior corner rounded to radius R. Returns (polyline, arc midpoints,
    arc mid tangents)."""
    out, mids, tans = [pts[0]], [], []
    for i in range(1, len(pts) - 1):
        P = pts[i]
        d1, d2 = unit(sub(P, pts[i - 1])), unit(sub(pts[i + 1], P))
        c = max(-1.0, min(1.0, dot(d1, d2)))
        phi = math.acos(c)
        if phi < 1e-4:
            out.append(P)
            continue
        L = R * math.tan(phi / 2)
        T1 = sub(P, mul(d1, L))
        pr = unit(sub(d2, mul(d1, c)))
        C = add(T1, mul(pr, R))
        for j in range(n + 1):
            a = phi * j / n
            out.append(add(C, add(mul(pr, -R * math.cos(a)), mul(d1, R * math.sin(a)))))
        a = phi / 2
        mids.append(add(C, add(mul(pr, -R * math.cos(a)), mul(d1, R * math.sin(a)))))
        tans.append(unit(add(d1, d2)))
    out.append(pts[-1])
    return out, mids, tans


def resample(pts, step):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = length(sub(b, a))
        if d < 1e-9:
            continue
        n = max(1, int(round(d / step)))
        for i in range(1, n + 1):
            out.append(lerp(a, b, i / n))
    return out


# ------------------------------------------------------------------ rail geometry
def rail_rings():
    rings = []
    for i, P in enumerate(PATH):
        if i in (0, len(PATH) - 1):
            m = (0.0, 0.0, 1.0)
        else:
            m = unit(add(unit(sub(P, PATH[i - 1])), unit(sub(PATH[i + 1], P))))
        ring = []
        for a, b in ((-RW, -RH), (RW, -RH), (RW, RH), (-RW, RH)):
            ring.append((P[0] + a, P[1] + b, P[2] - (a * m[0] + b * m[1]) / m[2]))
        rings.append(ring)
    return rings


def _pw(z, table):
    """piecewise linear in z (table sorted by descending z)."""
    if z >= table[0][0]:
        return table[0][1]
    for (z0, v0), (z1, v1) in zip(table, table[1:]):
        if z1 <= z <= z0:
            return v0 + (v1 - v0) * (z0 - z) / (z0 - z1)
    return table[-1][1]


def rail_cx(z): return _pw(z, [(0.95, 0.36), (0.55, RX), (-0.65, RX), (-1.00, 0.40)])
def rail_cy(z): return _pw(z, [(-0.65, 0.40), (-1.00, 0.58)])
def rail_in(z): return _pw(z, [(0.9442, 0.33), (0.5442, RIN), (-0.65, RIN), (-1.00, 0.37)])
def rail_out(z): return _pw(z, [(0.9558, 0.39), (0.5558, ROUT), (-0.65, ROUT), (-1.00, 0.43)])
def rail_top(z): return _pw(z, [(-0.638, 0.45), (-0.988, 0.63)])
def rail_bot(z): return _pw(z, [(-0.662, 0.35), (-1.012, 0.53)])


# ====================================================================================================
def build(k):
    SPLIT = bool(os.environ.get("FRAME_SPLIT"))
    LIGHT = bool(os.environ.get("FRAME_LIGHT"))     # debug only: pale paint so the review renders read
    FB = k.mat("cast_frame_black", 0xA9AFB8 if LIGHT else 0x2B2E33, 0.55, 0.6)
    CG = k.mat("brushed_tube_grey", 0xC9B58A if LIGHT else 0x555A61, 0.5, 0.75)
    RUB = k.mat("rubber_black", 0x141414, 0.85, 0.0)
    STEEL = k.mat("brushed_steel", 0x8D9096, 0.45, 0.9)

    frame, cage = [], []
    used = {}

    def uniq(name):
        n = used.get(name, 0) + 1
        used[name] = n
        return name if n == 1 else f"{name}_{n}"

    def prism(name, base, off, material):
        n = len(base)
        vs = [k.V(*p) for p in base] + [k.V(*add(p, off)) for p in base]
        fs = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        fs += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return k._new(name, vs, fs, material)

    def hole_r(d):
        return d / 2 - 0.0001

    class Side:
        def __init__(self, sx, suffix):
            self.sx, self.suf = sx, suffix

        def nm(self, name):
            return uniq(name + self.suf)

        def P(self, p):
            return (self.sx * p[0], p[1], p[2])

        def box(self, name, c, size, material=FB, bev=0.0015, seg=2):
            ob = k.box(self.nm(name), self.P(c), size, material)
            if bev:
                k.bevel(ob, bev, seg)
            return ob

        def cyl(self, name, p, q, r, material=FB, seg=32, r2=None):
            return k.smooth(k.cyl(self.nm(name), self.P(p), self.P(q), r, material, r2=r2, seg=seg))

        def tube(self, name, pts, r, material=FB, seg=32):
            return k.tube(self.nm(name), [self.P(p) for p in pts], r, material, seg=seg, smooth_path=False)

        def plate(self, name, axis, c0, t, outline, holes=(), bev=0.0012, material=FB):
            """Flat laser-cut plate. axis 'x': outline is (z, y), plate spans x c0..c0+t (mirrored by sx);
            axis 'y': outline (x, z), spans y c0..c0+t; axis 'z': outline (x, y), spans z c0..c0+t."""
            sx = self.sx
            if axis == "x":
                base = [(sx * c0, v, u) for u, v in outline]
                off = (sx * t, 0, 0)
            elif axis == "y":
                base = [(sx * u, c0, v) for u, v in outline]
                off = (0, t, 0)
            else:
                base = [(sx * u, v, c0) for u, v in outline]
                off = (0, 0, t)
            ob = prism(self.nm(name), base, off, material)
            for i, (u, v, r) in enumerate(holes):
                if axis == "x":
                    p, q = (sx * (c0 - 0.01), v, u), (sx * (c0 + t + 0.01), v, u)
                elif axis == "y":
                    p, q = (sx * u, c0 - 0.01, v), (sx * u, c0 + t + 0.01, v)
                else:
                    p, q = (sx * u, v, c0 - 0.01), (sx * u, v, c0 + t + 0.01)
                k.boolean(ob, k.cyl(uniq("_cut"), p, q, r, material, seg=40))
            if bev:
                k.bevel(ob, bev, 2)
            return k.smooth(ob)

        def drill(self, ob, p, q, r):
            k.boolean(ob, k.cyl(uniq("_cut"), self.P(p), self.P(q), r, FB, seg=32))
            return ob

        def bead(self, name, pts, r=0.0034, material=FB, closed=False, step=0.007):
            pts = list(pts)
            if closed:      # start mid-segment, run right round, finish just past the start (no coincident rings)
                start = lerp(pts[0], pts[1], 0.5)
                pts = [start] + pts[1:] + [pts[0], start]
            pts = resample(pts, step)
            radii = [r if i % 2 == 0 else r * 0.72 for i in range(len(pts))]
            if closed:
                pts[-1] = add(pts[-1], mul(unit(sub(pts[1], pts[0])), 0.0013))
                radii[-1] = r * 0.86
            return k.tube(self.nm(name), [self.P(p) for p in pts], radii, material, seg=8, smooth_path=False)

        def bead_rect(self, name, axis, c, u0, u1, v0, v1, material=FB, r=0.0036):
            """closed bead around a rectangle lying in the plane axis = c (same (u, v) convention as plate)."""
            if axis == "x":
                pts = [(c, v0, u0), (c, v0, u1), (c, v1, u1), (c, v1, u0)]
            elif axis == "y":
                pts = [(u0, c, v0), (u1, c, v0), (u1, c, v1), (u0, c, v1)]
            else:
                pts = [(u0, v0, c), (u1, v0, c), (u1, v1, c), (u0, v1, c)]
            return self.bead(name, pts, r, material, closed=True)

        def bead_tube(self, name, far, end, r1, target, material=FB, r=0.0042, n=40):
            """weld bead where a round tube (axis far->end, radius r1) meets `target`:
            ('plane', point, normal) or ('cyl', point_on_axis, axis_dir, radius). Right-side coords."""
            a = unit(sub(end, far))
            e1, e2 = perp_basis(a)
            pts = []
            for i in range(n):
                th = 2 * math.pi * i / n
                O = add(far, add(mul(e1, r1 * math.cos(th)), mul(e2, r1 * math.sin(th))))
                if target[0] == "plane":
                    _, pp, nn = target
                    den = dot(a, nn)
                    t = dot(sub(pp, O), nn) / den if abs(den) > 1e-6 else length(sub(end, far))
                elif target[0] == "planes":     # convex corner of flat faces: the tube stops at the first one it meets
                    t = min(dot(sub(pp, O), nn) / dot(a, nn) for pp, nn in target[1])
                else:
                    _, Q, b, r2 = target
                    b = unit(b)
                    w = sub(O, Q)
                    wp = sub(w, mul(b, dot(w, b)))
                    ap = sub(a, mul(b, dot(a, b)))
                    A, B, C = dot(ap, ap), 2 * dot(wp, ap), dot(wp, wp) - r2 * r2
                    disc = B * B - 4 * A * C
                    t = (-B - math.sqrt(disc)) / (2 * A) if disc > 0 else -B / (2 * A)
                pts.append(add(O, mul(a, t)))
            return self.bead(name, pts, r, material, closed=True, step=0.006)

    R, L, C = Side(1, "_right"), Side(-1, "_left"), Side(1, "")
    SIDES = (R, L)

    # ============================================================================================ RAILS
    rings = rail_rings()
    rails = {}
    # exact planes of the rail faces on the kick-up run (the run slopes in x AND y, so its faces are skewed)
    _k3, _k4 = rings[3], rings[4]            # ring corners: inner-bottom, outer-bottom, outer-top, inner-top
    kick_n = unit(cross(sub(_k4[3], _k3[3]), sub(_k3[2], _k3[3])))
    if kick_n[1] < 0:
        kick_n = mul(kick_n, -1)
    KTOP = (_k3[3], kick_n)                  # top face
    kin_n = unit(cross(sub(_k3[3], _k3[0]), sub(_k4[0], _k3[0])))
    KIN = (_k3[0], kin_n)                    # inner face
    MID_IN = ((RIN, 0.40, 0.0), (1.0, 0.0, 0.0))

    def ktop_y(x, z):
        p0, n = KTOP
        return p0[1] - (n[0] * (x - p0[0]) + n[2] * (z - p0[2])) / n[1]
    for S in SIDES:
        vs, fs = [], []
        for ring in rings:
            vs += [k.V(*S.P(p)) for p in ring]
        for i in range(len(rings) - 1):
            for j in range(4):
                a, b = i * 4 + j, i * 4 + (j + 1) % 4
                fs.append((a, b, b + 4, a + 4))
        fs.append((0, 1, 2, 3))
        n0 = (len(rings) - 1) * 4
        fs.append((n0, n0 + 1, n0 + 2, n0 + 3))
        rail = k._new(S.nm("frame_rail"), vs, fs, FB)
        k.bevel(rail, 0.006, 3)
        # visibly hollow open ends (4 mm wall)
        for zc in (1.85, -2.05):
            cut = k.box(uniq("_cut"), S.P((PATH[0][0] if zc > 0 else PATH[-1][0], PATH[0][1] if zc > 0 else PATH[-1][1], zc)),
                        (2 * RW - 0.008, 2 * RH - 0.008, 0.16), FB, r=0.003)
            k.boolean(rail, cut)
        # tapped holes for the sway bar bushing blocks (M8, blind, from the bottom face)
        for dz in (-0.028, 0.028):
            S.drill(rail, (0.360, 0.336, 1.710 + dz), (0.360, 0.364, 1.710 + dz), hole_r(0.008))
        k.smooth(rail)
        rails[S] = rail
        frame.append(rail)

    # fish-plates over the four rail bends (outer face) with plug welds
    def fish_plate(S, zc, Lh, h):
        prof = [(-Lh, 0), (-Lh * 0.45, h), (0, h), (Lh * 0.45, h), (Lh, 0), (Lh * 0.45, -h), (0, -h), (-Lh * 0.45, -h)]
        fr, bk = [], []
        for dz, dy in prof:
            z = zc + dz
            y = rail_cy(z) + dy
            fr.append(k.V(*S.P((rail_out(z) + 0.003, y, z))))
            bk.append(k.V(*S.P((rail_out(z) - 0.004, y, z))))
        vs = fr + bk
        fs = [(0, 1, 2, 6, 7), (2, 3, 4, 5, 6), (8, 15, 14, 10, 9), (10, 14, 13, 12, 11)]
        fs += [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)]
        ob = k._new(S.nm("rail_fish_plate"), vs, fs, FB)
        k.bevel(ob, 0.001, 2)
        frame.append(ob)
        for dz in (-Lh * 0.5, Lh * 0.5):
            z = zc + dz
            frame.append(S.cyl("fish_plate_plug_weld", (rail_out(z) - 0.002, rail_cy(z), z), (rail_out(z) + 0.0056, rail_cy(z), z), 0.007, seg=20, r2=0.0052))

    for S in SIDES:
        fish_plate(S, 0.925, 0.060, 0.036)   # kept clear of the brake hose tab at z 1.01
        fish_plate(S, 0.55, 0.075, 0.036)
        fish_plate(S, -0.65, 0.075, 0.036)
        fish_plate(S, -1.00, 0.075, 0.036)

    # ================================================================================= FRONT CROSSMEMBER
    fx = C.box("front_crossmember", (0, 0.40, 1.82), (0.67, 0.070, 0.050), bev=0.005, seg=3)
    for x in (-0.10, 0.0, 0.10):
        C.drill(fx, (x, 0.400, 1.78), (x, 0.400, 1.86), 0.015)
    frame.append(fx)
    for S in SIDES:
        frame.append(S.bead_rect("weld_front_xmember", "x", 0.33, 1.795, 1.845, 0.365, 0.435))
        # corner gusset (plan triangle with lightening hole) behind the crossmember
        frame.append(S.plate("front_xmember_gusset", "y", 0.397, 0.006,
                             [(0.335, 1.800), (0.335, 1.690), (0.225, 1.800)], holes=[(0.303, 1.768, 0.014)]))
        frame.append(S.bead("weld_front_gusset", [(0.33, 0.403, 1.795), (0.33, 0.403, 1.695)], 0.0025))
        frame.append(S.bead("weld_front_gusset", [(0.325, 0.403, 1.795), (0.232, 0.403, 1.795)], 0.0025))
        # tie-down / tow eye on the front face
        frame.append(S.plate("front_tow_eye", "x", 0.197, 0.006,
                             hull([(1.840, 0.368), (1.840, 0.432)] + circ(1.872, 0.400, 0.024)), holes=[(1.872, 0.400, 0.011)]))
        frame.append(S.bead("weld_tow_eye", [(0.1965, 0.370, 1.845), (0.1965, 0.430, 1.845)], 0.0025))
        frame.append(S.bead("weld_tow_eye", [(0.2035, 0.370, 1.845), (0.2035, 0.430, 1.845)], 0.0025))

    # bowed round tube between the horns ahead of the subframe (refs/plan.png), fish-mouthed into the rail inner faces
    BOW_C, BOW_S, BOW_Z = 0.336, 0.055, 1.600
    BOW_R = (BOW_C ** 2 + BOW_S ** 2) / (2 * BOW_S)
    bow_a = math.asin(BOW_C / BOW_R)
    def bow_pt(t):
        return (BOW_R * math.sin(t), 0.400, BOW_Z + BOW_S - BOW_R + BOW_R * math.cos(t))
    frame.append(C.tube("front_bow_tube", [bow_pt(-bow_a + 2 * bow_a * i / 28) for i in range(29)], 0.020))
    for S in SIDES:
        frame.append(S.bead_tube("weld_front_bow", bow_pt(bow_a * 0.75), bow_pt(bow_a), 0.020, ("plane", (0.33, 0.40, BOW_Z), (1, 0, 0))))
        # flat gusset tying the bow to the rail (plan triangle behind the joint)
        frame.append(S.plate("front_bow_gusset", "y", 0.397, 0.006,
                             [(0.332, BOW_Z - 0.012), (0.332, BOW_Z - 0.075), (0.268, bow_pt(math.asin(0.268 / BOW_R))[2] - 0.012)], bev=0.001))
        frame.append(S.bead("weld_front_bow_gusset", [(0.33, 0.403, BOW_Z - 0.020), (0.33, 0.403, BOW_Z - 0.072)], 0.0025))

    # ============================================================================== GEARBOX CROSSMEMBER
    GB_Z = 0.450
    GFX = RX - 0.025 - 0.008        # beam end / flange inner face: the 8 mm flange bolts flat on the upright's inner face
    for S in SIDES:
        up = S.box("gearbox_xmember_upright", (RX, 0.285, GB_Z), (0.050, 0.140, 0.050), bev=0.004, seg=3)
        for y in (0.293, 0.322):
            S.drill(up, (RX - 0.04, y, GB_Z), (RX + 0.04, y, GB_Z), hole_r(0.010))
        frame.append(up)
        frame.append(S.bead_rect("weld_gearbox_upright", "y", 0.350, RX - 0.025, RX + 0.025, 0.425, 0.475))
        # fore/aft gussets upright -> rail bottom
        for sz in (-1, 1):
            z0 = GB_Z + sz * 0.025
            frame.append(S.plate("gearbox_upright_gusset", "x", RX - 0.003, 0.006,
                                 [(z0 - sz * 0.004, 0.352), (z0 + sz * 0.055, 0.352), (z0 - sz * 0.004, 0.262)]))
    beam = C.box("gearbox_xmember_beam", (0, 0.240, GB_Z), (2 * GFX, 0.050, 0.050), bev=0.004, seg=3)
    for x in (-0.41, -0.33, -0.25, -0.17, 0.17, 0.25, 0.33, 0.41):
        C.drill(beam, (x, 0.240, GB_Z - 0.04), (x, 0.240, GB_Z + 0.04), 0.011)
    pad = C.plate("gearbox_mount_pad", "y", 0.255, 0.010,
                  hull(circ(-0.068, 0.4195, 0.012) + circ(0.068, 0.4195, 0.012) + circ(-0.068, 0.4805, 0.012) + circ(0.068, 0.4805, 0.012)))
    k.boolean(beam, pad, "UNION")
    gb_parts = [beam]
    for S in SIDES:
        fl = S.plate("gearbox_xmember_flange", "x", GFX, 0.008,
                     hull([(0.420, 0.215), (0.480, 0.215)] + circ(0.432, 0.323, 0.012) + circ(0.468, 0.323, 0.012)),
                     holes=[(GB_Z, 0.293, hole_r(0.010)), (GB_Z, 0.322, hole_r(0.010))])
        gb_parts.append(fl)
        for z0 in (0.428, 0.468):
            gb_parts.append(S.plate("gearbox_xmember_flange_gusset", "z", z0, 0.004,
                                    [(GFX + 0.002, 0.262), (GFX - 0.062, 0.262), (GFX + 0.002, 0.279)], bev=0.0008))
        gb_parts.append(S.bead_rect("weld_gearbox_flange", "x", GFX, 0.425, 0.475, 0.215, 0.265))
    for x in (-0.040, 0.040):   # mount bolts come up through the beam (driveline owns them)
        C.drill(beam, (x, 0.20, GB_Z), (x, 0.28, GB_Z), hole_r(0.010))
    k.join("gearbox_crossmember", gb_parts)
    for S in SIDES:
        for tag, y in (("lower", 0.293), ("upper", 0.322)):
            k.fasten(f"gearbox_crossmember_{tag}{S.suf}", (S.sx * GFX, y, GB_Z), (S.sx, 0, 0), 0.010, 0.058)

    # =================================================================================== MID CROSSMEMBER
    MZ = -0.65
    MX = RIN + 0.015        # tube ends run 15 mm into the rails
    mid_pts = [(-MX, 0.40, MZ), (-0.26, 0.40, MZ), (-0.20, 0.495, MZ), (0.20, 0.495, MZ), (0.26, 0.40, MZ), (MX, 0.40, MZ)]
    mid_poly, _, _ = fillet(mid_pts, 0.035, 8)
    frame.append(C.tube("mid_crossmember_tube", mid_poly, 0.025))
    for S in SIDES:
        frame.append(S.bead_tube("weld_mid_xmember", (0.30, 0.40, MZ), (0.42, 0.40, MZ), 0.025, ("planes", (MID_IN, KIN))))
        # hump gusset under the bend (plate in the tube plane)
        frame.append(S.plate("mid_xmember_hump_gusset", "z", MZ - 0.003, 0.006,
                             [(0.205, 0.487), (0.262, 0.487), (0.262, 0.405), (0.250, 0.405)], bev=0.001))
        # upper 4-link clevis UFp on the crossmember
        for i, x0 in enumerate((UFP[0] - 0.021 - 0.008, UFP[0] + 0.021)):
            frame.append(S.plate("upper_link_frame_clevis_plate", "x", x0, 0.008,
                                 hull(circ(UFP[2], UFP[1], 0.022) + circ(MZ, 0.40, 0.021) + [(MZ + 0.022, 0.385), (MZ + 0.024, 0.415)]),
                                 holes=[(UFP[2], UFP[1], hole_r(0.012))]))
            xb = x0 if i == 0 else x0 + 0.008
            frame.append(S.bead("weld_upper_link_clevis", [(xb, 0.40 + 0.0255 * math.sin(math.radians(20 + 14 * j)), MZ + 0.0255 * math.cos(math.radians(20 + 14 * j)))
                                                       for j in range(12)], 0.0025))
        # tie strap between the clevis plates, in front of the tube
        frame.append(S.box("upper_link_clevis_strap", (UFP[0], 0.402, MZ + 0.0265), (0.058, 0.030, 0.005), bev=0.001))

    # ================================================================================ KICK-UP CROSSMEMBER
    KZ = -1.00
    kick_x = C.box("kickup_crossmember", (0, 0.580, KZ), (0.766, 0.060, 0.050), bev=0.005, seg=3)
    for x in (-0.24, -0.12, 0.0, 0.12, 0.24):
        C.drill(kick_x, (x, 0.580, KZ - 0.04), (x, 0.580, KZ + 0.04), 0.015)
    frame.append(kick_x)
    RZ = -2.03
    rear_x = C.box("rear_crossmember", (0, 0.580, RZ), (0.75, 0.080, 0.040), bev=0.004, seg=3)
    for x in (-0.29, -0.20, -0.11, 0.11, 0.20, 0.29):
        C.drill(rear_x, (x, 0.580, RZ - 0.04), (x, 0.580, RZ + 0.04), 0.018)
    frame.append(rear_x)
    for S in SIDES:
        frame.append(S.bead_rect("weld_kickup_xmember", "x", 0.37, KZ - 0.025, KZ + 0.025, 0.55, 0.61))
        frame.append(S.bead_rect("weld_rear_xmember", "x", 0.37, RZ - 0.019, RZ + 0.02, 0.54, 0.62))
        frame.append(S.plate("kickup_xmember_gusset", "y", 0.577, 0.006,
                             [(0.375, KZ - 0.020), (0.375, KZ - 0.130), (0.265, KZ - 0.020)], holes=[(0.343, KZ - 0.052, 0.014)]))
        frame.append(S.bead("weld_kickup_gusset", [(0.37, 0.583, KZ - 0.027), (0.37, 0.583, KZ - 0.125)], 0.0025))
        frame.append(S.bead("weld_kickup_gusset", [(0.365, 0.583, KZ - 0.025), (0.272, 0.583, KZ - 0.025)], 0.0025))
        frame.append(S.plate("rear_xmember_gusset", "y", 0.577, 0.006,
                             [(0.375, RZ + 0.015), (0.375, RZ + 0.115), (0.275, RZ + 0.015)], holes=[(0.345, RZ + 0.046, 0.013)]))
        frame.append(S.bead("weld_rear_gusset", [(0.37, 0.583, RZ + 0.022), (0.37, 0.583, RZ + 0.110)], 0.0025))

    # ===================================================================================== FRONT SUBFRAME
    SF_Y0, SF_Y1, SF_Z0, SF_Z1 = 0.240, 0.300, 1.090, 1.510
    sf_front = C.box("subframe_front_member", (0, 0.270, 1.4525), (0.67, 0.060, 0.115), bev=0.005, seg=3)
    for x in (-0.160, 0.160):       # rack saddle bolts, M8 blind from the top face
        for z in (1.440 - 0.036, 1.440 + 0.036):
            C.drill(sf_front, (x, 0.286, z), (x, 0.302, z), hole_r(0.008))
    frame.append(sf_front)
    sf_rear = C.box("subframe_rear_member", (0, 0.270, 1.115), (0.67, 0.060, 0.050), bev=0.005, seg=3)
    for x in (-0.22, -0.11, 0.0, 0.11, 0.22):
        C.drill(sf_rear, (x, 0.270, 1.08), (x, 0.270, 1.15), 0.013)
    frame.append(sf_rear)
    for S in SIDES:
        frame.append(S.box("subframe_side_member", (0.355, 0.270, 1.300), (0.050, 0.060, 0.420), bev=0.005, seg=3))
        # V brace tubes under the rack
        frame.append(S.cyl("subframe_v_brace", (0.335, 0.268, 1.140), (0.030, 0.268, 1.400), 0.015, seg=24))
        frame.append(S.bead_tube("weld_subframe_brace", (0.03, 0.268, 1.40), (0.335, 0.268, 1.14), 0.015, ("plane", (0.33, 0.27, 1.14), (1, 0, 0)), r=0.0025, n=24))
        frame.append(S.bead_tube("weld_subframe_brace", (0.335, 0.268, 1.14), (0.03, 0.268, 1.40), 0.015, ("plane", (0.0, 0.27, 1.395), (0, 0, 1)), r=0.0025, n=24))
        # inside corner gussets with holes
        frame.append(S.plate("subframe_corner_gusset", "y", 0.267, 0.006,
                             [(0.335, 1.400), (0.335, 1.320), (0.255, 1.400)], holes=[(0.3115, 1.3765, 0.010)]))
        # uprights to the rail bottom (kept out of z 1.40 .. 1.48)
        for zc, zl in ((1.115, 0.050), (1.300, 0.050), (1.4975, 0.025)):
            frame.append(S.box("subframe_upright", (0.360, 0.325, zc), (0.050, 0.060, zl), bev=0.004, seg=3))
            frame.append(S.bead_rect("weld_subframe_upright", "y", 0.350, 0.335, 0.385, zc - zl / 2, zc + zl / 2, r=0.0028))
            frame.append(S.bead_rect("weld_subframe_upright", "y", 0.300, 0.335, 0.385, zc - zl / 2, zc + zl / 2, r=0.0028))
        for z0, sz in ((1.140, 1), (1.275, -1), (1.325, 1)):
            frame.append(S.plate("subframe_upright_gusset", "x", 0.357, 0.006,
                                 [(z0 - sz * 0.004, 0.298), (z0 - sz * 0.004, 0.352), (z0 + sz * 0.055, 0.352)], bev=0.001))
        # lower arm pivot clevises (U brackets on the subframe side face)
        for tag, Pt in (("front", LF), ("rear", LR)):
            outline = hull([(0.372, 0.243), (0.372, 0.297), (0.392, 0.297), (0.392, 0.243)] + circ(Pt[0], Pt[1], 0.022))
            for z0 in (Pt[2] + 0.027, Pt[2] - 0.027 - 0.006):
                frame.append(S.plate(f"lower_arm_clevis_{tag}_plate", "z", z0, 0.006, outline, holes=[(Pt[0], Pt[1], hole_r(0.012))]))
                for zb in (z0, z0 + 0.006):
                    if abs(zb - Pt[2]) > 0.03:      # outside faces only: the bushing fills the gap
                        frame.append(S.bead("weld_lower_arm_clevis", [(0.380, 0.246, zb), (0.380, 0.294, zb)], 0.0025))
            frame.append(S.box(f"lower_arm_clevis_{tag}_back", (0.3805, 0.270, Pt[2]), (0.005, 0.054, 0.066), bev=0.001))

    # ============================================================== UPPER ARM BRACKETS + SHOCK TOWERS
    for S in SIDES:
        for tag, Pt in (("front", UF), ("rear", UR)):
            arc = circ(Pt[0], Pt[1], 0.022, 20, 115, -70)
            outline = [(0.338, 0.440), (0.338, 0.472)] + arc + [(0.397, 0.400), (0.385, 0.400), (0.385, 0.440)]
            for z0 in (Pt[2] + 0.027, Pt[2] - 0.027 - 0.006):
                frame.append(S.plate(f"upper_arm_bracket_{tag}_plate", "z", z0, 0.006, outline,
                                     holes=[(Pt[0], Pt[1], hole_r(0.012))]))
                for zb in (z0, z0 + 0.006):
                    if abs(zb - Pt[2]) > 0.03:
                        frame.append(S.bead("weld_upper_arm_bracket", [(0.340, 0.450, zb), (0.388, 0.450, zb)], 0.0025))
                        frame.append(S.bead("weld_upper_arm_bracket", [(0.390, 0.447, zb), (0.390, 0.402, zb)], 0.0025))
            # back web tying the two plates together + top strap
            frame.append(S.box(f"upper_arm_bracket_{tag}_web", (0.383, 0.474, Pt[2]), (0.006, 0.060, 0.062), bev=0.001))
            frame.append(S.box(f"upper_arm_bracket_{tag}_foot", (0.360, 0.4525, Pt[2]), (0.052, 0.005, 0.080), bev=0.001))
        # coilover tower: stands on the rail top, leans INBOARD and reaches back out to CT with an ear, so the
        # leaning spring (r 0.052 about CL -> CT) has free room outboard of it. Everything more than 70 mm
        # below CT along the damper axis stays >= 65 mm from that axis.
        arc = circ(CT[0], CT[1], 0.024, 24, 120, -75)
        inner = [(0.334, 0.440), (0.334, 0.470), (0.316, 0.660), (0.330, 0.735), (0.372, 0.772)]
        outline = (inner + arc +
                   [(0.385, 0.705), (0.352, 0.680), (0.362, 0.640), (0.392, 0.540), (0.398, 0.500),
                    (0.398, 0.365), (0.385, 0.365), (0.385, 0.440)])
        holes = [(CT[0], CT[1], hole_r(0.012)), (0.361, 0.535, 0.020), (0.346, 0.610, 0.014), (0.358, 0.722, 0.009)]
        for z0 in (CT[2] + 0.020, CT[2] - 0.020 - 0.007):
            frame.append(S.plate("shock_tower_plate", "z", z0, 0.007, outline, holes=holes))
            for zb in (z0, z0 + 0.007):
                if abs(zb - CT[2]) > 0.024:
                    frame.append(S.bead("weld_shock_tower", [(0.336, 0.450, zb), (0.388, 0.450, zb)], 0.003))
                    frame.append(S.bead("weld_shock_tower", [(0.390, 0.445, zb), (0.390, 0.368, zb)], 0.003))
        # inboard web + top cap closing the tower into a channel (one bent strip, 5.5 mm, between the plates)
        wt = 0.0055
        web = [(0.334, 0.448)] + inner[1:]
        back = []
        for i, q in enumerate(web):
            a_ = web[max(i - 1, 0)]
            b_ = web[min(i + 1, len(web) - 1)]
            dx, dy = b_[0] - a_[0], b_[1] - a_[1]
            ln = math.hypot(dx, dy)
            back.append((q[0] + wt * dy / ln, q[1] - wt * dx / ln))
        back[0] = (web[0][0] + wt, web[0][1])
        frame.append(S.plate("shock_tower_web", "z", CT[2] - 0.022, 0.044, web + back[::-1], bev=0.001))
        # stiffening lip along the outboard edge of the neck (keeps the two ears from spreading)
        frame.append(S.plate("shock_tower_neck_tie", "z", CT[2] - 0.022, 0.044,
                             [(0.3525, 0.6805), (0.3620, 0.6400), (0.3575, 0.6390), (0.3480, 0.6790)], bev=0.001))
        # fore/aft foot gussets on the rail top
        for sz in (-1, 1):
            z0 = CT[2] + sz * 0.0235
            frame.append(S.plate("shock_tower_foot_gusset", "x", 0.357, 0.006,
                                 [(z0, 0.448), (z0 + sz * 0.060, 0.448), (z0, 0.530)], bev=0.001))
            frame.append(S.bead("weld_tower_gusset", [(0.360, 0.451, z0 + sz * 0.006), (0.360, 0.451, z0 + sz * 0.058)], 0.0025))

        # ---- front brake hose tab (rail outer face) -------------------------------------------
        frame.append(S.plate("front_brake_hose_tab", "z", 1.0075, 0.005,
                             hull([(0.385, 0.393), (0.385, 0.427)] + circ(0.410, 0.410, 0.015)), holes=[(0.410, 0.410, 0.005)], bev=0.001))
        for zb in (1.0075, 1.0125):
            frame.append(S.bead("weld_front_hose_tab", [(0.390, 0.394, zb), (0.390, 0.426, zb)], 0.0022))

        # ---- mid-plate tabs (angle brackets, front faces z = 0.956) ---------------------------
        for y in (0.375, 0.425):
            tab = S.plate("mid_plate_tab", "z", 0.948, 0.008,
                          [(0.270, y - 0.015), (0.336, y - 0.015), (0.336, y + 0.015), (0.270, y + 0.015)],
                          holes=[(0.300, y, hole_r(0.010))], bev=0.0015)
            frame.append(tab)
            frame.append(S.plate("mid_plate_tab_leg", "y", y - 0.015, 0.030,
                                 [(0.3225, 0.9485), (0.3320, 0.9485), (0.3530, 0.895), (0.3460, 0.895)], bev=0.001))
            frame.append(S.bead("weld_mid_plate_tab", [(0.3480, y - 0.014, 0.898), (0.3480, y + 0.014, 0.898)], 0.0022))
            frame.append(S.bead("weld_mid_plate_tab", [(0.3295, y + 0.015, 0.946), (0.3490, y + 0.015, 0.899)], 0.0022))
        frame.append(S.plate("mid_plate_tab_gusset", "y", 0.397, 0.006,
                             [(0.278, 0.9485), (0.3320, 0.9485), (0.3540, 0.890)], bev=0.001))

        # ---- lower 4-link frame clevis LFp on a gusseted drop bracket ---------------------------
        # (the rail is at |x| 0.49 .. 0.55 here; the clevis stays at |x| 0.44, inboard of it)
        bz0, bz1 = LFP[2] - 0.060, LFP[2] + 0.060
        bx0 = LFP[0] - 0.021 - 0.008 - 0.006
        # mounting plate flat under the rail bottom, cantilevered inboard over the clevis
        mp = S.plate("lower_link_bracket_top_plate", "y", 0.344, 0.006,
                     [(bx0, bz0), (ROUT - 0.006, bz0), (ROUT - 0.006, bz1), (bx0, bz1)], holes=[(RX, bz0 + 0.022, 0.006), (RX, bz1 - 0.022, 0.006)])
        frame.append(mp)
        for tag, zz in (("rear", bz0 + 0.022), ("front", bz1 - 0.022)):      # plug welds through the plate into the rail
            frame.append(S.cyl("lower_link_bracket_plug_weld", (RX, 0.3495, zz), (RX, 0.3425, zz), 0.0062, seg=20, r2=0.0045))
        outline = hull([(LFP[2] - 0.055, 0.347), (LFP[2] + 0.055, 0.347)] + circ(LFP[2], LFP[1], 0.022))
        for i, x0 in enumerate((LFP[0] - 0.021 - 0.008, LFP[0] + 0.021)):
            frame.append(S.plate("lower_link_frame_clevis_plate", "x", x0, 0.008, outline, holes=[(LFP[2], LFP[1], hole_r(0.012))]))
            xb = x0 if i == 0 else x0 + 0.008
            frame.append(S.bead("weld_lower_link_clevis", [(xb, 0.344, LFP[2] - 0.052), (xb, 0.344, LFP[2] + 0.052)], 0.003))
        frame.append(S.box("lower_link_clevis_front_strap", (LFP[0], 0.325, LFP[2] + 0.0455), (0.058, 0.042, 0.005), bev=0.001))
        # upper gussets: top plate -> rail inner face (above the plate, fore and aft)
        # (the rear one stays below the hourglass brace, which lands on the rail face right above it)
        for z0, gy in ((bz0 + 0.004, 0.376), (bz1 - 0.009, 0.428)):
            frame.append(S.plate("lower_link_bracket_gusset", "z", z0, 0.005,
                                 [(RIN + 0.002, 0.349), (RIN + 0.002, gy), (bx0 + 0.004, 0.349)], bev=0.001))
            for zb in (z0, z0 + 0.005):
                frame.append(S.bead("weld_lower_link_gusset", [(RIN, 0.354, zb), (RIN, gy - 0.004, zb)], 0.0022))
        # lower gussets: outer clevis plate -> underside of the top plate below the rail (clear of the pivot bolt)
        for z0 in (LFP[2] + 0.043, LFP[2] - 0.055):
            frame.append(S.plate("lower_link_bracket_brace", "z", z0, 0.005,
                                 [(LFP[0] + 0.027, 0.3455), (ROUT - 0.010, 0.3455), (LFP[0] + 0.027, 0.296)], bev=0.001))
        # welds: plate to the rail's inner/bottom edge and along the outer edge
        frame.append(S.bead("weld_lower_link_bracket", [(RIN - 0.001, 0.351, bz0 + 0.010), (RIN - 0.001, 0.351, bz1 - 0.010)], 0.003))
        frame.append(S.bead("weld_lower_link_bracket", [(ROUT - 0.005, 0.348, bz0 + 0.004), (ROUT - 0.005, 0.348, bz1 - 0.004)], 0.0026))

        # ---- ARB end link tab (under the kicked-up rail) --------------------------------------
        frame.append(S.plate("arb_link_tab", "x", ARB[0] - 0.0025, 0.005,
                             hull([(ARB[2] - 0.026, 0.536), (ARB[2] + 0.026, 0.536)] + circ(ARB[2], ARB[1], 0.014)),
                             holes=[(ARB[2], ARB[1], hole_r(0.008))], bev=0.001))
        for xb in (ARB[0] - 0.0025, ARB[0] + 0.0025):
            frame.append(S.bead("weld_arb_tab", [(xb, 0.530, ARB[2] - 0.024), (xb, 0.530, ARB[2] + 0.016)], 0.0022))

        # ---- rear brake hose tab (rail inner face) --------------------------------------------
        frame.append(S.plate("rear_brake_hose_tab", "z", -1.1225, 0.005,
                             hull([(0.376, 0.533), (0.376, 0.567)] + circ(0.350, 0.550, 0.015)), holes=[(0.350, 0.550, 0.005)], bev=0.001))
        for zb in (-1.1225, -1.1175):
            frame.append(S.bead("weld_rear_hose_tab", [(0.370, 0.534, zb), (0.370, 0.566, zb)], 0.0022))

        # ---- exhaust hanger tab (rail inner face |x| 0.49; spans |x| 0.420 .. 0.495) ------------
        frame.append(S.plate("exhaust_hanger_tab", "z", -0.3525, 0.005,
                             hull([(0.495, 0.343), (0.495, 0.389)] + circ(0.440, 0.365, 0.020)), holes=[(0.440, 0.365, 0.005)], bev=0.001))
        for zb in (-0.3525, -0.3475):
            frame.append(S.bead("weld_exhaust_tab", [(RIN, 0.346, zb), (RIN, 0.387, zb)], 0.0022))

    # ---- track bar frame clevis PF (right only), hangs under the kicked-up rail ---------------
    outline = hull([(0.372, 0.537), (0.431, 0.537)] + circ(PF[0], PF[1], 0.022))
    for z0 in (PF[2] + 0.020, PF[2] - 0.020 - 0.007):
        frame.append(C.plate("track_bar_frame_clevis_plate", "z", z0, 0.007, outline, holes=[(PF[0], PF[1], hole_r(0.012))]))
        for zb in (z0, z0 + 0.007):
            if abs(zb - PF[2]) > 0.024:
                frame.append(C.bead("weld_track_bar_clevis", [(0.373, 0.530, zb), (0.429, 0.530, zb)], 0.003))
    frame.append(C.box("track_bar_clevis_web", (0.4275, 0.503, PF[2]), (0.006, 0.056, 0.050), bev=0.001))

    # ---- steering shaft bearing post (right only): pad front face z = 0.995 ------------------
    frame.append(C.box("steering_bearing_post", (0.366, 0.556, 0.9825), (0.030, 0.222, 0.025), bev=0.003, seg=2))
    frame.append(C.plate("steering_bearing_pad", "z", 0.987, 0.008,
                         hull(circ(0.262, 0.648, 0.009) + circ(0.262, 0.592, 0.009) + [(0.353, 0.657), (0.353, 0.500)]),
                         holes=[(0.300, 0.620, 0.016), (0.266, 0.620, hole_r(0.008)), (0.334, 0.620, hole_r(0.008))]))
    frame.append(C.bead_rect("weld_steering_post", "y", 0.450, 0.351, 0.381, 0.970, 0.995, r=0.0028))
    frame.append(C.bead("weld_steering_pad", [(0.351, 0.505, 0.987), (0.351, 0.655, 0.987)], 0.0025))
    frame.append(C.plate("steering_post_gusset", "z", 0.9795, 0.006, [(0.379, 0.448), (0.392, 0.448), (0.379, 0.540)], bev=0.001))

    # ====================================================================== HOURGLASS + DRIVESHAFT LOOP
    NODE = (0.145, 0.400, -0.250)
    LOOP_BX = 0.110     # loop bolt line; the ears stop at |x| 0.1215, short of the brace tubes (inboard surface 0.1235)
    for S in SIDES:
        for tag, end in (("front", (RIN + 0.010, 0.400, 0.500)), ("rear", (RIN + 0.010, 0.400, -0.620))):
            d = unit(sub(end, NODE))
            frame.append(S.cyl(f"hourglass_brace_{tag}", sub(NODE, mul(d, 0.008)), end, 0.020))
            frame.append(S.bead_tube("weld_hourglass", NODE, end, 0.020, ("planes", (MID_IN, KIN))))
            # flat gusset at the rail
            sz = 1 if tag == "front" else -1
            frame.append(S.plate("hourglass_rail_gusset", "y", 0.397, 0.006,
                                 [(RIN + 0.002, end[2] - sz * 0.085), (RIN + 0.002, end[2] - sz * 0.015), (RIN - 0.035, end[2] - sz * 0.090)], bev=0.001))
        # node mitre weld (seam between the two braces, outboard side only: keeps the bolt seats clean)
        frame.append(S.bead("weld_hourglass_node", [(0.145 + 0.0205 * math.cos(a), 0.400 + 0.0205 * math.sin(a), -0.250)
                                                     for a in [math.radians(-70 + 10 * j) for j in range(15)]], 0.003))
        # loop mount tab on the node (front half of the bolted joint)
        frame.append(S.plate("driveshaft_loop_frame_tab", "z", -0.250, 0.006,
                             hull(circ(0.104, 0.4265, 0.006) + circ(0.104, 0.3785, 0.006) + [(0.152, 0.4325), (0.152, 0.3725)]),
                             holes=[(LOOP_BX, 0.4025 + 0.0165, hole_r(0.008)), (LOOP_BX, 0.4025 - 0.0165, hole_r(0.008))], bev=0.001))
    # the loop itself: bolt-in ring with two ears
    prof = [(0.085 + 0.012 * math.cos(2 * math.pi * i / 20), 0.012 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    ring = k.smooth(k.lathe(uniq("_loop_ring"), prof, LOOP_C, (0, 0, 1), STEEL, seg=72))
    loop_parts = [ring]
    for S in SIDES:
        loop_parts.append(S.plate("driveshaft_loop_ear", "z", -0.256, 0.006,
                                  hull([(0.088, 0.4325), (0.088, 0.3725)] + circ(0.1155, 0.4265, 0.006) + circ(0.1155, 0.3785, 0.006)),
                                  holes=[(LOOP_BX, 0.4025 + 0.0165, hole_r(0.008)), (LOOP_BX, 0.4025 - 0.0165, hole_r(0.008))],
                                  bev=0.001, material=STEEL))
    k.join("driveshaft_loop", loop_parts)
    for S in SIDES:
        for tag, dy in (("upper", 0.0165), ("lower", -0.0165)):
            k.fasten(f"driveshaft_loop_{tag}{S.suf}", (S.sx * LOOP_BX, 0.4025 + dy, -0.256), (0, 0, 1), 0.008, 0.012)

    # ================================================================================== FUEL CELL CRADLE
    for zb in BEAM_Z:
        cbeam = C.box("fuel_cradle_beam", (0, CRADLE_Y - 0.015, zb), (0.75, 0.030, 0.030), bev=0.003, seg=2)
        if zb == BEAM_Z[0]:     # surge tank foot pad (right only), flush with the beam top y = 0.575
            k.boolean(cbeam, k.lathe(uniq("_surge_pad"), [(0.0, 0.0), (0.040, 0.0), (0.040, 0.006), (0.0, 0.006)],
                                     (0.325, CRADLE_Y, zb), (0, -1, 0), FB, seg=48), "UNION")
            k.bevel(cbeam, 0.0008, 2, angle=50)
        frame.append(cbeam)
        fwd = 1 if zb == BEAM_Z[0] else -1          # pads point away from the cell
        zp = -1.540 if fwd == 1 else -1.960
        for S in SIDES:
            frame.append(S.bead_rect("weld_cradle_beam", "x", 0.37, zb - 0.015, zb + 0.015, CRADLE_Y - 0.030, CRADLE_Y, r=0.0028))
            # side stop: saddle plate straddling the beam, inner face |x| = 0.262
            frame.append(S.plate("fuel_cell_side_stop", "x", 0.262, 0.004,
                                 hull([(zb - 0.034, 0.537), (zb + 0.034, 0.537)] + circ(zb - 0.022, 0.653, 0.012) + circ(zb + 0.022, 0.653, 0.012)),
                                 holes=[(zb, 0.625, 0.010)], bev=0.0008))
            frame.append(S.plate("fuel_cell_side_stop_gusset", "z", zb - 0.002, 0.004,
                                 [(0.265, 0.574), (0.287, 0.574), (0.265, 0.622)], bev=0.0008))
            frame.append(S.bead("weld_side_stop", [(0.266, CRADLE_Y, zb - 0.015), (0.266, CRADLE_Y, zb + 0.015)], 0.0022))
            # strap pad: cantilevered plate with a weld nut underneath, top face y = 0.575
            pad = S.plate("fuel_strap_pad", "y", CRADLE_Y - 0.006, 0.006,
                          hull([(0.100, zb + fwd * 0.0149), (0.140, zb + fwd * 0.0149)] + circ(0.120, zp, 0.020)), bev=0.001)
            nut = k.lathe(S.nm("_strap_weld_nut"), [(0.0, 0.0), (0.0075, 0.0), (0.0075, 0.007), (0.0, 0.007)],
                          (S.sx * 0.120, CRADLE_Y - 0.0135, zp), (0, 1, 0), FB, seg=6)
            padn = k.join(S.nm("fuel_strap_pad_assy"), [pad, nut])
            S.drill(padn, (0.120, CRADLE_Y - 0.020, zp), (0.120, CRADLE_Y + 0.005, zp), hole_r(0.008))
            frame.append(padn)
            for dx in (-0.016, 0.012):
                frame.append(S.plate("fuel_strap_pad_gusset", "x", 0.120 + dx, 0.004,
                                     [(zb + fwd * 0.014, CRADLE_Y - 0.005), (zb + fwd * 0.014, CRADLE_Y - 0.028), (zp + fwd * 0.004, CRADLE_Y - 0.005)], bev=0.0008))
    for S in SIDES:   # runners tying the two beams together under the cell
        frame.append(S.box("fuel_cradle_runner", (0.120, CRADLE_Y - 0.0155, -1.750), (0.030, 0.025, 0.280), bev=0.003))
        for zb, sgn in ((BEAM_Z[0], -1), (BEAM_Z[1], 1)):
            frame.append(S.bead_rect("weld_cradle_runner", "z", zb + sgn * 0.015, 0.105, 0.135, CRADLE_Y - 0.028, CRADLE_Y - 0.003, r=0.0025))
    # ==================================================================================== PARACHUTE MOUNT
    # a PAIR of bracket plates 80 mm apart (76 x 80 mm, radiused), gusseted to the crossmember top and bottom,
    # cross pin in a spacer sleeve, release-cable tab on the top bridge
    PZ, PY, PX, PT = -2.100, 0.580, 0.037, 0.006
    for S in SIDES:
        frame.append(S.plate("parachute_mount_plate", "x", PX, PT,
                             hull([(-2.046, 0.540), (-2.046, 0.620)] + circ(-2.104, 0.602, 0.018) + circ(-2.104, 0.558, 0.018)),
                             holes=[(PZ, PY, hole_r(0.012)), (-2.070, 0.580, 0.010)]))
        frame.append(S.bead("weld_parachute_plate", [(PX + PT, 0.543, -2.050), (PX + PT, 0.617, -2.050)], 0.0028))
        for y0 in (0.609, 0.546):     # splayed gussets at the top and bottom edges, clear of the pin hardware
            frame.append(S.plate("parachute_mount_gusset", "y", y0, 0.005,
                                 [(PX + PT - 0.001, -2.048), (PX + PT - 0.001, -2.100), (PX + 0.056, -2.048)], bev=0.001))
            frame.append(S.bead("weld_parachute_gusset", [(PX + PT + 0.002, y0 + 0.0025, -2.050), (PX + 0.052, y0 + 0.0025, -2.050)], 0.0022))
    frame.append(C.box("parachute_mount_bridge", (0, 0.6155, -2.068), (2 * PX + 0.002, 0.005, 0.040), bev=0.001))
    frame.append(C.box("parachute_mount_bridge_lower", (0, 0.5445, -2.068), (2 * PX + 0.002, 0.005, 0.040), bev=0.001))
    frame.append(C.plate("parachute_release_cable_tab", "x", -0.002, 0.004,
                         hull([(-2.054, 0.617), (-2.082, 0.617)] + circ(-2.068, 0.636, 0.008)), holes=[(-2.068, 0.636, 0.0035)], bev=0.0008))
    k.smooth(k.lathe("parachute_pin_sleeve", [(hole_r(0.012), -PX), (0.0105, -PX), (0.0105, PX), (hole_r(0.012), PX)],
                     (0, PY, PZ), (1, 0, 0), STEEL, seg=32))
    k.fasten("parachute_pin", (PX + PT, PY, PZ), (-1, 0, 0), 0.012, 2 * (PX + PT))

    # ========================================================================================= BODY MOUNTS
    def body_mount(S, tag, zc):
        xo, yt = rail_out(zc), rail_top(zc) - 0.004
        yb = yt - 0.006
        xc = xo + 0.045
        frame.append(S.plate(f"body_mount_bracket_{tag}", "y", yb, 0.006,
                             hull([(xo - 0.006, zc - 0.036), (xo - 0.006, zc + 0.036)] + circ(xc, zc, 0.025)),
                             holes=[(xc, zc, hole_r(0.010))]))
        for dz in (-0.028, 0.024):
            frame.append(S.plate(f"body_mount_gusset_{tag}", "z", zc + dz, 0.004,
                                 [(xo - 0.003, yb + 0.001), (xo + 0.028, yb + 0.001), (xo - 0.003, yb - 0.042)], bev=0.0008))
        frame.append(S.bead(f"weld_body_mount_{tag}", [(xo, yt, zc - 0.034), (xo, yt, zc + 0.034)], 0.0028))
        o = (S.sx * xc, 0.0, zc)
        hr = hole_r(0.010)
        k.smooth(k.lathe(f"body_mount_isolator_upper_{tag}{S.suf}",
                         [(hr, yt), (0.019, yt), (0.021, yt + 0.003), (0.021, yt + 0.007), (0.0185, yt + 0.009),
                          (0.021, yt + 0.011), (0.021, yt + 0.014), (0.019, yt + 0.016), (hr, yt + 0.016)], o, (0, 1, 0), RUB, seg=40))
        k.smooth(k.lathe(f"body_mount_cup_upper_{tag}{S.suf}",
                         [(hr, yt + 0.016), (0.023, yt + 0.016), (0.0235, yt + 0.0175), (0.023, yt + 0.019), (hr, yt + 0.019)], o, (0, 1, 0), STEEL, seg=40))
        k.smooth(k.lathe(f"body_mount_isolator_lower_{tag}{S.suf}",
                         [(hr, yb), (0.018, yb), (0.019, yb - 0.003), (0.019, yb - 0.009), (0.0165, yb - 0.012), (hr, yb - 0.012)], o, (0, 1, 0), RUB, seg=40))
        k.smooth(k.lathe(f"body_mount_cup_lower_{tag}{S.suf}",
                         [(hr, yb - 0.012), (0.020, yb - 0.012), (0.020, yb - 0.015), (hr, yb - 0.015)], o, (0, 1, 0), STEEL, seg=40))
        k.fasten(f"body_mount_{tag}{S.suf}", (S.sx * xc, yt + 0.019, zc), (0, -1, 0), 0.010, 0.019 + 0.006 + 0.015)

    for S in SIDES:
        body_mount(S, "front", 1.800)
        body_mount(S, "cab_front", 0.250)
        body_mount(S, "cab_rear", -0.300)
        body_mount(S, "bed", -1.750)

    # ==================================================================================== REAR BUMP STOPS
    for S in SIDES:
        o = (S.sx * 0.400, 0.0, -1.222)     # 22 mm behind the axle line: the rear brake hose crosses under the rail at z -1.181
        k.smooth(k.lathe(f"rear_bump_stop_plate{S.suf}", [(0.0, 0.530), (0.025, 0.530), (0.025, 0.526), (0.0, 0.526)], o, (0, 1, 0), STEEL, seg=40))
        k.smooth(k.lathe(f"rear_bump_stop{S.suf}",
                         [(0.0, 0.5265), (0.022, 0.5265), (0.022, 0.516), (0.019, 0.512), (0.021, 0.505), (0.017, 0.498),
                          (0.018, 0.492), (0.012, 0.482), (0.006, 0.478), (0.0, 0.478)], o, (0, 1, 0), RUB, seg=40))

    # ======================================================================================= BACK-HALF CAGE
    r = CAGE_R
    MFX = 0.496     # main hoop foot |x| on the rail top at z -0.72
    def main_leg_x(y): return MFX + (y - 0.492) * (0.40 - MFX) / (1.02 - 0.492)
    def rear_leg_x(y): return 0.40 + (y - 0.63) * (0.38 - 0.40) / (0.95 - 0.63)

    mh_pts = [(main_leg_x(0.462), 0.462, MAIN_Z), (0.40, 1.02, MAIN_Z), (-0.40, 1.02, MAIN_Z), (-main_leg_x(0.462), 0.462, MAIN_Z)]
    mh_poly, mh_mid, mh_tan = fillet(mh_pts, 0.075, 10)
    cage.append(C.tube("main_hoop", mh_poly, r, CG))
    rh_pts = [(0.4012, 0.610, REAR_Z), (0.38, 0.95, REAR_Z), (-0.38, 0.95, REAR_Z), (-0.4012, 0.610, REAR_Z)]
    rh_poly, rh_mid, rh_tan = fillet(rh_pts, 0.065, 10)
    cage.append(C.tube("rear_hoop", rh_poly, r, CG))
    M1, M2 = mh_mid[0], rh_mid[0]          # right-hand bend midpoints
    T1, T2 = mh_tan[0], rh_tan[0]
    for S in SIDES:
        # hoop feet
        cage.append(S.bead_tube("weld_main_hoop_foot", (main_leg_x(0.60), 0.60, MAIN_Z), (main_leg_x(0.462), 0.462, MAIN_Z), r,
                                ("plane", add(KTOP[0], mul(kick_n, 0.005)), kick_n), CG))
        fz0, fz1 = MAIN_Z - 0.046, MAIN_Z + 0.050
        def ftx(z): return RX - 0.12 * (-0.638 - z) / 0.35          # centre of the rail top face on the kick-up
        fcorn = [(ftx(fz0) - 0.027, fz0), (ftx(fz0) + 0.027, fz0), (ftx(fz1) + 0.027, fz1), (ftx(fz1) - 0.027, fz1)]
        cage.append(prism(S.nm("main_hoop_foot_plate"), [S.P((x, ktop_y(x, z) - 0.001, z)) for x, z in fcorn],
                          S.P(mul(kick_n, 0.006)), CG))
        k.bevel(cage[-1], 0.0015, 2)
        cage.append(S.bead("weld_main_hoop_plate", [(x, ktop_y(x, z) + 0.001, z) for x, z in fcorn], 0.0028, CG, closed=True))
        # gusset between the forward brace and the hoop leg, in the plane of the two tubes
        fb0 = (main_leg_x(0.900), 0.900, MAIN_Z)
        fb1 = (RX, 0.430, -0.050)
        leg_dir = unit(sub(mh_pts[1], mh_pts[0]))
        fb_d = unit(sub(fb1, fb0))
        g_a, g_b, g_c = add(fb0, mul(leg_dir, 0.005)), add(fb0, mul(fb_d, 0.150)), add(fb0, mul(leg_dir, -0.090))
        g_n = unit(cross(sub(g_b, g_a), sub(g_c, g_a)))
        fbg = prism(S.nm("forward_brace_gusset"), [S.P(sub(q, mul(g_n, 0.002))) for q in (g_a, g_b, g_c)], S.P(mul(g_n, 0.004)), CG)
        g_h = add(fb0, mul(unit(sub(fb_d, leg_dir)), 0.074))         # on the bisector, clear of both tubes
        k.boolean(fbg, k.cyl(uniq("_cut"), S.P(sub(g_h, mul(g_n, 0.01))), S.P(add(g_h, mul(g_n, 0.01))), 0.009, CG, seg=32))
        k.bevel(fbg, 0.0008, 2)
        cage.append(fbg)
        # gusset between the rear stay and the rear hoop leg
        # (moved to the TOP/inboard side of the joint, in the plane of the top bar and the stay: the remote
        #  reservoir of the rear suspension stands directly under the stay behind the hoop leg, so the volume
        #  |x| 0.36-0.43, y 0.70-0.90, z -1.50..-1.44 carries no frame plate)
        sg_d = unit(sub((0.400, 0.615, -2.000), M2))
        sg_a, sg_c = (M2[0] - 0.125, rh_pts[1][1], REAR_Z), add(M2, mul(sg_d, 0.070))
        sg_n = unit(cross(sub(sg_a, M2), sub(sg_c, M2)))
        cage.append(prism(S.nm("rear_stay_gusset"), [S.P(sub(q, mul(sg_n, 0.002))) for q in (sg_a, M2, sg_c)],
                          S.P(mul(sg_n, 0.004)), CG))
        k.bevel(cage[-1], 0.0008, 2)
        cage.append(S.box("rear_hoop_foot_plate", (0.400, 0.6325, REAR_Z), (0.056, 0.005, 0.084), CG, bev=0.0015))
        cage.append(S.bead_tube("weld_rear_hoop_foot", (rear_leg_x(0.75), 0.75, REAR_Z), (0.4012, 0.61, REAR_Z), r,
                                ("plane", (0.40, 0.635, REAR_Z), (0, 1, 0)), CG))
        cage.append(S.bead_rect("weld_rear_hoop_plate", "y", 0.631, 0.372, 0.428, REAR_Z - 0.042, REAR_Z + 0.042, CG, r=0.0025))
        # top bars joining the hoops
        cage.append(S.cyl("cage_top_bar", M1, M2, r, CG))
        cage.append(S.bead_tube("weld_top_bar", M2, M1, r, ("cyl", M1, T1, r), CG))
        cage.append(S.bead_tube("weld_top_bar", M1, M2, r, ("cyl", M2, T2, r), CG))
        # rear stays down to the rail ends
        stay_end = (0.400, 0.615, -2.000)
        cage.append(S.cyl("cage_rear_stay", M2, stay_end, r, CG))
        cage.append(S.bead_tube("weld_rear_stay", stay_end, M2, r, ("cyl", M2, T2, r), CG))
        cage.append(S.box("rear_stay_foot_plate", (0.400, 0.6325, -2.000), (0.056, 0.005, 0.090), CG, bev=0.0015))
        cage.append(S.bead_tube("weld_rear_stay_foot", M2, stay_end, r, ("plane", (0.40, 0.635, -2.0), (0, 1, 0)), CG))
        # forward braces to the rails at z -0.05
        cage.append(S.cyl("cage_forward_brace", fb0, fb1, r, CG))
        cage.append(S.bead_tube("weld_forward_brace", fb1, fb0, r, ("cyl", fb0, leg_dir, r), CG))
        cage.append(S.box("forward_brace_foot_plate", (RX, 0.4525, -0.063), (0.056, 0.005, 0.120), CG, bev=0.0015))
        cage.append(S.bead_tube("weld_forward_brace_foot", fb0, fb1, r, ("plane", (RX, 0.455, -0.05), (0, 1, 0)), CG))
        cage.append(S.bead_rect("weld_forward_brace_plate", "y", 0.451, RX - 0.028, RX + 0.028, -0.123, -0.003, CG, r=0.0025))
        # side diagonals: main hoop leg (high) -> rear hoop leg (low)
        sd0 = (main_leg_x(0.945), 0.945, MAIN_Z)
        sd1 = (rear_leg_x(0.675), 0.675, REAR_Z)
        rleg_dir = unit(sub(rh_pts[1], rh_pts[0]))
        cage.append(S.cyl("cage_side_diagonal", sd0, sd1, 0.019, CG))
        cage.append(S.bead_tube("weld_side_diagonal", sd1, sd0, 0.019, ("cyl", sd0, leg_dir, r), CG))
        cage.append(S.bead_tube("weld_side_diagonal", sd0, sd1, 0.019, ("cyl", sd1, rleg_dir, r), CG))
        # roof X
        x0, x1 = (0.300, 1.020, MAIN_Z), (-0.280, 0.950, REAR_Z)
        cage.append(S.cyl("cage_roof_diagonal", x0, x1, 0.016, CG))
        cage.append(S.bead_tube("weld_roof_diagonal", x1, x0, 0.016, ("cyl", x0, (1, 0, 0), r), CG, r=0.0028, n=28))
        cage.append(S.bead_tube("weld_roof_diagonal", x0, x1, 0.016, ("cyl", x1, (1, 0, 0), r), CG, r=0.0028, n=28))
        # hoop corner gussets with lightening holes
        # (the rear one runs only 0.085 down the leg, to y 0.865: the reservoir clamps of the rear suspension
        #  grip the bare leg between y 0.73 and 0.86)
        for tag, zc, cnr, mid, legx, run, fr, hr_ in (("main", MAIN_Z, mh_pts[1], M1, main_leg_x, 0.150, 0.38, 0.013),
                                                      ("rear", REAR_Z, rh_pts[1], M2, rear_leg_x, 0.085, 0.27, 0.006)):
            yl = cnr[1] - run
            tri = [(legx(yl), yl), (cnr[0] - 0.150, cnr[1]), (mid[0], mid[1])]
            inc = ((tri[0][0] + tri[1][0]) / 2 * (1 - fr) + mid[0] * fr, (tri[0][1] + tri[1][1]) / 2 * (1 - fr) + mid[1] * fr)
            cage.append(S.plate(f"{tag}_hoop_corner_gusset", "z", zc - 0.002, 0.004, tri, holes=[(inc[0], inc[1], hr_)], bev=0.0008, material=CG))
        # rear coilover outrigger (ST): two tubes into a boxed clevis
        E = (0.505, 0.914, STP[2])
        o0 = (rear_leg_x(0.875), 0.875, REAR_Z)
        tb = lerp(M1, M2, (STP[2] - M1[2]) / (M2[2] - M1[2]))
        cage.append(S.cyl("rear_shock_outrigger_tube", o0, add(E, mul(unit(sub(E, o0)), 0.012)), 0.019, CG))
        cage.append(S.cyl("rear_shock_outrigger_strut", tb, add(E, mul(unit(sub(E, tb)), 0.010)), 0.016, CG))
        cage.append(S.bead_tube("weld_shock_outrigger", E, o0, 0.019, ("cyl", o0, rleg_dir, r), CG))
        cage.append(S.bead_tube("weld_shock_outrigger", E, tb, 0.016, ("cyl", tb, unit(sub(M2, M1)), r), CG, r=0.0028, n=28))
        cage.append(S.box("rear_shock_mount_top_plate", (STP[0], 0.898, STP[2]), (0.054, 0.006, 0.076), CG, bev=0.0012))
        outline = hull([(STP[2] - 0.038, 0.901), (STP[2] + 0.038, 0.901), (STP[2] - 0.038, 0.889), (STP[2] + 0.038, 0.889)] + circ(STP[2], STP[1], 0.022))
        for x0p in (STP[0] - 0.020 - 0.007, STP[0] + 0.020):
            cage.append(S.plate("rear_shock_mount_tab", "x", x0p, 0.007, outline, holes=[(STP[2], STP[1], hole_r(0.012))], material=CG))
        cage.append(S.box("rear_shock_mount_back_plate", (STP[0], 0.893, STP[2] - 0.0355), (0.054, 0.016, 0.005), CG, bev=0.001))
    # cross bars
    xh = main_leg_x(0.800)
    cage.append(C.cyl("main_hoop_harness_bar", (-xh, 0.800, MAIN_Z), (xh, 0.800, MAIN_Z), 0.019, CG))
    xr = rear_leg_x(0.705)
    cage.append(C.cyl("rear_hoop_cross_bar", (-xr, 0.705, REAR_Z), (xr, 0.705, REAR_Z), 0.019, CG))
    for S in SIDES:
        cage.append(S.bead_tube("weld_harness_bar", (0.0, 0.80, MAIN_Z), (xh, 0.80, MAIN_Z), 0.019,
                                ("cyl", (xh, 0.80, MAIN_Z), unit(sub(mh_pts[1], mh_pts[0])), r), CG))
        cage.append(S.bead_tube("weld_rear_cross_bar", (0.0, 0.705, REAR_Z), (xr, 0.705, REAR_Z), 0.019,
                                ("cyl", (xr, 0.705, REAR_Z), unit(sub(rh_pts[1], rh_pts[0])), r), CG))

    # ============================================================================================== JOIN
    crop = os.environ.get("FRAME_CROP")        # debug only: "x0,x1,y0,y1,z0,z1" clips the model for close-up renders
    if crop:
        import bmesh
        from mathutils import Vector
        c = [float(v) for v in crop.split(",")]
        planes = [((c[0], 0, 0), (-1, 0, 0)), ((c[1], 0, 0), (1, 0, 0)), ((0, c[2], 0), (0, -1, 0)),
                  ((0, c[3], 0), (0, 1, 0)), ((0, 0, c[4]), (0, 0, -1)), ((0, 0, c[5]), (0, 0, 1))]
        for ob in list(k.objects()):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            for co, no in planes:
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=k.V(*co),
                                       plane_no=k.V(*no), clear_outer=True)
            bm.to_mesh(ob.data)
            bm.free()
        return
    if not SPLIT:
        k.join("chassis_frame_weldment", frame)
        k.join("back_half_cage_weldment", cage)
