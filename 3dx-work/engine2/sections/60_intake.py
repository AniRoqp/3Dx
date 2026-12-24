"""Section 60_intake — charge air, plenum, intake runners, blow-off valve, fuel rail, reference lines.

Engine coordinates (x right, y up, z front). Everything is built to PARTS.md:
plenum axis (0.300, 0.628) along z, head intake ports on x = 0.160 at y = 0.598, compressor outlet faces E1..E4.
"""
import math

# ----------------------------------------------------------------------------- numbers (PARTS.md)
CYL_Z = (0.20, 0.07, -0.06, -0.19)
PL_X, PL_Y, PL_R = 0.300, 0.628, 0.042          # plenum axis and radius
PL_Z0, PL_Z1 = -0.215, 0.315                    # straight part
DOME = 0.025                                    # dome depth (to -0.240 / 0.340)
HEAD_X, PORT_Y, PORT_R = 0.160, 0.598, 0.016    # intake port face
FL_T = 0.010                                    # runner flange thickness (x 0.160 .. 0.170)
FL_Y0, FL_Y1 = 0.577, 0.619
E1 = (-0.230, 0.554, 0.300)
E2 = (-0.244, 0.603, 0.028)
E3 = (-0.243, 0.587, -0.180)
E4 = (-0.182, 0.687, -0.075)
R_E1, R_E2, R_E3, R_E4 = 0.030, 0.0225, 0.027, 0.015   # 0.30 s
HEAD_FRONT_Z, HEAD_REAR_Z, HEAD_SIDE_X = 0.250, -0.270, -0.160

R_FRONT = 0.023            # E1 cross pipe
FRONT_Y, FRONT_Z = 0.648, 0.320
R_LOW = 0.016              # E2 run under T4
LOW_X, LOW_Y = -0.164, 0.640
R_TRUNK = 0.021
TRUNK_X, TRUNK_Y = -0.172, 0.722
REAR_Y, REAR_Z = 0.628, -0.303
R_E3P = 0.0145
R_E4P = 0.0125
RAIL_X, RAIL_Y, RAIL_R = 0.200, 0.656, 0.008
BOV_Z = -0.030


