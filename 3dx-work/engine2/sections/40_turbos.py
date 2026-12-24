"""Section 40_turbos — the four turbochargers T1..T4 (PARTS.md turbo table).

Per turbo: scroll compressor housing (cast alu) with inlet snout, ribs, outlet stub ending flat at E;
bladed compressor wheel + lock nut; centre cartridge (CHRA) with oil bosses; scroll turbine housing (cast iron)
with inlet neck + flat flange at F and outlet snout ending flat at O; two V-band clamps with T-bolts;
wastegate actuator (bracket, canister, rod, lever, boost hose); braided oil feed / drain lines with AN
fittings and banjos on the head face x = -0.160.  T2 also carries the purple external "wastegate_top".

Frame used below: for a turbo with wheel centre c and size s, a point is (dx, dy, a) -> engine
(c.x + dx, c.y + dy, c.z - a); "a" is the distance along the shaft toward the rear.
"""
import math

# ------------------------------------------------------------------ the turbo table (PARTS.md)
HEAD_X = -0.160        # head side face the oil banjos sit on
HEAD_REAR_Z = -0.270
NX, NZ = (-1, 0, 0), (0, 0, -1)
TURBOS = [
    dict(t="t1", orf=0.042, c=(-0.265, 0.630, 0.250), s=0.100, F=(-0.265, 0.530, 0.180), fr=0.030,
         E=(-0.230, 0.554, 0.300), O=(-0.265, 0.630, 0.145), act=135.0, d=0.004, lr=0.0035, la=0.30,
         feed_ang=60.0, drain_ang=-40.0, bj_f=((HEAD_X, 0.611, 0.220), NX), bj_d=((HEAD_X, 0.593, 0.220), NX), ds_f=(-0.5, 1.0, 0.0), ds_d=(-1.0, 0.3, 0.0),
         feed_pts=[(-0.182, 0.686, 0.220)], drain_pts=[], shield=(60.0, 126.0), relief=0.04),
    # T2/T3: the charge pipes from E2/E3 fill the inboard side of the cartridge gap, so both lines leave low
    # on the inboard side and run rearward to banjos behind those pipes.
    dict(t="t2", orf=0.034, c=(-0.270, 0.660, 0.020), s=0.075, F=(-0.270, 0.585, -0.033), fr=0.030,
         E=(-0.244, 0.603, 0.028), O=(-0.270, 0.660, -0.059), act=135.0, d=0.004, lr=0.0035, la=0.34,
         feed_ang=-25.0, drain_ang=-60.0,  # both banjos low on the head face (y 0.593), under the E2 collector elbow / low run
         # drain at z -0.020, feed at z -0.066: intake's low-run bracket (z -0.0505 ... -0.0325) stands between them
         bj_f=((HEAD_X, 0.593, -0.066), NX), bj_d=((HEAD_X, 0.593, -0.020), NX), ds_f=(-1.0, 0.12, 0.25), ds_d=(-1.0, 0.15, 0.1),
         feed_pts=[(-0.209, 0.618, -0.024), (-0.203, 0.603, -0.048)],
         drain_pts=[(-0.225, 0.603, -0.008), (-0.205, 0.598, -0.015)]),
    dict(t="t3", orf=0.042, c=(-0.275, 0.655, -0.190), s=0.090, F=(-0.275, 0.565, -0.253), fr=0.030,
         E=(-0.243, 0.587, -0.180), O=(-0.275, 0.655, -0.2845), act=135.0, d=0.004, lr=0.0035, la=0.33,
         feed_ang=-25.0, drain_ang=-60.0, # T3: the E3 pipe and the trunk bracket take the head side face, so the banjos sit on the head REAR face.
         bj_f=((-0.146, 0.606, HEAD_REAR_Z), NZ), bj_d=((-0.146, 0.588, HEAD_REAR_Z), NZ), ds_f=(-1.0, 0.08, 0.0), ds_d=(-1.0, -0.05, 0.0),
         feed_pts=[(-0.200, 0.612, -0.229), (-0.197, 0.607, -0.250), (-0.188, 0.6045, -0.2715)],
         drain_pts=[(-0.222, 0.586, -0.229), (-0.205, 0.584, -0.252), (-0.192, 0.586, -0.2715)], shield=(60.0, 126.0)),
    # T4: inboard is taken by the E4 coupler and the E2 low run, so both lines leave outboard and pass under T4.
    dict(t="t4", orf=0.022, c=(-0.200, 0.725, -0.080), s=0.050, F=(-0.200, 0.675, -0.115), fr=0.0225,
         E=(-0.182, 0.687, -0.075), O=(-0.200, 0.725, -0.1325), act=150.0, d=0.003, lr=0.0025, la=0.30,
         feed_ang=215.0, drain_ang=255.0, bj_f=((HEAD_X, 0.611, -0.088), NX), bj_d=((HEAD_X, 0.593, -0.088), NX), ds_f=(-1.0, 0.2, 0.0), ds_d=(-1.0, 0.35, 0.0),
         feed_pts=[(-0.231, 0.685, -0.094), (-0.229, 0.657, -0.091), (-0.219, 0.633, -0.089)],
         drain_pts=[(-0.212, 0.672, -0.091), (-0.209, 0.648, -0.089), (-0.199, 0.622, -0.088)], shield=(66.0, 138.0)),
]

