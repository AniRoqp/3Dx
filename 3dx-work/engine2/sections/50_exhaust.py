"""Section 50_exhaust — both exhaust banks (fabricated tube, pie-cut welds, slip joints, V-bands, wastegates).

Bank A (-x): head flange + runners + log manifold + risers to the four turbine flanges F, four downpipes from
the turbine outlets O into one collector, open outlet A, purple wastegate_side.
Bank B (+x, hero): head flange with stubs, four slip-jointed primaries, 4-2-1 merge collectors, open outlet B,
purple wastegate with dump tube and gold valve, support bracket.
Engine coordinates everywhere (x right, y up, z front).
"""
import math

# ----------------------------------------------------------------------------- interface numbers (PARTS.md)
CYL_Z = (0.20, 0.07, -0.06, -0.19)
# bank A
A_PORT_X, A_PORT_Y = -0.172, 0.555
F = {1: ((-0.265, 0.530, 0.180), 0.030), 2: ((-0.270, 0.585, -0.033), 0.030),
     3: ((-0.275, 0.565, -0.253), 0.030), 4: ((-0.200, 0.675, -0.115), 0.0225)}
O = {1: (-0.265, 0.630, 0.145), 2: (-0.270, 0.660, -0.059), 3: (-0.275, 0.655, -0.2845), 4: (-0.200, 0.725, -0.1325)}
OUT_A = (-0.265, 0.200, -0.415)
R_OUT_A = 0.045
R_DP = {1: 0.036, 2: 0.028, 3: 0.036, 4: 0.017}
LOG_X, LOG_Y, R_LOG = -0.237, 0.467, 0.028
R_RUN_A = 0.016
RELIEF_DY = 0.0
# bank B
B_PORT_X, B_PORT_Y = 0.172, 0.545
OUT_B = (0.330, 0.330, -0.300)
R_OUT_B = 0.040
R_PRI = 0.019
R_SEC = 0.027
WALL = 0.0022

_n = [0]


def nm(p):
    _n[0] += 1
    return f"_x{p}_{_n[0]}"