# ----------------------------------------------------------------------------- vector helpers
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _len(a): return math.sqrt(_dot(a, a))
def _unit(a):
    n = _len(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def _perp(axis, hint):
    a = _unit(axis)
    u = _sub(hint, _mul(a, _dot(hint, a)))
    if _len(u) < 1e-6:
        u = _sub((0.3, 1, 0.2), _mul(a, _dot((0.3, 1, 0.2), a)))
    return _unit(u)


def _route(pts, R=0.03, step=math.radians(6), cut=math.radians(30)):
    """Polyline with filleted (mandrel-bend) corners. pts: (x,y,z) or (x,y,z,R).
    Returns dense points and weld stations [(point, tangent)] at each pie-cut of every bend."""
    P = [tuple(p[:3]) for p in pts]
    Rs = [(p[3] if len(p) > 3 else R) for p in pts]
    out, st = [P[0]], []
    n_c = len(P)
    for i in range(1, n_c - 1):
        p0, p1, p2 = P[i - 1], P[i], P[i + 1]
        d1, d2 = _unit(_sub(p1, p0)), _unit(_sub(p2, p1))
        c = max(-1.0, min(1.0, _dot(d1, d2)))
        th = math.acos(c)
        if th < 2e-3:
            out.append(p1)
            continue
        Rr = Rs[i]
        t = Rr * math.tan(th / 2)
        l0 = _len(_sub(p1, p0)) * (0.97 if i == 1 else 0.49)
        l1 = _len(_sub(p2, p1)) * (0.97 if i == n_c - 2 else 0.49)
        lim = min(l0, l1)
        if t > lim:
            t = lim
            Rr = t / math.tan(th / 2)
        nrm = _unit(_sub(d2, _mul(d1, c)))
        s = _sub(p1, _mul(d1, t))
        cen = _add(s, _mul(nrm, Rr))
        m = max(2, int(math.ceil(th / step)))
        for j in range(m + 1):
            f = th * j / m
            out.append(_add(cen, _add(_mul(nrm, -Rr * math.cos(f)), _mul(d1, Rr * math.sin(f)))))
        nc = max(1, int(round(th / cut)))
        for j in range(nc + 1):
            f = th * j / nc
            pt = _add(cen, _add(_mul(nrm, -Rr * math.cos(f)), _mul(d1, Rr * math.sin(f))))
            st.append((pt, _unit(_add(_mul(d1, math.cos(f)), _mul(nrm, math.sin(f))))))
    out.append(P[-1])
    clean = [out[0]]
    for p in out[1:]:
        if _len(_sub(p, clean[-1])) > 2e-5:
            clean.append(p)
    return clean, st


def build(k):
    ti = k.mat("brushed_titanium", 0xA59D8F, 0.35, 0.85)
    steel = k.mat("brushed_steel", 0x8D9096, 0.4, 0.9)
    purple = k.mat("anodized_purple", 0x8A3FD1, 0.35, 0.6)
    blue = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6)
    gold = k.mat("anodized_gold", 0xC9A227, 0.35, 0.8)
    rubber = k.mat("rubber_black", 0x151515, 0.8, 0.0)
    braid = k.mat("braid_line", 0x8F949A, 0.5, 0.7)
    tint = k.mat("brushed_heat_tint", 0x5B4BD6, 0.3, 0.9)
    straw = k.mat("brushed_tint_straw", 0xB8935A, 0.32, 0.9)
    tblue = k.mat("brushed_tint_blue", 0x2468D8, 0.3, 0.9)
    tpurp = k.mat("brushed_tint_purple", 0x7A3FB0, 0.3, 0.9)
    tbronze = k.mat("brushed_tint_bronze", 0x9A6A48, 0.32, 0.9)
    cast = k.mat("cast_alu_silver", 0xC9CCD1, 0.4, 0.85)
    beadm = k.mat("brushed_weld_bead", 0xBDB5A6, 0.5, 0.85)
    flm = k.mat("brushed_alu_flange", 0xB7B9BD, 0.38, 0.9)
    sil = k.mat("rubber_silicone_blue", 0x1B3A9E, 0.55, 0.0)
    plastic = k.mat("rubber_sensor_black", 0x1C1C1E, 0.6, 0.0)

    cnt = [0]

    def uid(p):
        cnt[0] += 1
        return f"_{p}_{cnt[0]}"

    # ------------------------------------------------------------------ small builders
    def ring(p, axis, r_in, r_out, w, material, seg=40):
        return k.lathe(uid("ring"), [(r_in, -w), (r_out, -w), (r_out, w), (r_in, w)], p, axis, material, seg)

    def weld(p, t, r, hot=True, seg=36, sc=1.0):
        """Weld bead round a pipe of radius r at p (pipe axis t) with a short graded temper zone either side:
        blue next to the bead, then purple, then straw (nested rings, each a little prouder than the last)."""
        bs = min(sc, 1.6)
        h, w = 0.0010 * bs, 0.0017 * bs
        out = [k.lathe(uid("bead"), [(r - 0.0006, -w), (r + 0.6 * h, -0.7 * w), (r + h, 0), (r + 0.6 * h, 0.7 * w),
                                     (r - 0.0006, w)], p, t, beadm, seg)]
        zones = ((0.0050, straw, 0.00018), (0.0038, tpurp, 0.00030), (0.0027, tblue, 0.00042)) if hot else \
                ((0.0036, straw, 0.00018), (0.0026, tbronze, 0.00030))
        for hw, m, pr in zones:
            out.append(ring(p, t, r - 0.0006, r + pr, hw * sc, m, seg))
        return out

    RAMP = ((straw, 0.00018), (tbronze, 0.00026), (tpurp, 0.00034), (tint, 0.00042), (tblue, 0.00050))   # cool -> hot

    def end_tint(p, d, r, n=5):
        """Graded temper colours on a pipe end (hot end at p, fading along d into the pipe)."""
        d = _unit(d)
        out = []
        for (m, pr), wdt in list(zip(RAMP, (0.0150, 0.0122, 0.0096, 0.0070, 0.0042)))[5 - n:]:
            out.append(ring(_add(p, _mul(d, 0.0005 + wdt / 2)), d, r - 0.0006, r + pr, wdt / 2, m))
        return out

    def pipe(pts, r, R=0.03, cut=math.radians(30), material=None, hot=False, seg=32):
        """Fabricated pipe: tube along a filleted route with a pie-cut weld bead at every bend station.
        r is a number or a function of the point. Returns the pieces (join them into the weldment)."""
        dense, st = _route(pts, R, cut=cut)
        rf = r if callable(r) else (lambda p: r)
        radii = [rf(p) for p in dense]
        out = [k.tube(uid("tube"), dense, radii, material or ti, seg=seg, smooth_path=False)]
        for p, t in st:
            out += weld(p, t, rf(p), hot)
        return out

    def saddle_bead(p, d, r, m, a, rm, far=False, rb=0.0013):
        """Weld bead along the intersection of a branch (point p, direction d, radius r) with a main
        cylinder (axis point m, direction a, radius rm)."""
        d, a = _unit(d), _unit(a)
        e1 = _perp(d, (0.1, 1, 0.3))
        e2 = _cross(d, e1)
        pts = []
        n = 28
        for i in range(n + 2):
            f = 2 * math.pi * i / n
            o = _add(p, _add(_mul(e1, r * math.cos(f)), _mul(e2, r * math.sin(f))))
            w = _sub(o, m)
            wp = _sub(w, _mul(a, _dot(w, a)))
            dp = _sub(d, _mul(a, _dot(d, a)))
            A, B, C = _dot(dp, dp), 2 * _dot(wp, dp), _dot(wp, wp) - rm * rm
            disc = max(0.0, B * B - 4 * A * C)
            t = (-B + (1 if far else -1) * math.sqrt(disc)) / (2 * A)
            pts.append(_add(o, _mul(d, t)))
        return k.tube(uid("saddle"), pts, rb, beadm, seg=12, smooth_path=False)

    def coupler(name, p0, axis, L, r0, r1, hump=False):
        """Silicone hose coupler (solid of revolution) starting at p0 along axis."""
        e = 0.0012
        pr = [(0, 0), (r0 - e, 0), (r0, e)]
        if abs(r0 - r1) > 1e-6:
            pr += [(r0, 0.36 * L), (r1, 0.64 * L)]
        elif hump:
            pr += [(r0, 0.36 * L), (r0 + 0.0022, 0.44 * L), (r0 + 0.0022, 0.56 * L), (r0, 0.64 * L)]
        else:
            pr += [(r0, 0.30 * L), (r0 + 0.0006, 0.32 * L), (r0 + 0.0006, 0.68 * L), (r0, 0.70 * L)]
        pr += [(r1, L - e), (r1 - e, L), (0, L)]
        return k.smooth(k.lathe(name, pr, p0, axis, sil, 48))

    def hose_clamp(name, c, axis, r, hint, width=0.0065, s=1.0):
        """Worm-drive hose clamp: band + screw housing + hex-head screw, one part. Band bites 0.4 mm into the hose."""
        a = _unit(axis)
        u = _perp(a, hint)
        t = _cross(a, u)
        bt = 0.0010 * s
        band = k.lathe(uid("band"), [(r - 0.0004, -width / 2), (r + bt, -width / 2), (r + bt, width / 2),
                                     (r - 0.0004, width / 2)], c, a, steel, 48)
        hr, hl = 0.0037 * s, 0.0066 * s
        hc = _add(c, _mul(u, r + bt + hr * 0.62))
        house = k.cyl(uid("house"), _add(hc, _mul(t, -hl)), _add(hc, _mul(t, hl)), hr, steel, seg=8)
        tail = k.cyl(uid("tail"), _add(c, _add(_mul(u, r + bt * 0.6), _mul(t, -hl * 2.1))),
                     _add(c, _add(_mul(u, r + bt * 0.6), _mul(t, hl * 1.2))), 0.0016 * s, steel, seg=8)
        shank = k.cyl(uid("shank"), _add(hc, _mul(t, hl - 0.0005)), _add(hc, _mul(t, hl + 0.0022 * s)), 0.0017 * s, steel, seg=12)
        hx = 0.0030 * s
        head = k.lathe(uid("hex"), [(0, 0), (hx, 0), (hx, 0.0030 * s), (0.8 * hx, 0.0038 * s), (0, 0.0038 * s)],
                       _add(hc, _mul(t, hl + 0.0018 * s)), t, steel, 6)
        return k.join(name, [band, house, tail, shank, head])

    def clamp_pair(name, p0, axis, L, r0, r1, hint, width=0.0065, s=1.0):
        a = _unit(axis)
        inset = width / 2 + 0.0022
        hose_clamp(name + "_a", _add(p0, _mul(a, inset)), a, r0, hint, width, s)
        hose_clamp(name + "_b", _add(p0, _mul(a, L - inset)), a, r1, hint, width, s)

    def hexfit(name, p, axis, material, hr=0.0058, hh=0.005, br=0.0030, bl=0.010):
        """Hex-bodied barb / union fitting standing on p along axis."""
        base = k.lathe(uid("hexb"), [(0, 0), (hr, 0), (hr, hh * 0.85), (hr * 0.82, hh), (0, hh)], p, axis, material, 6)
        a = _unit(axis)
        barb = k.lathe(uid("barb"), [(0, 0), (br, 0), (br, bl * 0.45), (br * 1.22, bl * 0.5), (br, bl * 0.72),
                                     (br * 1.22, bl * 0.78), (br * 0.9, bl), (0, bl)], _add(p, _mul(a, hh - 0.0003)), a, material, 20)
        return k.join(name, [base, barb])

    def banjo(name, base, n, out, material, lr=0.0032):
        """Banjo fitting on a flat boss at `base` (boss normal n): eye + hex banjo bolt + neck + crimp ferrule
        pointing along `out`. Returns the point where the line leaves the ferrule."""
        n, out = _unit(n), _unit(out)
        eye = k.lathe(uid("eye"), [(0, 0), (0.0056, 0), (0.0062, 0.0006), (0.0062, 0.0064), (0.0056, 0.007), (0, 0.007)], base, n, material, 28)
        hexb = k.lathe(uid("bhex"), [(0, 0.0068), (0.0049, 0.0068), (0.0049, 0.0100), (0.0040, 0.0108), (0, 0.0108)], base, n, steel, 6)
        c = _add(base, _mul(n, 0.0035))
        neck = k.cyl(uid("neck"), c, _add(c, _mul(out, 0.0135)), 0.0027, material, seg=16)
        fr = lr + 0.0013
        fer = k.lathe(uid("fer"), [(0, 0), (fr - 0.0005, 0), (fr, 0.0006), (fr, 0.0030), (fr - 0.0004, 0.0034), (fr - 0.0004, 0.0042),
                                   (fr, 0.0046), (fr, 0.0078), (fr - 0.0005, 0.0084), (0, 0.0084)], _add(c, _mul(out, 0.0118)), out, steel, 20)
        k.join(name, [eye, hexb, neck, fer])
        return _add(c, _mul(out, 0.0190))

    def standoff(lst, top, n, h, r=0.0046):
        """Hex stand-off welded to a weldment (appended to lst): flat top at `top`, body h back along -n."""
        n = _unit(n)
        lst.append(k.lathe(uid("stand"), [(0, -h), (r, -h), (r, -0.0006), (r - 0.0006, 0), (0, 0)], top, n, steel, 6))
        lst.append(k.lathe(uid("standweld"), [(0, -h), (r + 0.0012, -h), (r + 0.0012, -h + 0.0052), (r - 0.0004, -h + 0.0066), (0, -h + 0.0066)],
                           top, n, beadm, 16))

    def p_clip(name, L, a, n, sd, lr):
        """P-clip on a line (centre L, running along axis-aligned unit a): loop round the line, flat tab on the
        `sd` side whose underside (normal n) sits on a stand-off top, one M4 screw. Returns the stand-off top."""
        loop = k.lathe(uid("loop"), [(lr - 0.0003, -0.0045), (lr + 0.0016, -0.0045), (lr + 0.0016, 0.0045), (lr - 0.0003, 0.0045)], L, a, steel, 24)
        ro = lr + 0.0016
        s0, s1 = lr * 0.55, ro + 0.0100
        cen = _add(L, _add(_mul(sd, (s0 + s1) / 2), _mul(n, -ro + 0.001)))
        size = tuple(abs(a[i]) * 0.009 + abs(sd[i]) * (s1 - s0) + abs(n[i]) * 0.002 for i in range(3))
        tab = k.box(uid("tab"), cen, size, steel, r=0.0004)
        k.join(name, [loop, tab])
        seat = _add(L, _add(_mul(sd, ro + 0.0050), _mul(n, -ro + 0.002)))
        k.fasten(name, seat, _mul(n, -1), 0.004, 0.002, nut=False)
        return _add(seat, _mul(n, -0.002))

    def ear_clamp(name, c, axis, r):
        """Single-ear (Oetiker) clamp crimped on a small hose."""
        a = _unit(axis)
        u = _perp(a, (0.2, 1, 0.3))
        band = k.lathe(uid("eband"), [(r - 0.0003, -0.0025), (r + 0.0008, -0.0025), (r + 0.0008, 0.0025), (r - 0.0003, 0.0025)], c, a, steel, 24)
        e0 = _add(c, _mul(u, r + 0.0003))
        ear = k.cyl(uid("ear"), _add(e0, _mul(a, -0.0022)), _add(e0, _mul(a, 0.0022)), 0.0019, steel, seg=10)
        return k.join(name, [band, ear])

    # pipe support: steel bracket with a split collar round the pipe, bolted to a flat head face
    def bracket_z(name, xb, yp, zp, r, z0):
        """Pipe along x at (yp, zp); foot bolted on the head face z = z0 (front 0.250 / rear -0.270)."""
        s = 1.0 if zp > z0 else -1.0
        ro = r + 0.003
        arm_top = yp - ro + 0.0006
        arm_bot = arm_top - 0.0045
        foot = k.box(uid("foot"), (xb, arm_top - 0.011, z0 + s * 0.002), (0.024, 0.022, 0.004), steel, r=0.0006)
        yb = arm_bot - 0.0085
        zl = zp + s * 0.008
        arm = k.box(uid("arm"), (xb, (arm_top + arm_bot) / 2, (z0 + zl) / 2), (0.016, 0.0045, abs(zl - z0)), steel, r=0.0006)
        zc = (z0 + zp) / 2 - s * 0.004
        k.boolean(arm, k.cyl(uid("cut"), (xb, arm_bot - 0.01, zc), (xb, arm_top + 0.01, zc), 0.0042, steel, seg=24))
        pcs = [foot, arm]
        for sx in (-1, 1):   # stiffening flanges either side of the arm
            pcs.append(k.box(uid("web"), (xb + sx * 0.0092, arm_bot - 0.002, (z0 + s * 0.004 + zl) / 2),
                             (0.0024, 0.0095, abs(zl - z0 - s * 0.004)), steel, r=0.0005))
        pcs.append(k.lathe(uid("collar"), [(r - 0.0004, -0.006), (ro, -0.006), (ro, 0.006), (r - 0.0004, 0.006)],
                           (xb, yp, zp), (1, 0, 0), steel, 48))
        yk = yp + ro + 0.0052
        blk = k.box(uid("blk"), (xb, yk, zp), (0.012, 0.0125, 0.014), steel, r=0.0006)
        k.boolean(blk, k.box(uid("cut"), (xb, yk + 0.003, zp), (0.02, 0.0125, 0.0016), steel))
        pcs.append(blk)
        k.bevel(pcs[-2], 0.0005, 2)
        k.join(name, pcs)
        k.fasten(name + "_foot", (xb, yb, z0 + s * 0.004), (0, 0, -s), 0.006, 0.004, nut=False)
        k.fasten(name + "_pinch", (xb, yk, zp + s * 0.007), (0, 0, -s), 0.005, 0.014, nut=True)

    def bracket_x(name, zb, xp, yp, r, w=0.024):
        """Pipe along z at (xp, yp); upright bolted on the head side face x = -0.160 (above the exhaust flange)."""
        ro = r + 0.003
        x0 = HEAD_SIDE_X
        ytop = yp - math.sqrt(max(1e-9, ro * ro - (x0 - 0.002 - xp) ** 2)) + 0.002
        up = k.box(uid("up"), (x0 - 0.002, (0.588 + ytop) / 2, zb), (0.004, ytop - 0.588, w), steel, r=0.0006)
        yb = 0.603
        pcs = [up]
        if ytop - 0.62 > 0.02:
            for sz in (-1, 1):
                pcs.append(k.box(uid("web"), (x0 - 0.0055, (0.614 + ytop) / 2, zb + sz * (w / 2 - 0.0015)), (0.0045, ytop - 0.614, 0.0024),
                                 steel, r=0.0005))
        col = k.lathe(uid("collar"), [(r - 0.0004, -0.006), (ro, -0.006), (ro, 0.006), (r - 0.0004, 0.006)],
                      (xp, yp, zb), (0, 0, 1), steel, 48)
        k.bevel(col, 0.0005, 2)
        pcs.append(col)
        yk = yp + ro + 0.0052
        blk = k.box(uid("blk"), (xp, yk, zb), (0.014, 0.0125, 0.012), steel, r=0.0006)
        k.boolean(blk, k.box(uid("cut"), (xp, yk + 0.003, zb), (0.0016, 0.0125, 0.02), steel))
        pcs.append(blk)
        k.join(name, pcs)
        k.fasten(name + "_foot", (x0 - 0.004, yb, zb), (1, 0, 0), 0.006, 0.004, nut=False)
        k.fasten(name + "_pinch", (xp - 0.007, yk, zb), (1, 0, 0), 0.005, 0.014, nut=True)

    # ================================================================== 1. intake manifold weldment
    M = []                                   # pieces of the manifold weldment
    ax = (PL_X, PL_Y, 0.0)
    zax = (0, 0, 1)

    def dome_profile(z_base, sgn, n=14):
        pr = [(0, z_base - sgn * 0.0006), (PL_R, z_base - sgn * 0.0006)]
        for i in range(1, n):
            f = (math.pi / 2) * i / n
            pr.append((PL_R * math.cos(f), z_base + sgn * DOME * math.sin(f)))
        pr.append((0, z_base + sgn * DOME))
        return pr

    M.append(k.lathe(uid("plenum"), [(0, PL_Z0), (PL_R, PL_Z0), (PL_R, PL_Z1), (0, PL_Z1)], ax, zax, ti, 96))
    # welded end caps (spun titanium domes) with a proud seam bead and a short graded temper zone
    M.append(k.lathe(uid("dome"), dome_profile(PL_Z1, 1), ax, zax, ti, 96))
    M.append(k.lathe(uid("dome"), dome_profile(PL_Z0, -1), ax, zax, ti, 96))

    def dome_shell(z_base, sgn, fmax, h, m, n=8):
        outer = [((PL_R + h) * math.cos(fmax * i / n), z_base + sgn * (DOME + h) * math.sin(fmax * i / n)) for i in range(n + 1)]
        inner = [((PL_R - 0.001) * math.cos(fmax * i / n), z_base + sgn * (DOME - 0.001) * math.sin(fmax * i / n)) for i in range(n, -1, -1)]
        return k.lathe(uid("dometint"), outer + inner, ax, zax, m, 96)

    for zc, sgn in ((PL_Z1, -1), (PL_Z0, 1)):               # sgn = direction from the seam into the tube
        for (m, pr), wdt in zip(RAMP, (0.0200, 0.0160, 0.0124, 0.0092, 0.0062)):
            z0, z1 = sorted((zc, zc + sgn * wdt))
            M.append(k.lathe(uid("tintzone"), [(PL_R - 0.001, z0), (PL_R + pr, z0), (PL_R + pr, z1), (PL_R - 0.001, z1)], ax, zax, m, 96))
        for (m, pr), fm in zip(RAMP, (38, 31, 24, 18, 12)):
            M.append(dome_shell(zc, -sgn, math.radians(fm), pr, m))
        M += weld((PL_X, PL_Y, zc), zax, PL_R, hot=False, seg=96, sc=1.6)[:1]     # dome seam bead
    M += weld((PL_X, PL_Y, 0.005), zax, PL_R, hot=True, seg=96, sc=1.8)        # mid seam (two tube lengths)
    for zs in (0.165, -0.085):                              # rolled stiffening swages
        M.append(k.lathe(uid("swage"), [(PL_R - 0.001, -0.004), (PL_R + 0.0004, -0.003), (PL_R + 0.0016, 0), (PL_R + 0.0004, 0.003),
                                        (PL_R - 0.001, 0.004)], (PL_X, PL_Y, zs), zax, ti, 96))
    # welded badge plate on the outer side with raised lettering
    M.append(k.box(uid("badge"), (PL_X + PL_R + 0.0004, PL_Y, 0.085), (0.003, 0.024, 0.094), flm, r=0.0006))
    M.append(k.text(uid("badgetext"), "TURBO 4JJ1", (PL_X + PL_R + 0.0017, PL_Y - 0.005, 0.126), (0, 0, -1), (0, 1, 0), 0.010, 0.0011, ti))
    # longitudinal seam of the rolled tube, on the inboard-top side
    sa = math.radians(128)
    sx, sy = PL_X + PL_R * math.cos(sa), PL_Y + PL_R * math.sin(sa)
    M.append(k.tube(uid("seam"), [(sx, sy, PL_Z0 + 0.004), (sx, sy, 0.003)], 0.0011, beadm, seg=12, smooth_path=False))
    M.append(k.tube(uid("seam"), [(sx, sy, 0.007), (sx, sy, PL_Z1 - 0.004)], 0.0011, beadm, seg=12, smooth_path=False))

    # --- runner flange strip on the head
    fl = k.box(uid("flange"), (HEAD_X + FL_T / 2, (FL_Y0 + FL_Y1) / 2, 0.005), (FL_T, FL_Y1 - FL_Y0, 0.466), flm)
    bolt_z = (0.2292, 0.135, 0.005, -0.125, -0.2192)
    # scallops between runner and bolt: lighten the strip top and bottom between the ports
    for bz in (0.135, 0.005, -0.125):
        for yy in (FL_Y0 - 0.014, FL_Y1 + 0.014):
            k.boolean(fl, k.cyl(uid("cut"), (HEAD_X - 0.01, yy, bz), (HEAD_X + 0.03, yy, bz), 0.0215, flm, seg=40))
    k.bevel(fl, 0.0012, 2)
    M.append(fl)

    # --- four runners (tapered, bellmouth toward the plenum) with welds at both ends
    def r_run(p):
        f = min(1.0, max(0.0, (p[0] - 0.172) / 0.085))
        return 0.0176 + 0.0034 * f

    for i, zc in enumerate(CYL_Z):
        pts = [(HEAD_X + 0.004, PORT_Y, zc), (0.196, PORT_Y, zc, 0.03), (0.240, 0.616, zc, 0.03), (0.272, 0.621, zc)]
        M += pipe(pts, r_run, cut=math.radians(60), hot=False, seg=40)
        M += weld((HEAD_X + FL_T, PORT_Y, zc), (1, 0, 0), r_run((0.17, 0, 0)), hot=True, seg=48)
        M.append(saddle_bead((0.215, 0.6125, zc), (0.032, 0.005, 0), 0.0208, ax, zax, PL_R, rb=0.0015))
        # raised boss ring round each runner root on the flange
        M.append(k.lathe(uid("boss"), [(0.0, 0.0), (0.0205, 0.0), (0.0205, 0.0018), (0.0195, 0.003), (0.0, 0.003)],
                         (HEAD_X + FL_T - 0.0005, PORT_Y, zc), (1, 0, 0), flm, 48))

    # --- fuel-rail pedestals on runners 1 and 4 (flat tops, y = 0.641)
    for zc in (CYL_Z[0], CYL_Z[3]):
        M.append(k.box(uid("post"), (0.186, 0.627, zc), (0.020, 0.028, 0.014), ti, r=0.0012))

    # --- blow-off valve neck with flange (outer side) and sensor / vacuum bosses on top
    M.append(k.lathe(uid("bovneck"), [(0, 0.030), (0.0165, 0.030), (0.0165, 0.0475), (0.021, 0.0475), (0.021, 0.051), (0, 0.051)],
                     (PL_X, PL_Y, BOV_Z), (1, 0, 0), ti, 48))
    M.append(saddle_bead((PL_X + 0.02, PL_Y, BOV_Z), (1, 0, 0), 0.0165, ax, zax, PL_R, far=True, rb=0.0015))
    MAP_Z = 0.092
    M.append(k.box(uid("mappad"), (0.302, 0.671, MAP_Z), (0.038, 0.006, 0.022), ti, r=0.001))
    VAC_Z = BOV_Z
    M.append(k.cyl(uid("vacbung"), (PL_X, 0.666, VAC_Z), (PL_X, 0.676, VAC_Z), 0.0072, ti, seg=24))
    M += weld((PL_X, 0.6705, VAC_Z), (0, 1, 0), 0.0072, hot=False, seg=24)
    M.append(k.cyl(uid("drainbung"), (PL_X, 0.580, -0.100), (PL_X, 0.590, -0.100), 0.0075, ti, seg=24))
    M += weld((PL_X, 0.5852, -0.100), (0, 1, 0), 0.0075, hot=False, seg=24)
    M.append(k.cyl(uid("domebung"), (PL_X, PL_Y, 0.334), (PL_X, PL_Y, 0.3425), 0.011, ti, seg=32))
    M += weld((PL_X, PL_Y, 0.3392), zax, 0.011, hot=True, seg=32)
    REF_Z = -0.196
    M.append(k.cyl(uid("refbung"), (PL_X, 0.666, REF_Z), (PL_X, 0.676, REF_Z), 0.0072, ti, seg=24))
    M += weld((PL_X, 0.6705, REF_Z), (0, 1, 0), 0.0072, hot=False, seg=24)

    # plugged spare ports on the outer-top of the plenum (gauge / water-meth), each a welded bung
    PORTS = (("plenum_gauge_port_plug", 42.0, 0.205), ("plenum_spare_port_plug", 42.0, -0.176))
    for _, ang, pz in PORTS:
        dr = (math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0)
        pb = (PL_X, PL_Y, pz)
        M.append(k.cyl(uid("portbung"), _add(pb, _mul(dr, PL_R - 0.003)), _add(pb, _mul(dr, PL_R + 0.0065)), 0.0082, ti, seg=28))
        M += weld(_add(pb, _mul(dr, PL_R + 0.0008)), dr, 0.0082, hot=True, seg=28)

    # --- front inlet: throttle flange -> pipe -> reinforced neck welded into the plenum's inboard side
    FC0, FC1 = -0.020, 0.025                       # front coupler span in x
    TB0, TB1 = 0.052, 0.086                        # throttle body between two bolted flanges
    TB_BC, TB_FT = 0.0315, 0.005                   # bolt offset from the bore axis (ears up/down), flange thickness

    def ear_flange(x0, x1, material):
        xm, t = (x0 + x1) / 2, x1 - x0
        d = k.lathe(uid("fl"), [(0, x0), (0.0285, x0), (0.0285, x1), (0, x1)], (0, FRONT_Y, FRONT_Z), (1, 0, 0), material, 56)
        k.boolean(d, k.box(uid("fl"), (xm, FRONT_Y, FRONT_Z), (t, 2 * TB_BC, 0.0136), material), "UNION")
        for sy in (-1, 1):
            k.boolean(d, k.cyl(uid("fl"), (x0, FRONT_Y + sy * TB_BC, FRONT_Z), (x1, FRONT_Y + sy * TB_BC, FRONT_Z), 0.0068, material, seg=28), "UNION")
        return [k.bevel(d, 0.0006, 2)]

    fp = [(TB1 + 0.0002, FRONT_Y, FRONT_Z), (0.150, FRONT_Y, FRONT_Z, 0.045), (0.228, 0.640, 0.291, 0.045), (0.272, 0.636, 0.286)]
    M += pipe(fp, R_FRONT, cut=math.radians(12))
    M += ear_flange(TB1, TB1 + TB_FT, flm)
    M += weld((TB1 + TB_FT + 0.0006, FRONT_Y, FRONT_Z), (1, 0, 0), R_FRONT, hot=True, seg=40)
    nd = _unit((0.044, -0.004, -0.005))
    n0 = (0.2335, 0.6395, 0.2904)
    M.append(k.lathe(uid("neck"), [(0, 0), (R_FRONT + 0.0006, 0), (R_FRONT + 0.0030, 0.0030), (R_FRONT + 0.0030, 0.040), (0, 0.040)],
                     n0, nd, ti, 48))
    M += weld(_add(n0, _mul(nd, 0.0006)), nd, R_FRONT + 0.0004, hot=True, seg=40)
    M.append(saddle_bead((0.215, 0.6412, 0.2925), (0.044, -0.004, -0.005), R_FRONT + 0.0030, ax, zax, PL_R, rb=0.0018))
    # intake-air-temperature sensor bung on the front pipe
    IAT_X = 0.130
    M.append(k.cyl(uid("iatbung"), (IAT_X, FRONT_Y + R_FRONT - 0.003, FRONT_Z), (IAT_X, FRONT_Y + R_FRONT + 0.005, FRONT_Z), 0.007, ti, seg=24))
    M += weld((IAT_X, FRONT_Y + R_FRONT + 0.0006, FRONT_Z), (0, 1, 0), 0.007, hot=False, seg=24)

    # --- rear inlet pipe (from the rear cross coupler, elbow forward into the rear dome)
    RC0, RC1 = 0.000, 0.045
    rp = [(RC1 - 0.0006, REAR_Y, REAR_Z), (PL_X, REAR_Y, REAR_Z, 0.042), (PL_X, PL_Y, -0.228)]
    M += pipe(rp, R_TRUNK, cut=math.radians(18))
    M += end_tint((RC1, REAR_Y, REAR_Z), (1, 0, 0), R_TRUNK)
    M += weld((PL_X, PL_Y, PL_Z0 - DOME * math.sqrt(1 - (R_TRUNK / PL_R) ** 2) - 0.0003), zax, R_TRUNK + 0.0003, hot=False, seg=48)
    # hex stand-offs for the boost-reference line's P-clips (line runs 23 mm above the rear cross pipe)
    BL_R, BL_Y = 0.0032, 0.672
    BL_RO = BL_R + 0.0016

    def bl_post(lst, x):
        standoff(lst, (x, BL_Y - BL_RO, REAR_Z + BL_RO + 0.005), (0, 1, 0), 0.0252)

    BL_CLIPS_M, BL_CLIPS_C = (0.075, 0.165, 0.245), (-0.058,)
    for x in BL_CLIPS_M:
        bl_post(M, x)

    k.join("intake_manifold", M)

    # flange bolts into the head (between the ports)
    for i, bz in enumerate(bolt_z):
        k.fasten(f"intake_flange_{i + 1}", (HEAD_X + FL_T, PORT_Y, bz), (-1, 0, 0), 0.008, FL_T, nut=False)

    # plenum supports: split strap round the plenum welded to a channel arm bolted on the head's top ledge
    # (x 0.145 .. 0.160, beside the valve-cover flange), between the runners
    def plenum_support(name, zs):
        t = 0.0018
        band = k.lathe(uid("strap"), [(PL_R - 0.0004, -0.007), (PL_R + t, -0.007), (PL_R + t, 0.007), (PL_R - 0.0004, 0.007)],
                       (PL_X, PL_Y, zs), zax, steel, 72)
        yk = PL_Y + PL_R + t + 0.0052
        blk = k.box(uid("blk"), (PL_X, yk, zs), (0.016, 0.0125, 0.014), steel, r=0.0006)
        k.boolean(blk, k.box(uid("cut"), (PL_X, yk + 0.003, zs), (0.0018, 0.0125, 0.02), steel))
        arm = k.box(uid("arm"), ((0.1475 + 0.2573) / 2, 0.6225, zs), (0.2573 - 0.1475, 0.005, 0.018), steel, r=0.0006)
        k.boolean(arm, k.cyl(uid("cut"), (0.228, 0.61, zs), (0.228, 0.63, zs), 0.0045, steel, seg=24))
        pcs = [band, blk, arm]
        for sz in (-1, 1):
            pcs.append(k.box(uid("web"), ((0.168 + 0.2573) / 2, 0.6285, zs + sz * 0.0078), (0.2573 - 0.168, 0.008, 0.0024), steel, r=0.0005))
        k.join(name, pcs)
        k.fasten(name + "_foot", (0.1530, 0.625, zs), (0, -1, 0), 0.005, 0.005, nut=False)
        k.fasten(name + "_pinch", (PL_X - 0.008, yk, zs), (1, 0, 0), 0.005, 0.016, nut=True)

    plenum_support("plenum_support_front", 0.150)
    plenum_support("plenum_support_rear", -0.120)

    # throttle body between the two bolted flanges on the front inlet
    tin = [k.cyl(uid("tin"), (FC1 - 0.0006, FRONT_Y, FRONT_Z), (TB0 - 0.004, FRONT_Y, FRONT_Z), R_FRONT, ti, seg=48)]
    tin += ear_flange(TB0 - TB_FT, TB0, flm)
    tin += weld((TB0 - TB_FT - 0.0006, FRONT_Y, FRONT_Z), (1, 0, 0), R_FRONT, hot=True, seg=40)
    tin += end_tint((FC1, FRONT_Y, FRONT_Z), (1, 0, 0), R_FRONT, n=4)
    k.join("throttle_inlet_pipe", tin)
    TBX = (TB0 + TB1) / 2
    tb = [k.lathe(uid("tb"), [(0, TB0), (0.0285, TB0), (0.0285, TB0 + 0.004), (0.0262, TB0 + 0.006), (0.0262, TB1 - 0.006),
                              (0.0285, TB1 - 0.004), (0.0285, TB1), (0, TB1)], (0, FRONT_Y, FRONT_Z), (1, 0, 0), cast, 64)]
    tb.append(k.box(uid("tb"), (TBX, FRONT_Y, FRONT_Z), (TB1 - TB0, 2 * TB_BC, 0.009), cast))
    for sy in (-1, 1):                                    # cast bolt tunnels
        tb.append(k.cyl(uid("tb"), (TB0, FRONT_Y + sy * TB_BC, FRONT_Z), (TB1, FRONT_Y + sy * TB_BC, FRONT_Z), 0.0066, cast, seg=28))
    tb.append(k.box(uid("tb"), (TBX, FRONT_Y, 0.2965), (0.032, 0.036, 0.017), cast, r=0.0008))       # actuator pad, face z = 0.288
    tb.append(k.cyl(uid("tb"), (TBX, FRONT_Y, 0.336), (TBX, FRONT_Y, 0.3492), 0.0085, cast, seg=28))   # spindle boss (front)
    tb.append(k.lathe(uid("tb"), [(0.0262, -0.0015), (0.0274, -0.0008), (0.0274, 0.0008), (0.0262, 0.0015)], (TBX, FRONT_Y, FRONT_Z),
                      (1, 0, 0), cast, 64))                                                         # parting line
    k.join("throttle_body", tb)
    ta = [k.box(uid("ta"), (TBX, FRONT_Y, 0.281), (0.032, 0.036, 0.014), plastic, r=0.0008),
          k.box(uid("ta"), (TBX, FRONT_Y + 0.0225, 0.2805), (0.015, 0.012, 0.011), plastic, r=0.0008)]
    k.join("throttle_actuator", ta)
    for j, (dx, dy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        k.fasten(f"throttle_actuator_{j + 1}", (TBX + dx * 0.0105, FRONT_Y + dy * 0.0125, 0.274), (0, 0, 1), 0.004, 0.014, nut=False)
    for j, sy in enumerate((1, -1)):
        k.fasten(f"throttle_flange_{j + 1}", (TB0 - TB_FT, FRONT_Y + sy * TB_BC, FRONT_Z), (1, 0, 0), 0.005, TB1 - TB0 + 2 * TB_FT, nut=True)

    # plugs in the spare ports
    for nm, ang, pz in PORTS:
        dr = (math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0)
        k.lathe(nm, [(0, 0), (0.0066, 0), (0.0066, 0.0034), (0.0054, 0.0044), (0, 0.0044)], _add((PL_X, PL_Y, pz), _mul(dr, PL_R + 0.0065)), dr, gold, 6)

    # plenum band clamps near both ends
    hose_clamp("plenum_band_clamp_front", (PL_X, PL_Y, 0.2475), zax, PL_R, (0.75, 1, 0), width=0.009, s=1.35)
    hose_clamp("plenum_band_clamp_rear", (PL_X, PL_Y, -0.1475), zax, PL_R, (0.75, 1, 0), width=0.009, s=1.35)

    # ================================================================== 2. blow-off valve
    bx = PL_X + 0.051                                     # flange face x = 0.351
    body = k.lathe(uid("bov"), [(0, 0), (0.021, 0), (0.021, 0.003), (0.0185, 0.0036), (0.0185, 0.006), (0.024, 0.0066),
                                (0.024, 0.009), (0.0222, 0.0094), (0.0222, 0.0116), (0.024, 0.012), (0.024, 0.0145),
                                (0.0222, 0.0149), (0.0222, 0.0171), (0.024, 0.0175), (0.024, 0.021), (0, 0.021)],
                   (bx, PL_Y, BOV_Z), (1, 0, 0), purple, 72)
    for j in range(8):                                    # vent ports into the piston bore
        f = math.pi * j / 4 + 0.39
        dy, dz = math.cos(f), math.sin(f)
        k.boolean(body, k.cyl(uid("cut"), (bx + 0.0105, PL_Y + 0.013 * dy, BOV_Z + 0.013 * dz),
                              (bx + 0.0105, PL_Y + 0.03 * dy, BOV_Z + 0.03 * dz), 0.0026, purple, seg=16))
    k.smooth(body)
    nip = k.lathe(uid("nip"), [(0, 0), (0.0045, 0), (0.0045, 0.003), (0.003, 0.0035), (0.003, 0.012), (0.0036, 0.0125),
                               (0.0028, 0.015), (0, 0.015)], (bx + 0.0192, PL_Y + 0.0225, BOV_Z), (0, 1, 0), purple, 20)
    k.join("blow_off_valve_body", [body, nip])
    cap = k.lathe("blow_off_valve_cap", [(0, 0), (0.0225, 0), (0.0225, 0.004), (0.021, 0.006), (0.016, 0.0085), (0.0085, 0.0095),
                                         (0.0085, 0.0122), (0.007, 0.013), (0, 0.013)], (bx + 0.021, PL_Y, BOV_Z), (1, 0, 0), purple, 72)
    k.smooth(cap)
    hose_clamp("blow_off_valve_vband", (bx - 0.0002, PL_Y, BOV_Z), (1, 0, 0), 0.021, (0, -0.4, 1), width=0.0064, s=1.1)
    # vacuum line: plenum fitting -> BOV nipple
    hexfit("vacuum_fitting_plenum", (PL_X, 0.676, VAC_Z), (0, 1, 0), blue)
    ny = PL_Y + 0.0225 + 0.015
    k.tube("vacuum_hose_bov", [(PL_X, 0.690, VAC_Z), (PL_X + 0.004, 0.705, VAC_Z + 0.004), (PL_X + 0.03, 0.716, VAC_Z + 0.012),
                               (bx + 0.012, 0.708, VAC_Z + 0.008), (bx + 0.0192, 0.690, VAC_Z + 0.001), (bx + 0.0192, ny - 0.001, VAC_Z)],
           0.0036, rubber, seg=16)
    ear_clamp("vacuum_hose_clamp_plenum", (PL_X, 0.6935, VAC_Z), (0, 1, 0), 0.0036)
    ear_clamp("vacuum_hose_clamp_bov", (bx + 0.0192, ny - 0.0065, VAC_Z + 0.0002), (0, 1, 0), 0.0036)

    # MAP sensor on its pad
    sb = k.box(uid("map"), (0.295, 0.681, MAP_Z), (0.020, 0.014, 0.017), plastic, r=0.0012)
    se = k.box(uid("map"), (0.312, 0.676, MAP_Z), (0.015, 0.004, 0.013), plastic, r=0.0006)
    scn = k.box(uid("map"), (0.295, 0.682, MAP_Z + 0.0135), (0.013, 0.009, 0.013), plastic, r=0.001)
    k.join("map_sensor", [sb, se, scn])
    k.fasten("map_sensor", (0.3135, 0.678, MAP_Z), (0, -1, 0), 0.004, 0.004, nut=False)

    # IAT sensor
    iy = FRONT_Y + R_FRONT + 0.005
    ih = k.lathe(uid("iat"), [(0, 0), (0.0062, 0), (0.0062, 0.005), (0.005, 0.006), (0, 0.006)], (IAT_X, iy, FRONT_Z), (0, 1, 0), gold, 6)
    ic = k.box(uid("iat"), (IAT_X, iy + 0.011, FRONT_Z - 0.002), (0.010, 0.011, 0.015), plastic, r=0.001)
    k.join("intake_temp_sensor", [ih, ic])
    # sensor loom: MAP connector -> along the plenum's inboard top (over the support strap) -> along the front pipe -> IAT
    HA, HR = math.radians(127), PL_R + 0.0052
    hx, hy = PL_X + HR * math.cos(HA), PL_Y + HR * math.sin(HA)
    hd, _ = _route([(0.295, 0.682, MAP_Z + 0.0195), (0.295, 0.682, MAP_Z + 0.026), (hx, hy, MAP_Z + 0.043), (hx, hy, 0.262),
                    (0.215, 0.6685, 0.2945), (0.156, 0.6745, 0.3085), (IAT_X + 0.004, 0.686, 0.3085),
                    (IAT_X, iy + 0.011, FRONT_Z - 0.009)], 0.012)
    k.tube("sensor_harness", hd, 0.0030, rubber, seg=16, smooth_path=False)
    for j, hz in enumerate((0.185, 0.235)):                 # loom tie-downs on the plenum
        k.box(f"harness_clip_{j + 1}", (hx + 0.0008, hy - 0.001, hz), (0.0095, 0.0095, 0.005), plastic, r=0.0008)
    k.box("harness_clip_3", (0.185, 0.6695, 0.3015), (0.006, 0.0095, 0.0095), plastic, r=0.0008)      # on the front inlet pipe
    # front dome centre plug
    k.lathe("plenum_front_plug", [(0, 0), (0.0085, 0), (0.0085, 0.0034), (0.007, 0.0045), (0, 0.0045)], (PL_X, PL_Y, 0.3425), (0, 0, 1), gold, 6)
    # plenum drain plug (bottom)
    k.lathe("plenum_drain_plug", [(0, 0), (0.0062, 0), (0.0062, 0.003), (0.005, 0.004), (0, 0.004)], (PL_X, 0.580, -0.100), (0, -1, 0), gold, 6)

    # ================================================================== 3. E1 charge pipe (front)
    L1 = 0.024
    coupler("coupler_t1_outlet", E1, (1, 0, 0), L1, R_E1 + 0.004, R_FRONT + 0.004)
    clamp_pair("hose_clamp_t1_outlet", E1, (1, 0, 0), L1, R_E1 + 0.004, R_FRONT + 0.004, (0, 0.2, 1), s=1.3)
    p1 = [(E1[0] + L1 - 0.0006, E1[1], E1[2]), (-0.1836, E1[1], E1[2], 0.0245), (-0.1836, FRONT_Y, FRONT_Z, 0.032),
          (FC0 + 0.0006, FRONT_Y, FRONT_Z)]
    P1 = pipe(p1, R_FRONT, cut=math.radians(22.5))
    P1 += end_tint((FC0, FRONT_Y, FRONT_Z), (-1, 0, 0), R_FRONT)
    k.join("charge_pipe_t1", P1)
    coupler("coupler_front_cross", (FC0, FRONT_Y, FRONT_Z), (1, 0, 0), FC1 - FC0, R_FRONT + 0.0036, R_FRONT + 0.0036, hump=True)
    clamp_pair("hose_clamp_front_cross", (FC0, FRONT_Y, FRONT_Z), (1, 0, 0), FC1 - FC0, R_FRONT + 0.0036, R_FRONT + 0.0036, (0, 1, -0.5), s=1.3)
    bracket_z("pipe_bracket_front_left", -0.092, FRONT_Y, FRONT_Z, R_FRONT, HEAD_FRONT_Z)
    bracket_z("pipe_bracket_front_right", 0.112, FRONT_Y, FRONT_Z, R_FRONT, HEAD_FRONT_Z)

    # ================================================================== 4. collector weldment (E2 + E3 + E4 -> rear cross)
    L2, L3, L4 = 0.026, 0.034, 0.018
    coupler("coupler_t2_outlet", E2, (1, 0, 0), L2, R_E2 + 0.0035, R_LOW + 0.0035)
    clamp_pair("hose_clamp_t2_outlet", E2, (1, 0, 0), L2, R_E2 + 0.0035, R_LOW + 0.0035, (0, -0.7, 0.7), width=0.006)
    coupler("coupler_t3_outlet", E3, (1, 0, 0), L3, R_E3 + 0.004, R_E3P + 0.0035)
    clamp_pair("hose_clamp_t3_outlet", E3, (1, 0, 0), L3, R_E3 + 0.004, R_E3P + 0.0035, (0, -0.3, 1))
    coupler("coupler_t4_outlet", E4, (1, 0, 0), L4, R_E4 + 0.003, R_E4 + 0.003)
    clamp_pair("hose_clamp_t4_outlet", E4, (1, 0, 0), L4, R_E4 + 0.003, R_E4 + 0.003, (0, -1, 0), width=0.0048)

    def r_col(p):
        if p[2] > -0.130 and p[0] < -0.1:
            return R_LOW
        if p[2] > -0.190 and p[0] < -0.1 and p[1] < TRUNK_Y - 0.001:
            f = (p[1] - LOW_Y) / (TRUNK_Y - LOW_Y)
            return R_LOW + (R_TRUNK - R_LOW) * max(0.0, min(1.0, f))
        return R_TRUNK

    cp = [(E2[0] + L2 - 0.0006, E2[1], E2[2]), (-0.180, E2[1], E2[2], 0.022), (-0.180, LOW_Y, -0.002, 0.03),
          (LOW_X, LOW_Y, -0.024, 0.02), (LOW_X, LOW_Y, -0.140, 0.03), (TRUNK_X, TRUNK_Y, -0.190, 0.03),
          (TRUNK_X, TRUNK_Y, REAR_Z, 0.035), (TRUNK_X, REAR_Y, REAR_Z, 0.035), (RC0 + 0.0006, REAR_Y, REAR_Z)]
    C = pipe(cp, r_col, cut=math.radians(22.5))
    C += end_tint((RC0, REAR_Y, REAR_Z), (-1, 0, 0), R_TRUNK)
    # E3 branch: out of the coupler, back and up between T3's compressor and turbine, into the trunk from below
    # (rises at once: >= 5 mm over the bank-A flange plate / stud 10 and off the head side face)
    E3_RZ = -0.203          # riser sits between T3 compressor back and its oil feed line
    e3 = [(E3[0] + L3 - 0.0006, E3[1], E3[2]), (-0.2015, E3[1], E3[2], 0.016), (-0.186, 0.626, E3_RZ, 0.018),
          (-0.183, 0.672, E3_RZ, 0.02), (TRUNK_X, 0.698, E3_RZ, 0.02), (TRUNK_X, 0.712, E3_RZ)]
    C += pipe(e3, R_E3P, cut=math.radians(26))
    C.append(saddle_bead((TRUNK_X, 0.690, E3_RZ), (0, 1, 0), R_E3P, (TRUNK_X, TRUNK_Y, 0), zax, R_TRUNK, rb=0.0015))
    # E4 branch: short spigot, ball elbow, straight down into the low run
    e4c = (-0.160, E4[1], E4[2])
    C.append(k.cyl(uid("e4"), (E4[0] + L4 - 0.0006, E4[1], E4[2]), e4c, R_E4P, ti, seg=32))
    C.append(k.sphere(uid("e4"), e4c, R_E4P + 0.0004, ti, seg=32))
    C.append(k.cyl(uid("e4"), e4c, (-0.160, LOW_Y + 0.006, E4[2]), R_E4P, ti, seg=32))
    C += weld((-0.160, E4[1] - 0.0128, E4[2]), (0, 1, 0), R_E4P, hot=True)
    C.append(saddle_bead((-0.160, 0.665, E4[2]), (0, -1, 0), R_E4P, (LOW_X, LOW_Y, 0), zax, R_LOW, rb=0.0014))
    # boost-reference bung on the rear cross
    BREF_X = -0.118
    C.append(k.cyl(uid("bung"), (BREF_X, REAR_Y + R_TRUNK - 0.003, REAR_Z), (BREF_X, REAR_Y + R_TRUNK + 0.005, REAR_Z), 0.0072, ti, seg=24))
    C += weld((BREF_X, REAR_Y + R_TRUNK + 0.0006, REAR_Z), (0, 1, 0), 0.0072, hot=False, seg=24)
    for x in BL_CLIPS_C:
        bl_post(C, x)
    k.join("charge_collector", C)

    coupler("coupler_rear_cross", (RC0, REAR_Y, REAR_Z), (1, 0, 0), RC1 - RC0, R_TRUNK + 0.0036, R_TRUNK + 0.0036, hump=True)
    clamp_pair("hose_clamp_rear_cross", (RC0, REAR_Y, REAR_Z), (1, 0, 0), RC1 - RC0, R_TRUNK + 0.0036, R_TRUNK + 0.0036, (0, 0.35, -1), s=1.3)
    bracket_z("pipe_bracket_rear_left", -0.028, REAR_Y, REAR_Z, R_TRUNK, HEAD_REAR_Z)
    bracket_z("pipe_bracket_rear_right", 0.125, REAR_Y, REAR_Z, R_TRUNK, HEAD_REAR_Z)
    bracket_x("pipe_bracket_trunk_left", -0.250, TRUNK_X, TRUNK_Y, R_TRUNK)
    bracket_x("pipe_bracket_low_run_left", -0.0415, LOW_X, LOW_Y, R_LOW, w=0.018)   # between T2 drain / feed banjos

    # boost reference line: banjo on the rear-cross bung -> P-clipped along the rear cross -> banjo on the plenum bung
    by = REAR_Y + R_TRUNK + 0.005
    b0 = banjo("boost_ref_banjo_collector", (BREF_X, by, REAR_Z), (0, 1, 0), (1, 0, 0), blue, BL_R)
    b1 = banjo("boost_ref_banjo_plenum", (PL_X, 0.676, REF_Z), (0, 1, 0), (0, 0, -1), blue, BL_R)
    k.tube("boost_ref_line", [_add(b0, (-0.004, 0, 0)), _add(b0, (0.010, 0.0005, 0)), (-0.078, BL_Y - 0.001, REAR_Z), (-0.058, BL_Y, REAR_Z),
                              (0.075, BL_Y, REAR_Z), (0.165, BL_Y, REAR_Z), (0.245, BL_Y, REAR_Z), (0.284, BL_Y + 0.003, -0.290),
                              (PL_X, b1[1], -0.252), _add(b1, (0, 0, -0.012)), _add(b1, (0, 0, 0.004))], BL_R, braid, seg=16)
    for j, x in enumerate(BL_CLIPS_C + BL_CLIPS_M):
        p_clip(f"boost_ref_p_clip_{j + 1}", (x, BL_Y, REAR_Z), (1, 0, 0), (0, 1, 0), (0, 0, 1), BL_R)

    # ================================================================== 5. fuel rail and injector lines
    rail = k.lathe(uid("rail"), [(0, -0.222), (RAIL_R - 0.001, -0.222), (RAIL_R, -0.221), (RAIL_R, 0.221), (RAIL_R - 0.001, 0.222), (0, 0.222)],
                   (RAIL_X, RAIL_Y, 0), zax, steel, 40)
    RP = [rail]
    for zc in CYL_Z:
        RP.append(k.cyl(uid("railboss"), (RAIL_X, RAIL_Y + 0.004, zc), (RAIL_X, RAIL_Y + 0.012, zc), 0.0052, steel, seg=24))
    for zc in (CYL_Z[0], CYL_Z[3]):
        RP.append(k.box(uid("lug"), (0.186, 0.6455, zc), (0.020, 0.009, 0.016), steel, r=0.0008))
    k.join("fuel_rail", RP)
    for i, zc in enumerate((CYL_Z[0], CYL_Z[3])):
        k.fasten(f"fuel_rail_lug_{i + 1}", (0.181, 0.650, zc), (0, -1, 0), 0.005, 0.009, nut=False)
    # fuel feed: banjo on the rail's front end -> hard line -> flare union screwed into the head's top ledge
    f0 = banjo("fuel_feed_banjo", (RAIL_X, RAIL_Y, 0.222), zax, (-1, 0, 0), gold, 0.0026)
    FU = (0.1530, 0.620, f0[2])
    k.lathe("fuel_feed_union", [(0, 0), (0.0062, 0), (0.0062, 0.0055), (0.0046, 0.0065), (0.0046, 0.0095), (0.0056, 0.010), (0.0056, 0.0145),
                                (0.0042, 0.0155), (0, 0.0155)], FU, (0, 1, 0), gold, 6)
    fd, _ = _route([_add(f0, (0.004, 0, 0)), (FU[0], f0[1], f0[2], 0.011), (FU[0], FU[1] + 0.012, FU[2])], 0.011)
    k.tube("fuel_feed_line", fd, 0.0026, steel, seg=12, smooth_path=False)
    ps_h = k.lathe(uid("ps"), [(0, 0), (0.0072, 0), (0.0072, 0.007), (0.0058, 0.008), (0, 0.008)], (RAIL_X, RAIL_Y, -0.222), (0, 0, -1), steel, 6)
    ps_b = k.lathe(uid("ps"), [(0, 0.0075), (0.006, 0.0075), (0.006, 0.019), (0.0072, 0.0195), (0.0072, 0.029), (0.006, 0.030), (0, 0.030)],
                   (RAIL_X, RAIL_Y, -0.222), (0, 0, -1), plastic, 24)
    k.join("fuel_rail_pressure_sensor", [ps_h, ps_b])
    INJ_Y = 0.668
    for i, zc in enumerate(CYL_Z):
        n = i + 1
        k.lathe(f"injector_line_nut_{n}", [(0, 0), (0.0058, 0), (0.0058, 0.006), (0.0042, 0.0075), (0, 0.0075)],
                (RAIL_X, RAIL_Y + 0.012, zc), (0, 1, 0), gold, 6)
        zf = zc + 0.030
        k.lathe(f"injector_feed_fitting_{n}", [(0, 0), (0.0066, 0), (0.0066, 0.006), (0.0046, 0.007), (0.0046, 0.011), (0, 0.011)],
                (0.145, INJ_Y, zf), (1, 0, 0), blue, 6)
        dense, _ = _route([(RAIL_X, RAIL_Y + 0.0185, zc), (RAIL_X, 0.700, zc, 0.012), (0.176, 0.704, zc + 0.022, 0.012),
                           (0.170, INJ_Y, zf, 0.010), (0.155, INJ_Y, zf)], 0.012)
        k.tube(f"injector_line_{n}", dense, 0.0026, steel, seg=12, smooth_path=False)

    for o in k.objects(k.SECTION):
        k.smooth(o)