# ------------------------------------------------------------------ proportions (in units of s)
A_CF = 0.12            # compressor housing rear face / backplate front face
FT = 0.04              # V-band flange thickness
R_CFL = 0.48           # compressor-side flange radius
A_TF = 0.46            # cartridge rear face / turbine housing front face
R_TFL = 0.56           # turbine-side flange radius
C_SCROLL_A = -0.14     # compressor scroll plane
C_R0, C_R1 = 0.035, 0.19   # compressor scroll tube radius small end -> outlet
OFT = 0.005            # outlet V-band flange thickness (the exhaust downpipe flange + clamp mate it at O)
T_SCROLL_A = 0.7575    # turbine scroll plane
SH_RI = 0.97           # heat shield inner radius (sheet stands off the 0.93 s turbine housing)
SH_BOLT_A = 0.79       # axial station of the heat-shield bolts
T_R0, T_R1 = 0.2225, 0.045 # turbine scroll tube radius inlet -> tail


def build(k):
    M = dict(
        alu=k.mat("cast_alu_silver", 0xC9CCD1, 0.4, 0.85),
        iron=k.mat("cast_turbine_iron", 0x8A7A66, 0.55, 0.8),
        chra=k.mat("cast_chra_iron", 0x6F6C68, 0.55, 0.7),
        steel=k.mat("brushed_steel", 0x8D9096, 0.4, 0.9),
        wheel=k.mat("brushed_wheel_alu", 0xDADCE0, 0.3, 0.9),
        purple=k.mat("anodized_purple", 0x8A3FD1, 0.35, 0.6),
        blue=k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        gold=k.mat("anodized_gold", 0xC9A227, 0.35, 0.8),
        rubber=k.mat("rubber_black", 0x151515, 0.8, 0.0),
        braid=k.mat("braid_line", 0x8F949A, 0.5, 0.7),
    )
    for cfg in TURBOS:
        _turbo(k, M, cfg)
    _wastegate_top(k, M, TURBOS[1])


# ====================================================================== helpers
def _unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v)


def _add(p, v, f=1.0):
    return (p[0] + v[0] * f, p[1] + v[1] * f, p[2] + v[2] * f)


def _lat(k, name, prof, origin, axis, mat, seg=72, bevel=0.0):
    ob = k.lathe(name, prof, origin, axis, mat, seg)
    if bevel > 0:
        k.bevel(ob, bevel, 2, angle=30)
    return k.smooth(ob)


def _vband(k, M, name, origin, axis, rf, s, a0, a1, psi_dir, tan_dir, d, depth=0.045, over=0.0025):
    """V-band clamp around a flange pair. origin/axis: the lathe axis; a0..a1: axial span of the two flanges
    measured from origin; rf: flange radius; psi_dir: unit radial vector where the T-bolt sits;
    tan_dir: unit tangent there (bolt axis). One clamp part + its T-bolt hardware."""
    tw = max(0.0015, 0.02 * s)
    ri, ro, rw, ch = rf - 0.0005, rf + over, rf - depth * s, 0.0008
    prof = [(rw, a0 - tw), (ro - ch, a0 - tw), (ro, a0 - tw + ch), (ro, a1 + tw - ch), (ro - ch, a1 + tw),
            (rw, a1 + tw), (rw, a1), (ri, a1), (ri, a0), (rw, a0)]
    ring = _lat(k, "_" + name + "_ring", prof, origin, axis, M["steel"], 72)
    am = 0.5 * (a0 + a1)
    rl = 1.1 * d
    pl = _add(_add(origin, axis, am), psi_dir, ro + 1.15 * d)
    pieces = [ring]
    for i, sg in enumerate((-1.0, 1.0)):
        p0, p1 = _add(pl, tan_dir, sg * 2.75 * d), _add(pl, tan_dir, sg * 1.0 * d)
        pieces.append(k.cyl(f"_{name}_lug{i}", p0, p1, rl, M["steel"], seg=24))
        q = _add(pl, tan_dir, sg * 1.875 * d)
        pieces.append(k.cyl(f"_{name}_foot{i}", _add(q, psi_dir, -(1.25 * d + 0.002)), q, 0.8 * d, M["steel"], seg=16))
    clamp = k.join(name, pieces)
    k.fasten(name, _add(pl, tan_dir, -2.75 * d), tan_dir, d, 5.5 * d, nut=True)
    return clamp


def _plate_z(k, name, discs, bars, z0, z1, mat):
    """Flat plate in an engine-z plane: union of discs [(x, y, r)] and straight bars [((x,y),(x,y), half_w)]."""
    t, zm = abs(z1 - z0), 0.5 * (z0 + z1)
    parts = []
    for i, (x, y, r) in enumerate(discs):
        parts.append(k.cyl(f"_{name}_d{i}", (x, y, z0), (x, y, z1), r, mat, seg=32))
    for i, (p, q, hw) in enumerate(bars):
        b = k.cyl(f"_{name}_b{i}", (p[0], p[1], zm), (q[0], q[1], zm), hw + t / 2, mat, seg=4)
        slab = k.box(f"_{name}_s{i}", ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, zm), (1.0, 1.0, t), mat)
        k.boolean(b, slab, "INTERSECT")
        parts.append(b)
    return k.join(name, parts)