# ----------------------------------------------------------------------------- tiny vector algebra (tuples)
def A(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def S(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def M(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def D(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def X(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def L(a): return math.sqrt(D(a, a))


def N(a):
    l = L(a)
    return (a[0] / l, a[1] / l, a[2] / l)


def perp(d):
    d = N(d)
    h = (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)
    u = N(X(d, h))
    return u, X(d, u)


def route(way, R, step=20.0):
    """Fillet a polyline with pie-cut bends. Returns (points, joints[(point, tangent)])."""
    n = len(way)
    Rs = list(R) if isinstance(R, (list, tuple)) else [R] * (n - 2)
    pts, joints = [way[0]], []
    for i in range(1, n - 1):
        P = way[i]
        u, v = N(S(P, way[i - 1])), N(S(way[i + 1], P))
        c = max(-1.0, min(1.0, D(u, v)))
        th = math.acos(c)
        if th < math.radians(3):
            pts.append(P)
            continue
        Rr = Rs[i - 1]
        T = Rr * math.tan(th / 2)
        ns = N(S(v, M(u, c)))
        s0 = S(P, M(u, T))
        C = A(s0, M(ns, Rr))
        m = max(2, int(math.ceil(math.degrees(th) / step)))
        for j in range(m + 1):
            ph = th * j / m
            p = A(C, A(M(ns, -Rr * math.cos(ph)), M(u, Rr * math.sin(ph))))
            t = N(A(M(u, math.cos(ph)), M(ns, math.sin(ph))))
            if L(S(p, pts[-1])) > 1e-5:
                pts.append(p)
            joints.append((p, t))
    if L(S(way[-1], pts[-1])) > 1e-5:
        pts.append(way[-1])
    return pts, joints


def split(pts, dist):
    """Cut a polyline at arc length dist -> (head, tail) sharing the cut point (tail None if too short)."""
    acc = 0.0
    for i in range(len(pts) - 1):
        l = L(S(pts[i + 1], pts[i]))
        if acc + l > dist + 1e-6:
            c = A(pts[i], M(N(S(pts[i + 1], pts[i])), dist - acc))
            head = pts[:i + 1] + [c]
            tail = [c] + pts[i + 1:]
            if L(S(head[-1], head[-2])) < 1e-5:
                head = head[:-1] if len(head) > 2 else head
            if L(S(tail[1], tail[0])) < 1e-5:
                tail = tail[1:]
            return head, tail
        acc += l
    return pts, None


# ----------------------------------------------------------------------------- fabricated-pipe helpers
def bead(k, p, t, r, mat, h=0.0010, w=0.0019, seg=28):
    """TIG weld bead ring round a pipe of radius r at p, axis t."""
    if h == 0.0010:
        h = 0.0010 + max(0.0, r - 0.02) * 0.03
    if r > 0.03:
        seg = 44
    prof = [(r - 0.0010, -w), (r + h * 0.55, -w * 0.85), (r + h, -w * 0.35), (r + h, w * 0.35),
            (r + h * 0.55, w * 0.85), (r - 0.0010, w)]
    return k.smooth(k.lathe(nm("bd"), prof, p, t, mat, seg))


_PAL = {}          # heat-colour palette, filled in build()


def hot(scale=1.0):
    """Graded heat zone from a hot end: straw -> purple -> blue -> two fading rings -> bare titanium."""
    P = _PAL
    return [(0.0055 * scale, P["straw"]), (0.0065 * scale, P["tint"]), (0.0045 * scale, P["hblue"]),
            (0.0035 * scale, P["fade1"]), (0.0035 * scale, P["fade2"])]


def warm(scale=1.0):
    """Shorter graded zone (welds further from the port): purple -> blue -> fading rings."""
    P = _PAL
    return [(0.0045 * scale, P["tint"]), (0.0035 * scale, P["hblue"]), (0.003 * scale, P["fade1"]),
            (0.003 * scale, P["fade2"])]


def runs(k, pcs, pts, r, mat, marks, seg=28):
    """Tube along pts in lengths of different material. marks = [(s0, s1, material)] in arc length; later
    marks win. Lengths butt on flat cuts so the pipe stays one continuous surface."""
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + L(S(pts[i + 1], pts[i])))
    tot = cum[-1]
    bps = {0.0, tot}
    for s0, s1, _ in marks:
        for s_ in (s0, s1):
            if 0.0006 < s_ < tot - 0.0006:
                bps.add(s_)
    bps = sorted(bps)
    clean = [bps[0]]
    for b in bps[1:]:
        if b - clean[-1] > 0.0006:
            clean.append(b)
    clean[-1] = tot
    spans = []
    for i in range(len(clean) - 1):
        mid = (clean[i] + clean[i + 1]) / 2
        m = mat
        for s0, s1, mm in marks:
            if s0 <= mid <= s1:
                m = mm
        if spans and spans[-1][2] is m:
            spans[-1][1] = clean[i + 1]
        else:
            spans.append([clean[i], clean[i + 1], m])

    def at(s_):
        for i in range(len(pts) - 1):
            if s_ <= cum[i + 1] + 1e-9:
                l = cum[i + 1] - cum[i]
                return A(pts[i], M(S(pts[i + 1], pts[i]), (s_ - cum[i]) / l))
        return pts[-1]
    for s0, s1, m in spans:
        sub = [at(s0)] + [pts[i] for i in range(1, len(pts) - 1) if s0 + 2e-4 < cum[i] < s1 - 2e-4] + [at(s1)]
        pcs.append(k.tube(nm("t"), sub, r, m, seg=seg, smooth_path=False))


def pipe(k, pcs, way, r, R, mat, weld, zones=None, seg=28, beads=True, end_zones=None, halo=True):
    """Pie-cut pipe along `way` appended to pcs. zones / end_zones = [(length, material), ...] graded heat
    colour from the start / from the end. Every pie-cut weld gets a narrow heat halo."""
    pts, joints = route(way, R)
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + L(S(pts[i + 1], pts[i])))
    marks = []
    if halo and beads:
        for i in range(1, len(pts) - 1):
            hw = min(0.0030, 0.27 * (cum[i] - cum[i - 1]), 0.27 * (cum[i + 1] - cum[i]))
            marks.append((cum[i] - hw, cum[i] + hw, _PAL["halo"]))
    s_ = 0.0
    for lz, mz in (zones or []):
        marks.append((s_, s_ + lz, mz))
        s_ += lz
    s_ = cum[-1]
    for lz, mz in (end_zones or []):
        marks.append((s_ - lz, s_, mz))
        s_ -= lz
    runs(k, pcs, pts, r, mat, marks, seg)
    if beads:
        for p, t in joints:
            pcs.append(bead(k, p, t, r, weld))
    return pts, joints


def overlay(k, pcs, p, d, r, spec, seg=40, r_end=None, length=None):
    """Thin colour rings on a STRAIGHT (or conical) length: from p along d, spec = [(len, material)].
    r_end/length describe a cone (radius r at p, r_end at p + d*length)."""
    a = 0.0
    for lz, mz in spec:
        def rr(t):
            return r if r_end is None else r + (r_end - r) * t / length
        r0, r1 = rr(a), rr(a + lz)
        prof = [(r0 - 0.0010, a), (r0 + 0.0003, a), (r1 + 0.0003, a + lz), (r1 - 0.0010, a + lz)]
        pcs.append(k.smooth(k.lathe(nm("ov"), prof, p, d, mz, seg)))
        a += lz


def cone(k, pcs, p, q, r1, r2, mat, seg=28):
    pcs.append(k.tube(nm("cn"), [p, q], [r1, r2], mat, seg=seg, smooth_path=False))


def socket(k, pcs, p, d, r, mat, weld, length=0.022):
    """Slip-joint bell: sleeve over the mating pipe, open lip at p, running along d."""
    ro = r + 0.0028
    prof = [(r - 0.0025, 0), (ro + 0.0012, 0), (ro + 0.0012, 0.003), (ro, 0.0042), (ro, length - 0.006),
            (r + 0.0004, length), (r - 0.0025, length)]
    pcs.append(k.smooth(k.lathe(nm("sk"), prof, p, d, mat, 40)))
    pcs.append(bead(k, A(p, M(d, length)), d, r, weld))


def flange_ring(k, pcs, p, d, r_in, r_out, t, mat, seg=48):
    """Flat flange ring: face at p, body extends t along d."""
    prof = [(r_in, 0), (r_out, 0), (r_out, t - 0.0012), (r_out - 0.0012, t), (r_in, t)]
    pcs.append(k.smooth(k.lathe(nm("fl"), prof, p, d, mat, seg)))


def seam(k, pcs, b0, b1, rb, ax_p, ax_d, rt, mat, n=44, wr=0.0016):
    """Weld bead along the intersection of a branch pipe (axis b0->b1, radius rb) with a trunk cylinder
    (axis through ax_p along ax_d, radius rt). b0 must lie outside the trunk."""
    d = N(S(b1, b0))
    lb = L(S(b1, b0))
    u, v = perp(d)
    ad = N(ax_d)

    def g(p):
        w = S(p, ax_p)
        w = S(w, M(ad, D(w, ad)))
        return L(w) - rt
    out = []
    for i in range(n):
        ph = 2 * math.pi * i / n
        off = A(M(u, rb * math.cos(ph)), M(v, rb * math.sin(ph)))
        if g(A(b0, off)) <= 0:
            out.append(None)
            continue
        lo, found = 0.0, None
        for s in range(1, 81):
            t = lb * s / 80
            if g(A(A(b0, M(d, t)), off)) <= 0:
                hi = t
                for _ in range(18):
                    mid = (lo + hi) / 2
                    if g(A(A(b0, M(d, mid)), off)) <= 0:
                        hi = mid
                    else:
                        lo = mid
                found = A(A(b0, M(d, hi)), off)
                break
            lo = t
        out.append(found)
    if all(p is not None for p in out):
        loop = out + [out[0]]
    else:
        best, cur = [], []
        start = next(i for i in range(n) if out[i] is None)
        for j in range(1, n + 1):
            p = out[(start + j) % n]
            if p is None:
                if len(cur) > len(best):
                    best = cur
                cur = []
            else:
                cur.append(p)
        if len(cur) > len(best):
            best = cur
        loop = best
    loop = [p for i, p in enumerate(loop) if i == 0 or L(S(p, loop[i - 1])) > 2e-4]
    if len(loop) < 4:
        return
    pcs.append(k.tube(nm("sm"), loop, wr, mat, seg=8, smooth_path=False))


def hollow_end(k, pcs, pts, radii, mat, wall=WALL, seg=40):
    """Open thin-wall pipe end along pts (last point = open face). Bored with a real boolean."""
    radii = list(radii) if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    outer = k.tube(nm("oe"), pts, radii, mat, seg=seg, smooth_path=False)
    d0 = N(S(pts[1], pts[0]))
    d1 = N(S(pts[-1], pts[-2]))
    cpts = [A(pts[0], M(d0, min(0.006, 0.4 * L(S(pts[1], pts[0])))))] + list(pts[1:-1]) + [A(pts[-1], M(d1, 0.006))]
    cut = k.tube(nm("oc"), cpts, [r - wall for r in radii], mat, seg=seg, smooth_path=False)
    k.boolean(outer, cut)
    k.smooth(outer)
    pcs.append(outer)


def vband(k, name, c, axis, rf, bolt_dir, mat):
    """V-band clamp straddling a flange joint at c (flange outer radius rf), with T-bolt, trunnions and nut."""
    axis = N(axis)
    prof = [(rf - 0.003, -0.0065), (rf + 0.0018, -0.0065), (rf + 0.0042, -0.0035), (rf + 0.0042, 0.0035),
            (rf + 0.0018, 0.0065), (rf - 0.003, 0.0065)]
    pcs = [k.smooth(k.lathe(nm("vb"), prof, c, axis, mat, 56))]
    b = N(S(bolt_dir, M(axis, D(bolt_dir, axis))))
    t = X(axis, b)
    bc = A(c, M(b, rf + 0.0078))
    hl = min(0.020, rf * 0.75)
    pcs.append(k.cyl(nm("vb"), A(bc, M(t, -hl)), A(bc, M(t, hl + 0.006)), 0.0026, mat, seg=16))
    for s in (-1, 1):
        q = A(bc, M(t, s * hl * 0.55))
        pcs.append(k.cyl(nm("vb"), A(q, M(axis, -0.0062)), A(q, M(axis, 0.0062)), 0.0044, mat, seg=20))
        pcs.append(k.cyl(nm("vb"), A(q, M(b, -0.009)), A(q, M(b, 0.0)), 0.0048, mat, seg=4))
    pcs.append(k.lathe(nm("vb"), [(0.0027, 0), (0.0052, 0), (0.0052, 0.0045), (0.0044, 0.0055), (0.0027, 0.0055)],
                       A(bc, M(t, hl * 0.55 + 0.0046)), t, mat, 6))
    return k.join(name, pcs)


def spring_pair(k, pcs_a, pcs_b, name, J, d, ra, rb, side, mat_tab, mat_spring, span=0.021):
    """Slip-joint retaining spring: hook pegs welded to both pipes, coil spring hooked between them."""
    d = N(d)
    side = N(S(side, M(d, D(side, d))))
    a = A(J, M(d, -span))
    b = A(J, M(d, span))
    for pcs, p, r in ((pcs_a, a, ra), (pcs_b, b, rb)):
        pcs.append(k.cyl(nm("pg"), A(p, M(side, r - 0.002)), A(p, M(side, max(ra, rb) + 0.0095)), 0.0019, mat_tab, seg=12))
        pcs.append(k.cyl(nm("pg"), A(p, M(side, r - 0.002)), A(p, M(side, r + 0.0025)), 0.0042, mat_tab, seg=16))
    off = max(ra, rb) + 0.0068
    p0, p1 = A(a, M(side, off)), A(b, M(side, off))
    u = side
    v = X(d, u)
    turns, rc = 11, 0.0027
    l0, l1 = 0.0045, 2 * span - 0.0045
    pts = [A(p0, M(d, -0.0005)), A(p0, M(d, 0.002))]
    nn = turns * 10
    for i in range(nn + 1):
        ang = 2 * math.pi * i / 10
        z = l0 + (l1 - l0) * i / nn
        pts.append(A(A(p0, M(d, z)), A(M(u, rc * math.cos(ang) - rc), M(v, rc * math.sin(ang)))))
    pts += [A(p1, M(d, -0.002)), A(p1, M(d, 0.0005))]
    return k.tube(name, pts, 0.00075, mat_spring, seg=8, smooth_path=False)


def wastegate(k, name, base, axis, side, mats, s=1.0, port_len=0.012, flip=1):
    """External wastegate. base = centre of its inlet flange face, axis = away from the pipe,
    side = direction of the dump port. Returns dict of handy points. Parts: body, cap, 6 cap bolts, fitting."""
    purple, steel, blue, weld = mats
    ax = N(axis)
    side = N(S(side, M(ax, D(side, ax))))
    third = M(X(ax, side), flip)
    rb = 0.024 * s
    # body: inlet flange, neck, valve chamber, actuator can with ribs
    prof = [(0.0, 0.0), (0.021 * s, 0.0), (0.021 * s, 0.004), (0.0165 * s, 0.0052), (0.0165 * s, 0.009),
            (rb * 0.93, 0.0115), (rb, 0.0135), (rb, 0.0185), (rb * 0.95, 0.0195), (rb * 0.95, 0.021),
            (rb, 0.022), (rb, 0.027), (rb * 0.95, 0.028), (rb * 0.95, 0.0295), (rb * 1.06, 0.0305),
            (rb * 1.06, 0.036), (0.0, 0.036)]
    prof = [(r, a * s) if False else (r, a) for r, a in prof]
    body = [k.smooth(k.lathe(nm("wg"), prof, base, ax, purple, 56))]
    # dump port: bored stub on the side of the valve chamber
    pc = A(base, M(ax, 0.0165))
    pr = 0.0105 * s
    stub = k.cyl(nm("wg"), A(pc, M(side, rb * 0.5)), A(pc, M(side, rb + port_len)), pr, purple, seg=32)
    bore = k.cyl(nm("wg"), A(pc, M(side, rb * 0.5 + 0.003)), A(pc, M(side, rb + port_len + 0.004)), pr - 0.0022, purple, seg=32)
    k.boolean(stub, bore)
    k.smooth(stub)
    body.append(stub)
    flange_ring(k, body, A(pc, M(side, rb + port_len)), M(side, -1), pr - 0.0022, pr + 0.0035, 0.003, purple, seg=32)
    # boost reference boss on the can
    bq = A(base, M(ax, 0.0245))
    body.append(k.cyl(nm("wg"), A(bq, M(third, rb * 0.6)), A(bq, M(third, rb + 0.003)), 0.0042, purple, seg=16))
    bodyo = k.join(f"{name}_body", body)
    # cap
    ct = 0.036
    cprof = [(0.0, ct), (rb * 1.06, ct), (rb * 1.06, ct + 0.006), (rb * 0.80, ct + 0.006), (rb * 0.72, ct + 0.0075),
             (rb * 0.45, ct + 0.010), (rb * 0.20, ct + 0.010), (0.0, ct + 0.010)]
    cap = k.join(f"{name}_cap", [k.bevel(k.smooth(k.lathe(nm("wg"), cprof, base, ax, purple, 56)), 0.0004, 2)])
    # cap bolts (blind, into the body)
    for i in range(6):
        ang = 2 * math.pi * (i + 0.5) / 6
        q = A(A(base, M(ax, ct + 0.006)), A(M(side, rb * 0.92 * math.cos(ang)), M(third, rb * 0.92 * math.sin(ang))))
        k.fasten(f"{name}_cap_{i + 1}", q, M(ax, -1), 0.003, 0.006, nut=False, washer=False, thread=0.004)
    # boost fitting: hex + barb on the boss
    f0 = A(bq, M(third, rb + 0.003))
    fit = [k.lathe(nm("wg"), [(0.0, 0), (0.0048, 0), (0.0048, 0.0045), (0.004, 0.005), (0.0, 0.005)], f0, third, blue, 6),
           k.smooth(k.lathe(nm("wg"), [(0.0, 0.005), (0.0026, 0.005), (0.0026, 0.0075), (0.0032, 0.008), (0.0026, 0.0105),
                                       (0.0032, 0.011), (0.0024, 0.0135), (0.0, 0.0135)], f0, third, blue, 20))]
    k.join(f"{name}_boost_fitting", fit)
    return {"port": A(pc, M(side, rb + port_len)), "side": side, "port_r": pr, "top": A(base, M(ax, ct + 0.010))}


def hex_sensor(k, name, p, d, steel, black, weld, pcs_host, lead=None, braid=None):
    """Welded bung on the host weldment + threaded sensor (hex body) screwed into it."""
    d = N(d)
    pcs_host.append(k.cyl(nm("bg"), A(p, M(d, -0.006)), A(p, M(d, 0.006)), 0.0085, steel, seg=24))
    pcs_host.append(bead(k, A(p, M(d, -0.0005)), d, 0.0085, weld, h=0.001, w=0.0018, seg=20))
    q = A(p, M(d, 0.006))
    parts = [k.lathe(nm("sn"), [(0.0, -0.004), (0.0048, -0.004), (0.0048, 0), (0.0, 0)], q, d, steel, 20),
             k.lathe(nm("sn"), [(0.0, 0), (0.0085, 0), (0.0085, 0.006), (0.0075, 0.007), (0.0, 0.007)], q, d, steel, 6),
             k.smooth(k.lathe(nm("sn"), [(0.0, 0.007), (0.0058, 0.007), (0.0058, 0.020), (0.0045, 0.022), (0.0045, 0.030),
                                         (0.0032, 0.032), (0.0, 0.032)], q, d, black, 24))]
    ob = k.join(name, parts)
    return A(q, M(d, 0.031))


# ----------------------------------------------------------------------------- build
def build(k):
    ti = k.mat("brushed_titanium", 0xA59D8F, 0.35, 0.85)
    steel = k.mat("brushed_steel", 0x8D9096, 0.40, 0.90)
    tint = k.mat("brushed_heat_tint", 0x5B4BD6, 0.30, 0.90)
    straw = k.mat("brushed_heat_straw", 0xB8893A, 0.32, 0.90)
    hblue = k.mat("brushed_heat_blue", 0x2F78D6, 0.30, 0.90)
    weld = k.mat("brushed_weld_bead", 0x8C8698, 0.45, 0.90)
    purple = k.mat("anodized_purple", 0x8A3FD1, 0.35, 0.60)
    ablue = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.60)
    gold = k.mat("anodized_gold", 0xC9A227, 0.35, 0.80)
    black = k.mat("rubber_black", 0x151515, 0.80, 0.0)
    spring_m = k.mat("brushed_spring_steel", 0x6E7278, 0.35, 0.95)
    _PAL.update(ti=ti, straw=straw, tint=tint, hblue=hblue,
                fade1=k.mat("brushed_heat_tint_fade_1", 0x7C6FB6, 0.32, 0.88),
                fade2=k.mat("brushed_heat_tint_fade_2", 0x9489A2, 0.34, 0.86),
                halo=k.mat("brushed_heat_tint_halo", 0x9A92A4, 0.33, 0.87))
    M_ = (ti, steel, tint, straw, hblue, weld, purple, ablue, gold, black, spring_m)
    bank_a(k, *M_)
    bank_b(k, *M_)


# ============================================================================= BANK A (-x)
def bank_a(k, ti, steel, tint, straw, hblue, weld, purple, ablue, gold, black, spring_m):
    # ---------------- manifold weldment: head flange + runners + log + risers + turbine-inlet flanges
    man = []
    plate = k.box(nm("pl"), (-0.166, 0.555, 0.005), (0.012, 0.060, 0.460), steel)
    for zc in (0.135, 0.005, -0.125):     # expansion slits between the ports
        k.boolean(plate, k.box(nm("sl"), (-0.166, 0.555, zc), (0.03, 0.022, 0.0026), steel))
    # relief under the charge pipe that crosses the rear top corner (5 mm+ clear of 60_intake's collector)
    k.boolean(plate, k.box(nm("rl"), (-0.166, 0.5935 + RELIEF_DY, -0.205), (0.03, 0.040, 0.070), steel))
    k.boolean(plate, k.cyl(nm("rl"), (-0.185, 0.5815 + RELIEF_DY, -0.170), (-0.150, 0.5815 + RELIEF_DY, -0.170), 0.008, steel, seg=32))
    k.bevel(plate, 0.0012, 2)
    man.append(plate)
    run_end_z = (0.085, 0.035, -0.072, -0.185)
    for i, zc in enumerate(CYL_Z):
        port = (A_PORT_X + 0.002, A_PORT_Y, zc)
        kk = (-0.194 if i in (0, 3) else -0.203, A_PORT_Y, zc)    # 1 and 4 dive at once (T1 scroll / E3 charge pipe above)
        end = (LOG_X, LOG_Y, run_end_z[i])
        pipe(k, man, [port, kk, end], R_RUN_A, 0.028, ti, weld, zones=[(0.008, straw)] + hot(1.3)[1:])
        man.append(bead(k, (A_PORT_X, A_PORT_Y, zc), (1, 0, 0), R_RUN_A, weld, h=0.0016, w=0.0028))
        b0 = A(end, M(N(S(kk, end)), 0.08))
        seam(k, man, b0, end, R_RUN_A, (LOG_X, LOG_Y, 0), (0, 0, 1), R_LOG + 0.0003, weld)
    # log (schedule pipe, three welded lengths)
    log0, log1 = (LOG_X, LOG_Y, -0.205), (LOG_X, LOG_Y, 0.100)
    man.append(k.tube(nm("lg"), [log0, log1], R_LOG, ti, seg=40, smooth_path=False))
    for z in (-0.150, -0.005, 0.060):
        man.append(bead(k, (LOG_X, LOG_Y, z), (0, 0, 1), R_LOG, weld))
    # risers
    r_r = 0.017
    riser_way = {
        1: [(LOG_X, LOG_Y, 0.094), (-0.265, 0.481, 0.180), (-0.265, F[1][0][1] - 0.001, 0.180)],
        2: [(LOG_X, LOG_Y, -0.033), (-0.270, LOG_Y, -0.033), (-0.270, F[2][0][1] - 0.001, -0.033)],
        3: [(LOG_X, LOG_Y, -0.199), (-0.275, 0.472, -0.253), (-0.275, F[3][0][1] - 0.001, -0.253)],
        4: [(LOG_X, LOG_Y, -0.115), (-0.200, 0.515, -0.115), (-0.200, F[4][0][1] - 0.001, -0.115)],
    }
    for i in (1, 2, 3, 4):
        way = riser_way[i]
        rr = r_r if i != 4 else 0.012
        rf = F[i][1]
        pipe(k, man, way, rr, {1: 0.027, 2: 0.026, 3: 0.030, 4: 0.030}[i], ti if i != 4 else ti, weld,
             zones=None)
        d0 = N(S(way[1], way[0]))
        if i in (1, 3):      # log end reducer into the riser
            cone(k, man, way[0], A(way[0], M(d0, 0.034)), R_LOG, rr, ti, seg=40)
            man.append(bead(k, way[0], d0, R_LOG, weld))
            man.append(bead(k, A(way[0], M(d0, 0.034)), d0, rr, weld))
        else:
            b0 = A(way[0], M(d0, 0.09))
            seam(k, man, b0, way[0], rr, (LOG_X, LOG_Y, 0), (0, 0, 1), R_LOG + 0.0003, weld)
        fc = F[i][0]
        flange_ring(k, man, fc, (0, -1, 0), rr - 0.003, rf, 0.008, steel)
        man.append(bead(k, (fc[0], fc[1] - 0.008, fc[2]), (0, 1, 0), rr, weld, h=0.0011, w=0.002))
        # graded heat colour under the flange weld
        overlay(k, man, (fc[0], fc[1] - 0.0105, fc[2]), (0, -1, 0), rr, warm(0.95), seg=32)
    manifold = k.join("exhaust_manifold_a_weldment", man)
    # pressure/EGT plug in the log
    plug_host = []
    # studs through the head flange
    n = 0
    for zc in (0.2275, 0.135, 0.005, -0.125, -0.2175):
        for y in (0.5325, 0.5775):
            if zc < -0.2 and y > 0.56:
                continue                                   # relieved corner (charge pipe passes over it)
            n += 1
            k.fasten(f"manifold_a_stud_{n}", (-0.172, y, zc), (1, 0, 0), 0.006, 0.012, nut=False, thread=0.0045)
    # bolts up through the riser flanges into the turbine inlet flanges
    for i in (1, 2, 3, 4):
        fc, rf = F[i]
        dd = 0.005 if i != 4 else 0.004
        rc = rf - 1.05 * dd - 0.0003
        for j in range(4):
            ang = math.pi / 4 + j * math.pi / 2
            k.fasten(f"turbine_flange_{i}_{j + 1}", (fc[0] + rc * math.cos(ang), fc[1] - 0.008, fc[2] + rc * math.sin(ang)),
                     (0, 1, 0), dd, 0.008, nut=False, thread=0.0065)

    # ---------------- collector trunk (DP1 continues into it) and outlet A
    a1 = (-0.265, 0.630, 0.099)
    b1 = (-0.360, 0.585, 0.099)
    c1 = (-0.345, 0.360, 0.030)
    dd1 = (-0.318, 0.268, -0.262)
    vb = (-0.265, 0.200, -0.375)
    tdir = N(S(dd1, c1))
    tlen = L(S(dd1, c1))

    def P(s):
        return A(c1, M(tdir, s))
    fdir = N(S(vb, dd1))
    col = []
    s_slip = 0.050
    # trunk lengths with stepped diameters
    col.append(k.tube(nm("tr"), [P(s_slip), P(0.225)], 0.036, ti, seg=40, smooth_path=False))
    cone(k, col, P(0.225), P(0.245), 0.036, 0.039, ti, seg=40)
    col.append(k.tube(nm("tr"), [P(0.245), P(0.280)], 0.039, ti, seg=40, smooth_path=False))
    cone(k, col, P(0.280), P(tlen - 0.012), 0.039, 0.043, ti, seg=40)
    for s_, r_ in ((0.120, 0.036), (0.225, 0.036), (0.245, 0.039), (0.280, 0.039)):
        col.append(bead(k, P(s_), tdir, r_, weld))
    tail_pts, tail_j = route([P(tlen - 0.014), dd1, vb, OUT_A], [0.08, 0.06])
    cut_i = len(tail_pts) - 4
    col.append(k.tube(nm("tr"), tail_pts[:cut_i + 1], [0.043] + [R_OUT_A] * cut_i, ti, seg=40, smooth_path=False))
    hollow_end(k, col, tail_pts[cut_i:], R_OUT_A, ti, seg=48)
    overlay(k, col, A(OUT_A, (0, 0, 0.006)), (0, 0, 1), R_OUT_A, warm(0.8), seg=56)
    for p, t in tail_j:
        col.append(bead(k, p, t, R_OUT_A, weld))
    # rolled lip + tint bands at the outlet
    col.append(k.smooth(k.lathe(nm("lip"), [(R_OUT_A - WALL, 0), (R_OUT_A + 0.0016, 0), (R_OUT_A + 0.0016, 0.004),
                                           (R_OUT_A - 0.0005, 0.006), (R_OUT_A - WALL, 0.006)], OUT_A, (0, 0, 1), tint, 56)))
    # trunk inlet socket for DP1
    socket(k, col, P(s_slip - 0.004), tdir, 0.036, ti, weld, length=0.026)

    # branch stubs for DP2 / DP4 / DP3
    c2 = (-0.325, 0.450, -0.105)
    j2 = P(0.260)
    c4 = (-0.388, 0.420, -0.1535)
    j4 = P(0.300)
    a3 = (-0.275, 0.655, -0.335)
    j3 = A(dd1, M(fdir, (0.335 - 0.262) / abs(fdir[2])))
    branches = {2: (c2, j2, R_DP[2], tdir, 0.039, 0.120), 4: (c4, j4, R_DP[4], tdir, 0.042, 0.105),
                3: (a3, j3, R_DP[3], fdir, R_OUT_A, 0.110)}
    slip = {}
    for i, (cc, jj, rb, axd, rt, ls) in branches.items():
        bd = N(S(jj, cc))
        st = A(jj, M(bd, -ls))
        col.append(k.tube(nm("bs"), [st, jj], rb, ti, seg=36, smooth_path=False))
        seam(k, col, A(jj, M(bd, -0.20)), jj, rb, jj, axd, rt + 0.0003, weld, wr=0.0019)
        socket(k, col, A(st, M(bd, -0.004)), bd, rb, ti, weld, length=0.024)
        slip[i] = (st, bd)
    # lambda / EGT sensors on the trunk
    tip_a = hex_sensor(k, "lambda_sensor_a", A(P(0.170), M((-1, 0.25, 0), 0.036 / L((-1, 0.25, 0)))), (-1, 0.25, 0), steel, black, weld, col)
    # hanger lug under the outlet
    collector = None

    # ---------------- downpipes
    dps = {}
    # DP1 (big, front)
    p1 = []
    flange_ring(k, p1, O[1], (0, 0, -1), R_DP[1] - 0.003, R_DP[1] + 0.006, 0.006, steel)
    pipe(k, p1, [A(O[1], (0, 0, -0.0005)), a1, b1, c1, P(s_slip + 0.014)], R_DP[1], [0.038, 0.045, 0.050], ti, weld,
         zones=[(0.012, straw)] + hot(1.6)[1:])
    p1.append(bead(k, A(O[1], (0, 0, -0.006)), (0, 0, 1), R_DP[1], weld))
    dps[1] = p1
    # DP2 with the wastegate stub
    p2 = []
    a2 = (-0.270, 0.660, -0.105)
    b2 = (-0.325, 0.585, -0.105)
    flange_ring(k, p2, O[2], (0, 0, -1), R_DP[2] - 0.003, R_DP[2] + 0.006, 0.006, steel)
    st2, bd2 = slip[2]
    pipe(k, p2, [A(O[2], (0, 0, -0.0005)), a2, b2, c2, A(st2, M(bd2, 0.014))], R_DP[2], [0.038, 0.040, 0.045], ti, weld,
         zones=[(0.012, straw)] + hot(1.5)[1:])
    p2.append(bead(k, A(O[2], (0, 0, -0.006)), (0, 0, 1), R_DP[2], weld))
    wg_c = (-0.325, 0.500, -0.105)
    wg_face = (-0.362, 0.500, -0.105)
    p2.append(k.cyl(nm("ws"), wg_c, A(wg_face, (0.0005, 0, 0)), 0.0145, ti, seg=32))
    seam(k, p2, A(wg_c, (-0.08, 0, 0)), wg_c, 0.0145, wg_c, (0, 1, 0), R_DP[2] + 0.0003, weld)
    flange_ring(k, p2, wg_face, (1, 0, 0), 0.010, 0.021, 0.004, steel)
    dps[2] = p2
    # DP3 (rear corner, vertical drop)
    p3 = []
    flange_ring(k, p3, O[3], (0, 0, -1), R_DP[3] - 0.003, R_DP[3] + 0.006, 0.006, steel)
    st3, bd3 = slip[3]
    pipe(k, p3, [A(O[3], (0, 0, -0.0005)), a3, A(st3, M(bd3, 0.014))], R_DP[3], [0.040], ti, weld,
         zones=[(0.012, straw)] + hot(1.6)[1:])
    p3.append(bead(k, A(O[3], (0, 0, -0.006)), (0, 0, 1), R_DP[3], weld))
    d3 = N(S(A(st3, M(bd3, 0.014)), a3))
    vj3 = A(a3, M(d3, 0.165))
    flange_ring(k, p3, vj3, d3, R_DP[3] - 0.003, R_DP[3] + 0.006, 0.0045, steel)
    flange_ring(k, p3, vj3, M(d3, -1), R_DP[3] - 0.003, R_DP[3] + 0.006, 0.0045, steel)
    for sg in (-1, 1):
        p3.append(bead(k, A(vj3, M(d3, sg * 0.0045)), d3, R_DP[3], weld))
    dps[3] = p3
    # DP4 (small, over the top and down the outside)
    p4 = []
    a4 = (-0.200, 0.725, -0.1535)
    m4 = (-0.285, 0.741, -0.1535)
    b4 = (-0.388, 0.741, -0.1535)
    flange_ring(k, p4, O[4], (0, 0, -1), R_DP[4] - 0.003, R_DP[4] + 0.005, 0.005, steel)
    st4, bd4 = slip[4]
    pipe(k, p4, [A(O[4], (0, 0, -0.0005)), a4, m4, b4, c4, A(st4, M(bd4, 0.014))], R_DP[4], [0.018, 0.030, 0.030, 0.030], ti, weld,
         zones=[(0.010, straw)] + hot(1.2)[1:])
    dps[4] = p4

    # slip-joint springs (two per joint)
    springs = []
    jdefs = {1: (P(s_slip + 0.006), tdir, R_DP[1]), 2: (A(st2, M(bd2, 0.004)), bd2, R_DP[2]),
             3: (A(st3, M(bd3, 0.004)), bd3, R_DP[3]), 4: (A(st4, M(bd4, 0.004)), bd4, R_DP[4])}
    for i, (J, d, r) in jdefs.items():
        u, v = perp(d)
        sides = ((-1, 0, 0.0), (0, 0, 1)) if i != 3 else ((-1, 0, 0), (0, 0, -1))
        for jn, sd in enumerate(sides):
            spring_pair(k, dps[i], col, f"downpipe_a_{i}_slip_spring_{jn + 1}", A(J, M(d, 0.010)), d, r, r + 0.0028, sd,
                        steel, spring_m, span=0.024)
    k.join("downpipe_collector_a", col)
    for i in (1, 2, 3, 4):
        k.join(f"downpipe_a_{i}", dps[i])
    # V-bands at the turbine outlets
    vdir = {1: (-1, 0.3, 0), 2: (-1, 1, 0), 3: (-1, 0, 0), 4: (-1, -0.4, 0)}
    for i in (1, 2, 3, 4):
        rf = R_DP[i] + (0.006 if i != 4 else 0.005)
        vband(k, f"vband_turbine_outlet_{i}", O[i], (0, 0, 1), rf, vdir[i], steel)

    vband(k, "vband_downpipe_a_3_mid", vj3, d3, R_DP[3] + 0.006, (-1, 0, -0.6), steel)

    # ---------------- wastegate_side (purple) on DP2, sticking out to x = -0.410
    scale = (0.410 - 0.362) / 0.046
    wg = wastegate(k, "wastegate_side", wg_face, (-1, 0, 0), (0, -1, 0), (purple, steel, ablue, weld), s=1.0, port_len=0.010)
    vband(k, "wastegate_side_vband", wg_face, (1, 0, 0), 0.021, (0, 1, 0.6), steel)


# ============================================================================= BANK B (+x, hero)
def bank_b(k, ti, steel, tint, straw, hblue, weld, purple, ablue, gold, black, spring_m):
    # ---------------- head flange weldment with port stubs
    fl = []
    plate = k.box(nm("pl"), (0.166, 0.545, 0.003), (0.012, 0.050, 0.450), steel)
    for zc in (0.135, 0.005, -0.125):
        k.boolean(plate, k.box(nm("sl"), (0.166, 0.545, zc), (0.03, 0.016, 0.0026), steel))
    k.bevel(plate, 0.0012, 2)
    fl.append(plate)
    r_stub = 0.0182
    for zc in CYL_Z:
        fl.append(k.tube(nm("st"), [(0.1705, B_PORT_Y, zc), (0.200, B_PORT_Y, zc)], r_stub, straw, seg=36, smooth_path=False))
        fl.append(bead(k, (B_PORT_X, B_PORT_Y, zc), (1, 0, 0), r_stub, weld, h=0.0017, w=0.003))
    k.join("header_b_head_flange", fl)
    n = 0
    for zc in (0.2215, 0.135, 0.005, -0.125, -0.2155):
        for y in (0.5275, 0.5625):
            n += 1
            k.fasten(f"header_b_stud_{n}", (0.172, y, zc), (-1, 0, 0), 0.006, 0.012, nut=False, thread=0.0045)

    # ---------------- layout of the 4-2-1
    # Pair 1-2 runs in the OUTER plane (two long diagonals, readable from the +x side); pair 3-4 drops in the
    # inner plane behind them; the two secondaries meet in a horizontal Y at Mf, megaphone along dB.
    dB = N((0.20, -0.06, -1.0))
    wB = N((-dB[2], 0.0, dB[0]))                       # outboard, perpendicular to dB
    Mf = S(OUT_B, M(dB, 0.085))                        # final merge point
    al_t, al_s = math.radians(15), math.radians(30)
    d_t = N(A(M(dB, math.cos(al_t)), M(wB, -math.sin(al_t))))    # 1-2 trunk heading at the merge (from outboard)
    d_s = N(A(M(dB, math.cos(al_s)), M(wB, math.sin(al_s))))     # 3-4 secondary heading at the merge (from inboard)
    Q12 = S(Mf, M(d_t, 0.090))
    h12 = N((0.0, -0.55, -0.835))
    Z34 = (CYL_Z[2] + CYL_Z[3]) / 2
    C34 = S(Mf, M(d_s, (Mf[2] - Z34) / d_s[2]))
    M34 = (C34[0], 0.400, Z34)
    al_p = math.radians(15)
    # rear pair: merge heading straight down, legs fan out to the two ports
    al_q = math.atan2((CYL_Z[2] - CYL_Z[3]) / 2, B_PORT_Y - M34[1])
    a3 = (0.0, -math.cos(al_q), -math.sin(al_q))
    a4 = (0.0, -math.cos(al_q), math.sin(al_q))
    t3 = (B_PORT_Y - M34[1]) / math.cos(al_q)
    K3, K4 = S(M34, M(a3, t3)), S(M34, M(a4, t3))
    # front pair: merge on the trunk line, plane x = Q12.x
    e12 = N((0.0, 0.835, -0.55))
    a1 = N(A(M(h12, math.cos(al_p)), M(e12, math.sin(al_p))))
    a2 = N(A(M(h12, math.cos(al_p)), M(e12, -math.sin(al_p))))
    M12 = S(Q12, M(h12, 0.085))
    t2 = (B_PORT_Y - M12[1]) / (-a2[1])
    K2 = S(M12, M(a2, t2))
    K1 = (Q12[0], B_PORT_Y, CYL_Z[0])
    K1b = S(M12, M(a1, 0.270))
    LEG = 0.112                                        # collector inlet leg length (crotch is 0.073 upstream)
    WG_X, WG_Z = 0.373, -0.045                         # wastegate / dump line plane, outboard of the primaries

    # ---------------- primaries (slip over the flange stubs, slip into the pair collectors)
    pri = {}
    ways = {
        1: [(0.188, B_PORT_Y, CYL_Z[0]), K1, K1b, S(M12, M(a1, LEG - 0.014))],
        2: [(0.188, B_PORT_Y, CYL_Z[1]), (0.222, B_PORT_Y, CYL_Z[1]), K2, S(M12, M(a2, LEG - 0.014))],
        3: [(0.188, B_PORT_Y, CYL_Z[2]), K3, S(M34, M(a3, LEG - 0.014))],
        4: [(0.188, B_PORT_Y, CYL_Z[3]), K4, S(M34, M(a4, LEG - 0.014))],
    }
    radii = {1: [0.036, 0.040], 2: [0.030, 0.036], 3: [0.030], 4: [0.030]}
    for i in (1, 2, 3, 4):
        pcs = []
        pipe(k, pcs, ways[i], R_PRI, radii[i], ti, weld, zones=[(0.0185, ti)] + hot(1.25)[1:])
        socket(k, pcs, (0.184, B_PORT_Y, CYL_Z[i - 1]), (1, 0, 0), R_PRI - 0.0005, ti, weld, length=0.020)
        pri[i] = pcs

    # ---------------- pair collector 1-2 (merge, spike, cone, outlet spigot, wastegate stub)
    def ymerge(pcs, Mp, h, aa, ab, r, r_out, alpha, cone_len=0.030):
        """Welded 2-into-1: crotch seam, spike, formed cone. Legs must already be in pcs."""
        seam(k, pcs, S(Mp, M(aa, 0.16)), Mp, r, Mp, ab, r + 0.0002, weld, wr=0.0018)
        crotch = S(Mp, M(h, r / math.sin(alpha) * math.cos(alpha)))
        pcs.append(k.tube(nm("spk"), [A(crotch, M(h, 0.012)), S(crotch, M(h, 0.030))], [0.0068, 0.0010], weld, seg=16,
                          smooth_path=False))
        rc = 0.020 * math.sin(alpha) + r + 0.0010
        cone(k, pcs, S(Mp, M(h, 0.020)), A(Mp, M(h, cone_len)), rc, r_out, ti, seg=40)
        pcs.append(bead(k, S(Mp, M(h, 0.019)), h, rc - 0.0006, weld))
        pcs.append(bead(k, A(Mp, M(h, cone_len)), h, r_out, weld))

    c12 = []
    for a_ in (a1, a2):
        st = S(M12, M(a_, LEG))
        c12.append(k.tube(nm("lg"), [st, M12], R_PRI, ti, seg=32, smooth_path=False))
        socket(k, c12, S(st, M(a_, 0.004)), a_, R_PRI, ti, weld, length=0.022)
    ymerge(c12, M12, h12, a1, a2, R_PRI, R_SEC, al_p)
    Jt = S(Q12, M(h12, 0.046))                         # slip joint trunk -> final collector
    c12.append(k.tube(nm("sp"), [M12, A(Jt, M(h12, 0.014))], R_SEC, ti, seg=36, smooth_path=False))
    # wastegate branch off the 1-2 collector
    wg_base = (WG_X, 0.441, WG_Z)
    T0 = A(M12, M(h12, 0.014))
    r_ws = 0.013
    wway = [T0, (WG_X, T0[1] + 0.012, WG_Z), (WG_X, wg_base[1] - 0.0005, WG_Z)]
    pipe(k, c12, wway, r_ws, 0.022, ti, weld)
    seam(k, c12, A(T0, M(N(S(wway[1], T0)), 0.09)), T0, r_ws, M12, h12, R_SEC + 0.0003, weld)
    flange_ring(k, c12, wg_base, (0, -1, 0), 0.009, 0.021, 0.004, steel)
    c12.append(bead(k, (wg_base[0], wg_base[1] - 0.004, wg_base[2]), (0, 1, 0), r_ws, weld, h=0.001, w=0.002))

    # ---------------- final collector weldment: 3-4 pair merge + both secondaries + final merge + megaphone
    fin = []
    for a_ in (a3, a4):
        st = S(M34, M(a_, LEG))
        fin.append(k.tube(nm("lg"), [st, M34], R_PRI, ti, seg=32, smooth_path=False))
        socket(k, fin, S(st, M(a_, 0.004)), a_, R_PRI, ti, weld, length=0.022)
    ymerge(fin, M34, (0, -1, 0), a3, a4, R_PRI, R_SEC, al_q, cone_len=0.026)
    pipe(k, fin, [M34, C34, Mf], R_SEC, 0.034, ti, weld)
    pipe(k, fin, [S(Jt, M(h12, 0.0)), Q12, Mf], R_SEC, 0.050, ti, weld)
    socket(k, fin, S(Jt, M(h12, 0.004)), h12, R_SEC, ti, weld, length=0.024)
    # final merge
    seam(k, fin, S(Mf, M(d_s, 0.2)), Mf, R_SEC, Mf, d_t, R_SEC + 0.0002, weld, wr=0.002)
    al_f = (al_t + al_s) / 2
    bis = N(A(d_t, d_s))
    crotch = S(Mf, M(bis, R_SEC / math.tan(al_f)))
    fin.append(k.tube(nm("spk"), [A(crotch, M(bis, 0.014)), S(crotch, M(bis, 0.034))], [0.0085, 0.0012], weld, seg=16,
                      smooth_path=False))
    r_bulge, r_waist = 0.0405, 0.034
    cone(k, fin, S(Mf, M(dB, 0.030)), A(Mf, M(dB, 0.022)), r_bulge, r_waist, ti, seg=48)
    fin.append(bead(k, S(Mf, M(dB, 0.029)), dB, r_bulge - 0.0006, weld))
    fin.append(bead(k, A(Mf, M(dB, 0.022)), dB, r_waist, weld))
    mid = A(Mf, M(dB, 0.060))
    hollow_end(k, fin, [A(Mf, M(dB, 0.021)), mid, OUT_B], [r_waist, 0.0375, R_OUT_B], ti, seg=48)
    overlay(k, fin, S(OUT_B, M(dB, 0.0065)), M(dB, -1), R_OUT_B - 0.00065, warm(1.0), seg=56, r_end=0.0375, length=0.0185)
    fin.append(bead(k, mid, dB, 0.0375, weld))
    fin.append(k.smooth(k.lathe(nm("lip"), [(R_OUT_B - WALL, 0), (R_OUT_B + 0.0016, 0), (R_OUT_B + 0.0016, 0.004),
                                           (R_OUT_B - 0.0003, 0.0065), (R_OUT_B - WALL, 0.0065)], OUT_B, M(dB, -1), hblue, 56)))
    # support tab under the megaphone
    Pb = A(Mf, M(dB, 0.008))
    tab_top = Pb[1] - 0.036 + 0.0025
    fin.append(k.box(nm("tab"), (Pb[0], tab_top - 0.005, Pb[2]), (0.104, 0.010, 0.022), steel, r=0.0012))
    # lambda sensor on the megaphone
    sd = N((0.55, 0.8, 0.1))
    sd = N(S(sd, M(dB, D(sd, dB))))
    hex_sensor(k, "lambda_sensor_b", A(A(Mf, M(dB, 0.045)), M(sd, 0.0355)), sd, steel, black, weld, fin)

    # ---------------- slip-joint springs
    for i, (Mp, a_) in {1: (M12, a1), 2: (M12, a2), 3: (M34, a3), 4: (M34, a4)}.items():
        host = c12 if i < 3 else fin
        J = S(Mp, M(a_, LEG - 0.006))
        sd = {1: M(e12, -1), 2: e12, 3: (1, 0, 0), 4: (1, 0, 0)}[i]
        spring_pair(k, pri[i], host, f"header_b_primary_{i}_slip_spring", J, a_, R_PRI, R_PRI + 0.0028, sd,
                    steel, spring_m, span=0.022)
    spring_pair(k, c12, fin, "header_b_secondary_slip_spring", A(Jt, M(h12, 0.008)), h12, R_SEC, R_SEC + 0.0028,
                (1, 0, 0), steel, spring_m, span=0.022)
    for i in (1, 2, 3, 4):
        k.join(f"header_b_primary_{i}", pri[i])
    k.join("header_b_collector_12", c12)
    k.join("header_b_final_collector", fin)

    # ---------------- purple wastegate, dump tube, gold valve, open screamer tip
    wg = wastegate(k, "wastegate_b", wg_base, (0, 1, 0), (0, 0, 1), (purple, steel, ablue, weld), s=1.0, port_len=0.012, flip=-1)
    vband(k, "wastegate_b_vband", wg_base, (0, 1, 0), 0.021, (-0.25, 0, -1), steel)
    port = wg["port"]
    r_d = 0.0115
    vz0, vz1 = 0.068, 0.122
    vy = 0.500
    dump = []
    flange_ring(k, dump, port, (0, 0, 1), r_d - 0.003, wg["port_r"] + 0.0035, 0.003, steel, seg=32)
    pipe(k, dump, [A(port, (0, 0, 0.0005)), (WG_X, port[1], 0.020), (WG_X, vy, 0.052), (WG_X, vy, vz0 + 0.004)],
         r_d, 0.020, ti, weld, zones=[(0.008, tint)] + warm(0.9)[1:])
    k.join("wastegate_b_dump_tube", dump)
    vband(k, "wastegate_b_dump_vband", port, (0, 0, 1), wg["port_r"] + 0.0035, (0, 1, 0), steel)
    for j, ang in enumerate((math.pi / 2, -math.pi / 2)):
        q = (port[0] + (wg["port_r"] + 0.0005) * math.cos(ang) * 0, port[1], port[2])
    # gold valve: inline body with hex ends and a solenoid can
    vc = (WG_X, vy, vz0)
    gv = [k.lathe(nm("gv"), [(0.0, 0.0), (0.0165, 0.0), (0.0165, 0.008), (0.014, 0.009), (0.0, 0.009)], vc, (0, 0, 1), gold, 6),
          k.smooth(k.lathe(nm("gv"), [(0.0, 0.009), (0.0185, 0.009), (0.020, 0.011), (0.020, 0.018), (0.0185, 0.019),
                                      (0.0185, 0.021), (0.020, 0.022), (0.020, 0.032), (0.0185, 0.033), (0.0185, 0.035),
                                      (0.020, 0.036), (0.020, 0.043), (0.0185, 0.045), (0.0, 0.045)], vc, (0, 0, 1), gold, 48)),
          k.lathe(nm("gv"), [(0.0, 0.045), (0.014, 0.045), (0.0165, 0.046), (0.0165, 0.054), (0.0, 0.054)], vc, (0, 0, 1), gold, 6)]
    # actuator tower on top
    tc = (WG_X, vy + 0.018, vz0 + 0.027)
    gv.append(k.smooth(k.lathe(nm("gv"), [(0.0, 0.0), (0.0105, 0.0), (0.0105, 0.004), (0.012, 0.005), (0.012, 0.022),
                                          (0.0105, 0.024), (0.0, 0.024)], tc, (0, 1, 0), gold, 32)))
    gvo = k.join("gold_valve_b_body", gv)
    k.bevel(gvo, 0.0004, 2, angle=40)
    capc = (tc[0], tc[1] + 0.024, tc[2])
    k.join("gold_valve_b_actuator_cap", [
        k.smooth(k.lathe(nm("gc"), [(0.0, 0.0), (0.0128, 0.0), (0.0128, 0.005), (0.010, 0.0065), (0.0, 0.0065)], capc, (0, 1, 0), ablue, 32)),
        k.lathe(nm("gc"), [(0.0, 0.0065), (0.0042, 0.0065), (0.0042, 0.011), (0.0, 0.011)], capc, (0, 1, 0), ablue, 6)])
    # screamer tip (open, hollow)
    tipw = [(WG_X, vy, vz1 - 0.004), (WG_X, vy, 0.150), (WG_X + 0.010, vy - 0.034, 0.176)]
    tpts, tj = route(tipw, 0.022)
    tip = []
    tip.append(k.tube(nm("tp"), tpts[:2], r_d, ti, seg=32, smooth_path=False))
    hollow_end(k, tip, tpts[1:], r_d, ti, wall=0.0018, seg=32)
    for p, t in tj:
        tip.append(bead(k, p, t, r_d, weld, h=0.001, w=0.0018))
    k.join("wastegate_b_screamer_tip", tip)

    # ---------------- support bracket: bolted flat on the block's deck rail (x = 0.170), bent flat bar down
    # to the tab under the megaphone
    arm_y1 = tab_top - 0.010
    arm_y0 = arm_y1 - 0.006
    zb = Pb[2]
    yk = (arm_y0 + arm_y1) / 2
    FOOT_Y0, FOOT_Y1 = 0.4795, 0.4975
    cl = [(0.173, FOOT_Y1), (0.173, 0.468), (0.250, yk), (Pb[0] + 0.056, yk)]
    left, right = [], []
    for i_, c_ in enumerate(cl):
        if i_ == 0:
            t_ = N((cl[1][0] - c_[0], cl[1][1] - c_[1], 0))
            nrm, sc = (-t_[1], t_[0]), 1.0
        elif i_ == len(cl) - 1:
            t_ = N((c_[0] - cl[i_ - 1][0], c_[1] - cl[i_ - 1][1], 0))
            nrm, sc = (-t_[1], t_[0]), 1.0
        else:
            ta = N((c_[0] - cl[i_ - 1][0], c_[1] - cl[i_ - 1][1], 0))
            tb = N((cl[i_ + 1][0] - c_[0], cl[i_ + 1][1] - c_[1], 0))
            na, nb = (-ta[1], ta[0]), (-tb[1], tb[0])
            mx, my = na[0] + nb[0], na[1] + nb[1]
            ml = math.hypot(mx, my)
            nrm = (mx / ml, my / ml)
            sc = 1.0 / (nrm[0] * na[0] + nrm[1] * na[1])
        left.append((c_[0] + nrm[0] * 0.003 * sc, c_[1] + nrm[1] * 0.003 * sc))
        right.append((c_[0] - nrm[0] * 0.003 * sc, c_[1] - nrm[1] * 0.003 * sc))
    poly = left + right[::-1]
    npl = len(poly)
    vs = [k.V(x_, y_, zb - 0.012) for x_, y_ in poly] + [k.V(x_, y_, zb + 0.012) for x_, y_ in poly]
    fs = [(j, (j + 1) % npl, npl + (j + 1) % npl, npl + j) for j in range(npl)]
    half = len(cl)
    for j in range(half - 1):                              # caps as quads along the bar (no concave n-gon)
        a_, b_, c2_, d_ = j, j + 1, npl - 2 - j, npl - 1 - j
        fs.append((a_, b_, c2_, d_))
        fs.append((npl + a_, npl + b_, npl + c2_, npl + d_))
    bar = k._new(nm("br"), vs, fs, steel)
    br = [bar, k.box(nm("br"), (0.173, (FOOT_Y0 + FOOT_Y1) / 2, zb), (0.006, FOOT_Y1 - FOOT_Y0, 0.036), steel)]
    bro = k.join("header_b_support_bracket", br)
    k.bevel(bro, 0.001, 2, angle=40)
    for j, dz in enumerate((-0.0095, 0.0095)):
        k.fasten(f"support_bracket_block_{j + 1}", (0.176, (FOOT_Y0 + FOOT_Y1) / 2, zb + dz), (-1, 0, 0), 0.006, 0.006, nut=False)
    for j, dx in enumerate((-0.043, 0.043)):
        k.fasten(f"support_bracket_tab_{j + 1}", (Pb[0] + dx, arm_y0, zb), (0, 1, 0), 0.006, 0.016, nut=True)