def _line(k, M, name, pts, r):
    return k.tube(name, pts, r, M["braid"], seg=12)


def _banjo(k, M, name, base, n, stem_dir, lr, scale):
    """Banjo fitting on a flat face: base = point on the face, n = outward normal. Eye + banjo bolt head +
    hose stem (one part). Returns the eye centre."""
    re, w = 0.0065 * scale, 0.0095 * scale
    top = _add(base, n, w)
    cb = _add(base, n, w / 2)
    eye = k.cyl("_" + name + "_eye", base, top, re, M["steel"], seg=32)
    k.bevel(eye, 0.0006, 2)
    hd = k.lathe("_" + name + "_bolt", [(0, 0), (0.0046 * scale, 0), (0.0046 * scale, 0.003 * scale),
                                        (0.0036 * scale, 0.004 * scale), (0, 0.004 * scale)], top, n, M["steel"], 6)
    stem = k.cyl("_" + name + "_stem", cb, _add(cb, stem_dir, 0.017 * scale + 0.004), lr + 0.0012, M["blue"], seg=20)
    k.bevel(stem, 0.0004, 2)
    k.join(name, [eye, hd, stem])
    return cb


# ====================================================================== one turbo
def _turbo(k, M, cfg):
    t, c, s = cfg["t"], cfg["c"], cfg["s"]
    F, fr, E, O = cfg["F"], cfg["fr"], cfg["E"], cfg["O"]
    SH = (0, 0, -1)                       # shaft direction (toward the rear)

    def P(dx, dy, a):
        return (c[0] + dx * s, c[1] + dy * s, c[2] - a * s)

    def pol(rad, ang, a):
        th = math.radians(ang)
        return P(rad * math.cos(th), rad * math.sin(th), a)

    def rdir(ang):
        th = math.radians(ang)
        return (math.cos(th), math.sin(th), 0.0)

    def tdir(ang):
        th = math.radians(ang)
        return (-math.sin(th), math.cos(th), 0.0)

    def S(prof):                           # scale an (r, a) profile given in units of s
        return [(r * s, a * s) for r, a in prof]

    bw = 0.008 * s                         # general bevel width
    ex, ey, ea = (E[0] - c[0]) / s, (E[1] - c[1]) / s, (c[2] - E[2]) / s
    ao = (c[2] - O[2]) / s
    af = (c[2] - F[2]) / s
    fy = (F[1] - c[1]) / s

    # ---------------------------------------------------------------- compressor housing (one casting)
    core = _lat(k, f"_{t}_ch_core", S([
        (0.30, -0.50), (0.42, -0.50), (0.46, -0.485), (0.46, -0.45), (0.44, -0.43), (0.44, -0.34),
        (0.52, -0.30), (0.64, -0.26), (0.64, 0.03), (0.44, 0.03), (0.44, A_CF - FT), (R_CFL, A_CF - FT),
        (R_CFL, A_CF), (0.40, A_CF), (0.40, -0.06), (0.30, -0.20)]), c, SH, M["alu"], 96, bevel=bw)
    # keep-out for the charge pipe coupler: nothing of the turbo at x > E.x within 0.40 s of the stub axis
    cut = k.cyl(f"_{t}_ch_keepout", (E[0], E[1], E[2]), (E[0] + 1.5 * s, E[1], E[2]), 0.40 * s + 0.0006, M["alu"], seg=48)
    k.boolean(core, cut, "DIFFERENCE")
    k.smooth(core)
    pieces = [core]

    th_end = 235.0 if t == "t1" else 250.0
    pts, rad = [], []
    th = -20.0
    while th <= th_end + 1e-6:
        r = C_R0 + (C_R1 - C_R0) * (th + 20.0) / 270.0
        pts.append(pol(0.60 + r, th, C_SCROLL_A))
        rad.append(r * s)
        th += 15.0
    xe = ex - 0.17                        # tube ends inside the stub ring
    if t == "t1":                         # T1's outlet sweeps forward so E1 is at z = 0.300
        tail = [((-0.27, -0.72, -0.17), 0.19), ((-0.10, -0.755, -0.30), 0.22), ((0.04, ey, -0.43), 0.26),
                ((0.13, ey, ea + 0.005), 0.285), ((xe, ey, ea), 0.29)]
    else:
        tail = [((-0.08, ey, 0.5 * (C_SCROLL_A + ea)), 0.22), ((0.08, ey, ea), 0.26), ((xe, ey, ea), 0.29)]
    for p, r in tail:
        pts.append(P(*p))
        rad.append(r * s)
    scroll = k.tube(f"_{t}_ch_scroll", pts, rad, M["alu"], seg=32)
    pieces.append(scroll)
    # cast parting-line bead along the outer equator of the scroll
    bpts, th = [], 40.0
    while th <= th_end - 10.0 + 1e-6:
        r = C_R0 + (C_R1 - C_R0) * (th + 20.0) / 270.0
        bpts.append(pol(0.60 + 2 * r - 0.004, th, C_SCROLL_A))
        th += 10.0
    pieces.append(k.tube(f"_{t}_ch_parting", bpts, max(0.0009, 0.013 * s), M["alu"], seg=8))

    # outlet stub: a machined pipe end with hose bead, flat annular face exactly at E.x, facing +x
    L, ro = 0.22 * s, 0.30 * s
    ri = ro - max(0.002, 0.05 * s)
    stub = _lat(k, f"_{t}_ch_stub", [
        (0, 0), (ro - 0.02 * s, 0), (ro, 0.02 * s), (ro, L - 0.10 * s), (ro + 0.012 * s, L - 0.085 * s),
        (ro + 0.012 * s, L - 0.065 * s), (ro, L - 0.05 * s), (ro, L), (ri, L), (ri, 0.07 * s), (0, 0.07 * s)],
        (E[0] - L, E[1], E[2]), (1, 0, 0), M["alu"], 64)
    pieces.append(stub)

    # cast ribs between snout and front face
    for i in range(10):
        ang = 18.0 + 36.0 * i
        p1 = pol(0.63, ang, -0.255)
        dxr, dyr = (p1[0] - c[0]) / s, (p1[1] - c[1]) / s
        if dxr > ex - 0.12 and abs(dyr - ey) < 0.50:
            continue
        pieces.append(k.cyl(f"_{t}_ch_rib{i}", pol(0.44, ang, -0.345), p1, 0.032 * s, M["alu"], seg=4))

    # actuator bracket posts (flat rear faces at A_CF) and boost-signal barb
    act = cfg["act"]
    post_ang = (act - 9.0, act + 9.0)
    for i, pa in enumerate(post_ang):
        post = k.cyl(f"_{t}_ch_post{i}", pol(0.78, pa, -0.12), pol(0.78, pa, A_CF), 0.07 * s, M["alu"], seg=24)
        pieces.append(post)
    barb_ang = act - 35.0
    barb_r = max(0.0018, 0.03 * s)
    pieces.append(k.cyl(f"_{t}_ch_barb_boss", pol(0.80, barb_ang, -0.08), pol(0.97, barb_ang, -0.08), 0.06 * s, M["alu"], seg=20))
    pieces.append(k.cyl(f"_{t}_ch_barb", pol(0.95, barb_ang, -0.08), pol(1.09, barb_ang, -0.08), barb_r, M["alu"], seg=16))
    k.join(f"{t}_compressor_housing", pieces)

    # ---------------------------------------------------------------- compressor wheel + nut
    dl = 0.0005 / s
    hub = _lat(k, f"_{t}_cw_hub", S([(0, -0.30), (0.085, -0.30), (0.10, -0.22), (0.15, -0.10), (0.24, -0.01),
                                     (0.355, 0.07), (0.375, 0.085), (0.375, A_CF + dl), (0, A_CF + dl)]), c, SH, M["wheel"], 48)
    wparts = [hub]
    env_full = S([(0, -0.30), (0.26, -0.30), (0.28, -0.27), (0.28, -0.21), (0.375, -0.075), (0.38, 0.085), (0, 0.085)])
    env_split = S([(0, -0.16), (0.31, -0.16), (0.375, -0.075), (0.38, 0.085), (0, 0.085)])
    bt = max(0.0015, 0.022 * s)
    beta = math.radians(38.0)
    nb = 12
    for i in range(nb):
        ang = 360.0 * i / nb + 7.3
        u, tg = rdir(ang), tdir(ang)
        n = _unit((tg[0] * math.cos(beta), tg[1] * math.cos(beta), -math.sin(beta)))
        pc = pol(0.30, ang, -0.10)
        blade = k.cyl(f"_{t}_cw_bl{i}", _add(pc, n, -bt / 2), _add(pc, n, bt / 2), 1.2 * s, M["wheel"], seg=4)
        ax0 = P(0, 0, -0.10)
        lim = k.cyl(f"_{t}_cw_lim{i}", _add(ax0, u, 0.05 * s), _add(ax0, u, 0.9 * s), 3 * s, M["wheel"], seg=4)
        k.boolean(blade, lim, "INTERSECT")
        env = k.lathe(f"_{t}_cw_env{i}", env_full if i % 2 == 0 else env_split, c, SH, M["wheel"], 48)
        k.boolean(blade, env, "INTERSECT")
        wparts.append(blade)
    k.join(f"{t}_compressor_wheel", wparts)
    dn = 0.0004 / s
    nut = k.lathe(f"_{t}_cw_nut", S([(0, -0.345), (0.075, -0.345), (0.085, -0.335), (0.085, -0.30 + dn), (0, -0.30 + dn)]),
                  c, SH, M["steel"], 6)
    tip = k.cyl(f"_{t}_cw_tip", P(0, 0, -0.365), P(0, 0, -0.33), 0.035 * s, M["steel"], seg=16)
    k.join(f"{t}_compressor_wheel_locknut", [nut, tip])

    # ---------------------------------------------------------------- centre cartridge (CHRA)
    la = cfg["la"]
    feed_ang, drain_ang = cfg["feed_ang"], cfg["drain_ang"]
    body = _lat(k, f"_{t}_chra_body", S([
        (0, A_CF), (R_CFL, A_CF), (R_CFL, A_CF + FT), (0.43, A_CF + FT), (0.43, 0.195), (0.38, 0.215), (0.38, 0.245),
        (0.31, 0.26), (0.31, 0.34), (0.38, 0.355), (0.38, 0.375), (0.50, 0.385), (0.50, A_TF - FT),
        (R_TFL, A_TF - FT), (R_TFL, A_TF), (0, A_TF)]), c, SH, M["chra"], 96, bevel=bw)
    cparts = [body]
    for nm, ang in (("feed", feed_ang), ("drain", drain_ang)):
        cparts.append(k.cyl(f"_{t}_chra_{nm}_boss", pol(0.15, ang, la), pol(0.44, ang, la), 0.07 * s, M["chra"], seg=24))
    for i, ang in enumerate((150.0, 250.0, 330.0)):      # webs between the bearing housing and its flanges
        cparts.append(k.cyl(f"_{t}_chra_web{i}", pol(0.345, ang, 0.225), pol(0.345, ang, 0.37), 0.045 * s, M["chra"], seg=4))
    wp_ang = 180.0 if t != "t4" else 100.0               # water-jacket plug boss
    cparts.append(k.cyl(f"_{t}_chra_plug_boss", pol(0.15, wp_ang, 0.30), pol(0.40, wp_ang, 0.30), 0.06 * s, M["chra"], seg=20))
    k.join(f"{t}_centre_cartridge", cparts)
    hx = max(0.0026, 0.045 * s)
    _lat(k, f"{t}_cartridge_water_plug", [(0, 0), (hx, 0), (hx, 0.045 * s), (0.75 * hx, 0.06 * s), (0, 0.06 * s)],
         pol(0.40 - 0.0005 / s, wp_ang, 0.30), rdir(wp_ang), M["gold"], 6)

    # ---------------------------------------------------------------- turbine housing (one casting)
    tcore = _lat(k, f"_{t}_th_core", S([
        (0, A_TF), (R_TFL, A_TF), (R_TFL, A_TF + FT), (0.50, A_TF + FT), (0.50, 0.535), (0.52, 0.545), (0.52, 0.90),
        (0.44, 0.93), (0.38, 0.95), (0.38, ao - OFT / s), (cfg["orf"] / s, ao - OFT / s), (cfg["orf"] / s, ao), (0.30, ao), (0.30, 0.80), (0, 0.74)]), c, SH, M["iron"], 96, bevel=bw)
    tparts = [tcore]
    rn = min(fr - 0.004, 0.30 * s)
    pts = [(F[0], F[1] + 0.003, F[2]), P(0.0, fy + 0.13, af), P(0.06, -0.775, 0.5 * (af + T_SCROLL_A))]
    rad = [rn, rn, 0.5 * (rn + 0.2225 * s)]
    th = -75.0
    while th <= 250.0 + 1e-6:
        r = T_R0 + (T_R1 - T_R0) * max(0.0, th + 60.0) / 310.0
        if th < -25.0:                     # throat relief (T1: exhaust runner 1 passes just under the scroll entry)
            r -= cfg.get("relief", 0.0) * min(1.0, (-25.0 - th) / 35.0)
        pts.append(pol(0.485 + r, th, T_SCROLL_A))
        rad.append(r * s)
        th += 15.0
    tscroll = k.tube(f"_{t}_th_scroll", pts, rad, M["iron"], seg=32)
    k.displace_noise(tscroll, 0.00035, 0.006, seed=int(t[1]))
    k.smooth(tscroll)
    tparts.append(tscroll)
    # cast parting-line bead along the outer equator of the turbine scroll
    bpts, th = [], -45.0
    while th <= 240.0 + 1e-6:
        r = T_R0 + (T_R1 - T_R0) * max(0.0, th + 60.0) / 310.0
        bpts.append(pol(0.485 + 2 * r - 0.006, th, T_SCROLL_A))
        th += 10.0
    tparts.append(k.tube(f"_{t}_th_parting", bpts, max(0.001, 0.016 * s), M["iron"], seg=8))
    # heat-shield standoff bosses
    sh = cfg.get("shield")
    sbd = max(0.003, 0.04 * s)
    sh_ang = []
    if sh:
        sh_ang = [sh[0] + 0.22 * (sh[1] - sh[0]), sh[0] + 0.78 * (sh[1] - sh[0])]
        for i, ang in enumerate(sh_ang):
            tparts.append(k.cyl(f"_{t}_th_shield_boss{i}", pol(0.58, ang, SH_BOLT_A), pol(SH_RI - 0.005, ang, SH_BOLT_A), 1.5 * sbd, M["iron"], r2=1.15 * sbd, seg=24))
    rb = fr - 0.009
    tparts.append(_lat(k, f"_{t}_th_flange", [(0, 0.006), (rb, 0.006), (rb, 0), (fr, 0), (fr, 0.007), (fr - 0.001, 0.008), (0, 0.008)],
                       F, (0, 1, 0), M["iron"], 64))
    # exducer hub visible down the outlet
    tparts.append(_lat(k, f"_{t}_th_exducer", S([(0, 0.72), (0.16, 0.74), (0.13, 0.86), (0.05, 0.93), (0, 0.94)]), c, SH, M["steel"], 32))
    # wastegate lever pivot boss
    piv = pol(0.72, act, 0.80)
    tg = tdir(act)
    tparts.append(k.cyl(f"_{t}_th_pivot_boss", _add(piv, tg, -0.10 * s), _add(piv, tg, 0.07 * s), 0.065 * s, M["iron"], seg=24))
    # EGT probe boss on the fat part of the scroll (flat top)
    eg_ang = -20.0
    eg_r = 0.485 + 2 * (T_R0 + (T_R1 - T_R0) * (eg_ang + 60.0) / 310.0)
    tparts.append(k.cyl(f"_{t}_th_egt_boss", pol(eg_r - 0.10, eg_ang, T_SCROLL_A), pol(eg_r + 0.03, eg_ang, T_SCROLL_A), 0.065 * s, M["iron"], seg=20))
    if t == "t2":                          # machined pad + flange for the external wastegate
        tparts.append(_lat(k, "_t2_th_wg_pad", [(0, 0), (WG_PAD_R, 0), (WG_PAD_R, WG_Y0 - 0.003 - WG_PAD_Y), (WG_FL_R, WG_Y0 - 0.003 - WG_PAD_Y),
                                                (WG_FL_R, WG_Y0 - WG_PAD_Y), (0, WG_Y0 - WG_PAD_Y)], (WG_X, WG_PAD_Y, WG_Z), (0, 1, 0), M["iron"], 48))
    k.join(f"{t}_turbine_housing", tparts)
    _lat(k, f"{t}_egt_probe_plug", [(0, 0), (hx, 0), (hx, 0.05 * s), (0.6 * hx, 0.065 * s), (0.6 * hx, 0.11 * s), (0, 0.11 * s)],
         pol(eg_r + 0.03 - 0.0005 / s, eg_ang, T_SCROLL_A), rdir(eg_ang), M["steel"], 6)

    # ---------------------------------------------------------------- stamped heat shield over the turbine housing
    if sh:
        tsh = max(0.0016, 0.02 * s) / s
        ro_, ri_ = SH_RI + tsh, SH_RI
        a0, a1 = 0.52, 0.93
        skin = k.lathe(f"_{t}_hs_skin", S([
            (0.76, a0), (ro_ - 0.01, a0), (ro_, a0 + 0.01), (ro_, 0.585), (ro_ + 0.016, 0.60), (ro_ + 0.016, 0.635), (ro_, 0.65),
            (ro_, a1 - 0.012), (ro_ + 0.014, a1), (ro_ + 0.014 - tsh, a1), (ri_, a1 - 0.012 - 0.3 * tsh), (ri_, 0.65), (ri_ + 0.016, 0.635), (ri_ + 0.016, 0.60), (ri_, 0.585),
            (ri_, a0 + tsh), (0.76, a0 + tsh)]), c, SH, M["steel"], 96)
        for i, (ang, sg) in enumerate(((sh[0], 1.0), (sh[1], -1.0))):   # trim to the angular span
            n = tdir(ang)
            n = (n[0] * sg, n[1] * sg, 0.0)
            slab = k.cyl(f"_{t}_hs_trim{i}", P(0, 0, 0.3), _add(P(0, 0, 0.3), n, 2.0 * s), 4 * s, M["steel"], seg=4)
            k.boolean(skin, slab, "INTERSECT")
        hs = [skin]
        for i, ang in enumerate(sh_ang):       # flat bolt pads pressed into the sheet
            hs.append(k.cyl(f"_{t}_hs_pad{i}", pol(SH_RI - 0.005, ang, SH_BOLT_A), pol(ro_ + 0.008, ang, SH_BOLT_A), 1.45 * sbd, M["steel"], seg=24))
        shield = k.join(f"{t}_turbine_heat_shield", hs)
        k.smooth(shield)
        for i, ang in enumerate(sh_ang):
            u = rdir(ang)
            k.fasten(f"{t}_heat_shield_{i}", pol(ro_ + 0.008, ang, SH_BOLT_A), (-u[0], -u[1], 0.0), sbd, (tsh + 0.013) * s, nut=False, thread=1.6 * sbd)

    # ---------------------------------------------------------------- V-band clamps
    d = cfg["d"]
    _vband(k, M, f"{t}_compressor_vband", c, SH, R_CFL * s, s, (A_CF - FT) * s, (A_CF + FT) * s, rdir(95.0), tdir(95.0), d, depth=0.035, over=0.04 * s)
    _vband(k, M, f"{t}_turbine_vband", c, SH, R_TFL * s, s, (A_TF - FT) * s, (A_TF + FT) * s, rdir(110.0), tdir(110.0), d, over=max(0.0025, 0.045 * s))

    # ---------------------------------------------------------------- wastegate actuator
    tb = max(0.002, 0.025 * s)             # bracket thickness
    zf, zr = c[2] - A_CF * s, c[2] - A_CF * s - tb
    can_c = pol(1.08, act, A_CF)
    pp = [pol(0.78, pa, A_CF) for pa in post_ang]
    _plate_z(k, f"{t}_actuator_bracket",
             [(pp[0][0], pp[0][1], 0.09 * s), (pp[1][0], pp[1][1], 0.09 * s), (can_c[0], can_c[1], 0.15 * s)],
             [((pp[0][0], pp[0][1]), (can_c[0], can_c[1]), 0.06 * s), ((pp[1][0], pp[1][1]), (can_c[0], can_c[1]), 0.06 * s),
              ((pp[0][0], pp[0][1]), (pp[1][0], pp[1][1]), 0.05 * s)], zf, zr, M["steel"])
    bd = max(0.003, 0.05 * s)
    for i in range(2):
        k.fasten(f"{t}_actuator_bracket_{i}", (pp[i][0], pp[i][1], zr), (0, 0, 1), bd, tb, nut=False, thread=1.5 * bd)
    co = (can_c[0], can_c[1], zr)
    can_a = k.lathe(f"_{t}_can_front", S([(0, 0), (0.13, 0), (0.17, 0.02), (0.18, 0.10), (0.20, 0.11), (0.20, 0.13), (0, 0.13)]),
                    co, SH, M["steel"], 48)
    can_b = k.lathe(f"_{t}_can_rear", S([(0, 0.125), (0.20, 0.125), (0.20, 0.14), (0.18, 0.15), (0.17, 0.22), (0.12, 0.26), (0.06, 0.27),
                                         (0.06, 0.30), (0, 0.30)]), co, SH, M["blue"], 48)
    tq = (-tdir(act)[0], -tdir(act)[1], 0.0)             # toward smaller angles (toward the top)
    cbp = (co[0], co[1], co[2] - 0.065 * s)
    can_barb = k.cyl(f"_{t}_can_barb", _add(cbp, tq, 0.12 * s), _add(cbp, tq, 0.31 * s), barb_r, M["steel"], seg=16)
    can = k.join(f"{t}_actuator_canister", [can_a, can_b, can_barb])
    k.smooth(can)
    # boost hose from the compressor barb to the canister
    hr = barb_r + 0.0008
    h0 = pol(1.00, barb_ang, -0.08)
    h1 = pol(1.16, barb_ang, -0.06)
    h3 = _add(cbp, tq, 0.22 * s)
    h2 = _add(_add(cbp, tq, 0.42 * s), rdir(act), 0.04 * s)
    k.tube(f"{t}_actuator_boost_hose", [h0, h1, h2, h3], hr, M["rubber"], seg=12)
    cw = max(0.002, 0.035 * s)
    for i, (pc_, ax_) in enumerate(((pol(1.03, barb_ang, -0.08), rdir(barb_ang)), (_add(cbp, tq, 0.25 * s), tq))):
        _lat(k, f"{t}_boost_hose_clamp_{i}", [(hr - 0.0004, 0), (hr + 0.0007, 0), (hr + 0.0007, cw), (hr - 0.0004, cw)], pc_, ax_, M["steel"], 24)
    # rod, lever
    rr = max(0.0012, 0.022 * s)
    eye_c = pol(1.08, act, 0.80)
    rod_end = pol(1.08, act, 0.80 - 0.04 + 0.0006 / s)
    rod = k.cyl(f"_{t}_rod", (co[0], co[1], co[2] - 0.295 * s), rod_end, rr, M["steel"], seg=16)
    jam = k.lathe(f"_{t}_rod_jam", [(0, 0), (2.0 * rr, 0), (2.0 * rr, 0.05 * s), (0, 0.05 * s)], pol(1.08, act, 0.64), SH, M["steel"], 6)
    k.join(f"{t}_actuator_rod", [rod, jam])
    hubp0, hubp1 = _add(piv, tg, 0.07 * s), _add(piv, tg, 0.13 * s)
    lhub = k.cyl(f"_{t}_lev_hub", hubp0, hubp1, 0.055 * s, M["steel"], seg=24)
    lbar = k.cyl(f"_{t}_lev_bar", _add(piv, tg, 0.10 * s), _add(eye_c, tg, 0.10 * s), 0.03 * s, M["steel"], seg=12)
    leye = k.cyl(f"_{t}_lev_eye", _add(eye_c, tg, -0.05 * s), _add(eye_c, tg, 0.13 * s), 0.04 * s, M["steel"], seg=20)
    k.join(f"{t}_wastegate_lever", [lhub, lbar, leye])

    # ---------------------------------------------------------------- oil feed / drain: fittings, braided lines, banjos
    lr = cfg["lr"]
    sc = 1.0 if t != "t4" else 0.85
    hxr = max(0.003, 0.05 * s)
    ends = {}
    for nm, ang in (("feed", feed_ang), ("drain", drain_ang)):
        u = rdir(ang)
        fit = k.lathe(f"_{t}_{nm}_hex", [(0, 0), (hxr, 0), (hxr, 0.07 * s), (0.7 * hxr, 0.085 * s), (0, 0.085 * s)],
                      pol(0.44 - 0.0005 / s, ang, la), u, M["blue"], 6)
        col = k.cyl(f"_{t}_{nm}_collar", pol(0.50, ang, la), pol(0.62, ang, la), lr + 0.0012, M["blue"], seg=20)
        k.join(f"{t}_oil_{nm}_fitting", [fit, col])
        ends[nm] = (pol(0.52, ang, la), pol(0.72, ang, la))
    ds_f, ds_d = _unit(cfg["ds_f"]), _unit(cfg["ds_d"])
    cb_f = _banjo(k, M, f"{t}_oil_feed_banjo", cfg["bj_f"][0], cfg["bj_f"][1], ds_f, lr, sc)
    cb_d = _banjo(k, M, f"{t}_oil_drain_banjo", cfg["bj_d"][0], cfg["bj_d"][1], ds_d, lr, sc)
    f0, f1 = ends["feed"]
    d0, d1 = ends["drain"]
    fpts = [f0, f1] + cfg["feed_pts"] + [_add(cb_f, ds_f, 0.028), _add(cb_f, ds_f, 0.008)]
    dpts = [d0, d1] + cfg["drain_pts"] + [_add(cb_d, ds_d, 0.028), _add(cb_d, ds_d, 0.008)]
    _line(k, M, f"{t}_oil_feed_line", fpts, lr)
    _line(k, M, f"{t}_oil_drain_line", dpts, lr)


# ====================================================================== external wastegate on T2 (purple)
WG_X, WG_Z = -0.245, -0.033
WG_PAD_Y = 0.692          # pad starts inside the turbine housing
WG_PAD_R, WG_FL_R = 0.011, 0.0135
WG_Y0 = 0.722             # pad top / valve body bottom
WG_TOP = 0.800


def _wastegate_top(k, M, cfg):
    o = (WG_X, WG_Y0, WG_Z)
    UP = (0, 1, 0)
    # valve body (steel): bottom flange, waist, top flange
    k.bevel(k.lathe("wastegate_top_valve_body", [(0, 0), (WG_FL_R, 0), (WG_FL_R, 0.003), (0.0112, 0.0045), (0.0112, 0.0155),
                                                 (0.0155, 0.017), (0.0155, 0.020), (0, 0.020)], o, UP, M["steel"], 48), 0.0004, 2)
    # V-band between the pad on the turbine housing and the valve body
    _vband(k, M, "wastegate_top_vband", o, UP, WG_FL_R, 0.03, -0.003, 0.003, (-1, 0, 0), (0, 0, 1), 0.0025)
    # purple actuator body with cooling grooves
    y1 = 0.020
    prof = [(0, y1), (0.0155, y1), (0.0155, y1 + 0.003), (0.0145, y1 + 0.004)]
    yy = y1 + 0.006
    for _ in range(4):
        prof += [(0.0145, yy), (0.0128, yy + 0.0012), (0.0128, yy + 0.0030), (0.0145, yy + 0.0042)]
        yy += 0.0058
    y2 = 0.054
    prof += [(0.0145, y2 - 0.005), (0.017, y2 - 0.004), (0.017, y2), (0, y2)]
    body = k.lathe("_wg_body", prof, o, UP, M["purple"], 64)
    k.bevel(body, 0.0003, 2)
    port = k.cyl("_wg_port_boss", (WG_X - 0.010, WG_Y0 + 0.012 + y1, WG_Z), (WG_X - 0.0155, WG_Y0 + 0.012 + y1, WG_Z), 0.0036, M["purple"], seg=20)
    k.smooth(k.join("wastegate_top_body", [body, port]))
    # cap: flange + dome, top exactly at WG_TOP
    h = WG_TOP - WG_Y0
    cap = k.lathe("wastegate_top_cap", [(0, y2), (0.017, y2), (0.017, y2 + 0.0035), (0.0112, y2 + 0.0035), (0.0112, y2 + 0.012),
                                        (0.0102, y2 + 0.0175), (0.0075, y2 + 0.0215), (0.0035, h - 0.0006), (0, h)], o, UP, M["purple"], 64)
    k.bevel(cap, 0.0003, 2)
    k.smooth(cap)
    seat_y = WG_Y0 + y2 + 0.0035
    for i in range(6):
        a = math.radians(30 + 60 * i)
        k.fasten(f"wastegate_top_cap_{i}", (WG_X + 0.0142 * math.cos(a), seat_y, WG_Z + 0.0142 * math.sin(a)), (0, -1, 0),
                 0.0025, 0.0035, nut=False, thread=0.004)
    # signal port fitting on the body (gold)
    _lat(k, "wastegate_top_signal_fitting", [(0, 0), (0.003, 0), (0.003, 0.004), (0.0018, 0.005), (0.0018, 0.0085), (0, 0.0085)],
         (WG_X - 0.0155 + 0.0004, WG_Y0 + 0.012 + y1, WG_Z), (-1, 0, 0), M["gold"], 6)
