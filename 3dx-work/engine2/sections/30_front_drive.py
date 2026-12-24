"""Section 30_front_drive — accessory drive in front of the timing cover plane z = 0.315.

Engine coordinates (x right, y up, z front), metres.  Layout (front view, x-y):
  crank damper (0, .25) r .085        · alternator (0.243, .33) + pulley       · back-side idler (0.175, .43)
  pump/cam pulley (0.105, .50) r .055 · water pump (0, .415) driven by belt back · left pulley (-0.098, .50)
  spring tensioner (-0.112, .37) on an arm pivoting at (-0.052, .362)
  electric A/C compressor (-0.235, .40) bolted to the -x block side (no belt: see note at the bottom).
z stack: cover face .315 | back layer (brackets, hub flanges) .315-.326 | belt .328-.348 | arms/bolt heads in front.
"""
import math

# ----------------------------------------------------------------------------- datums
Z0 = 0.315                    # timing cover front face
BZ0, BZ1 = 0.328, 0.356       # belt plane (8-rib belt, 28 mm: widened forward from the 20 mm in PARTS.md)
RZ0, RZ1 = 0.326, 0.358       # pulley rims
NRIB = 8
PITCH = (BZ1 - BZ0) / NRIB
TB, HR = 0.0032, 0.0020       # belt body thickness, rib depth
GROOVE = 0.0021               # pulley groove depth
LAND, FLOOR = 0.0004, 0.0003  # half widths of groove land / groove floor
GAP = 0.0001                  # running gap belt <-> pulley (counts as touching at 0.2 mm tolerance)

CRANK = (0.0, 0.25)
ALT = (0.243, 0.33)
IDLER = (0.175, 0.43)
PUMP = (0.105, 0.50)
WP = (0.0, 0.415)
LEFT = (-0.090, 0.495)
TENS = (-0.112, 0.370)
TPIV = (-0.052, 0.362)
AC = (-0.235, 0.40)

R_CRANK, R_ALT, R_PUMP, R_LEFT = 0.083, 0.0285, 0.060, 0.054   # rib-land radii (lips +2 mm)
R_WP, R_IDLER, R_TENS = 0.045, 0.026, 0.026                      # smooth back-side radii

BLOCK_X = 0.170               # block side faces at +-0.170

ALT_PIVOT = (ALT[0] + 0.078 * math.cos(math.radians(255)), ALT[1] + 0.078 * math.sin(math.radians(255)))
ALT_EAR = (ALT[0] + 0.0765 * math.cos(math.radians(105)), ALT[1] + 0.0765 * math.sin(math.radians(105)))
ALT_TOP = (0.2145, 0.4005)    # rear-housing top ear, held by the upper stay on the block's accessory pad


def build(k):
    V = k.V
    silver = k.mat("cast_alu_silver", 0xC9CCD1, 0.4, 0.85)
    steel = k.mat("brushed_steel", 0x8D9096, 0.4, 0.9)
    dark = k.mat("brushed_dark_steel", 0x4A4D52, 0.45, 0.9)
    purple = k.mat("anodized_purple", 0x8A3FD1, 0.35, 0.6)
    blue = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6)
    gold = k.mat("anodized_gold", 0xC9A227, 0.35, 0.8)
    rubber = k.mat("rubber_black", 0x151515, 0.8, 0.0)
    poly = k.mat("cast_black_polymer", 0x1E1F22, 0.6, 0.0)
    copper = k.mat("brushed_copper_winding", 0xB87333, 0.35, 0.9)
    orange = k.mat("cast_orange_connector", 0xE8641B, 0.55, 0.0)

    # ------------------------------------------------------------------------- helpers
    def pol(c, r, deg):
        a = math.radians(deg)
        return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))

    def arc(c, r, a0, a1, n=24):
        return [pol(c, r, a0 + (a1 - a0) * i / n) for i in range(n + 1)]

    def hull(circles, n=40):
        """Convex outline around discs [(x, y, r), ...] (r = 0 gives a sharp point)."""
        pts = []
        for (x, y, r) in circles:
            if r <= 0:
                pts.append((x, y))
            else:
                pts += [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        pts = sorted(set(pts))

        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lo, up = [], []
        for p in pts:
            while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 1e-14:
                lo.pop()
            lo.append(p)
        for p in reversed(pts):
            while len(up) >= 2 and cross(up[-2], up[-1], p) <= 1e-14:
                up.pop()
            up.append(p)
        return lo[:-1] + up[:-1]

    def prism(name, pts, a0, a1, m, axis="z"):
        """Extrude a 2D outline. axis 'z': pts (x, y); axis 'x': pts (z, y); axis 'y': pts (x, z)."""
        conv = {"z": lambda p, w: V(p[0], p[1], w), "x": lambda p, w: V(w, p[1], p[0]),
                "y": lambda p, w: V(p[0], w, p[1])}[axis]
        n = len(pts)
        vs = [conv(p, a0) for p in pts] + [conv(p, a1) for p in pts]
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        fs += [tuple(range(n)), tuple(range(n, 2 * n))]
        return k._new(name, vs, fs, m)

    def sector(c, r0, r1, a0, a1, n=10):
        return arc(c, r1, a0, a1, n) + arc(c, r0, a1, a0, n)

    def zl(name, prof, c, m, seg=96):
        return k.lathe(name, prof, (c[0], c[1], 0.0), (0, 0, 1), m, seg)

    def ribs(ro):
        """Outer profile of a poly-V rim, z rising: lip, NRIB grooves, lip."""
        lip, rv = ro + 0.002, ro - GROOVE
        p = [(lip, RZ0 + 0.0005), (lip, BZ0 - 0.0006), (ro, BZ0 - 0.0002)]
        for i in range(NRIB):
            zc = BZ0 + PITCH * (i + 0.5)
            p += [(ro, zc - PITCH / 2 + LAND), (rv, zc - FLOOR), (rv, zc + FLOOR), (ro, zc + PITCH / 2 - LAND)]
        p += [(ro, BZ1 + 0.0002), (lip, BZ1 + 0.0006), (lip, RZ1 - 0.0005)]
        return p

    def flat_rim(rs, z0=RZ0, z1=RZ1, lips=True):
        if not lips:
            return [(rs - 0.0006, z0), (rs, z0 + 0.0006), (rs, z1 - 0.0006), (rs - 0.0006, z1)]
        lip = rs + 0.002
        return [(lip - 0.0005, z0), (lip, z0 + 0.0005), (lip, BZ0 - 0.0008), (rs, BZ0 - 0.0004),
                (rs, BZ1 + 0.0004), (lip, BZ1 + 0.0008), (lip, z1 - 0.0005), (lip - 0.0005, z1)]

    def cut(ob, cutters):
        c = cutters[0] if len(cutters) == 1 else k.join("_cut_" + ob.name, cutters)
        return k.boolean(ob, c, "DIFFERENCE")

    def union(ob, others):
        for o in others:
            k.boolean(ob, o, "UNION")
        return ob

    def clean(ob):
        bm = k.bmesh.new()
        bm.from_mesh(ob.data)
        k.bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
        k.bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
        bm.to_mesh(ob.data)
        bm.free()
        return ob

    def F(name, seat, d, grip, direction=(0, 0, -1), **kw):
        return k.fasten(name, seat, direction, d, grip, **kw)

    # ========================================================================= crank damper
    c = CRANK
    hub = zl("crank_damper_hub", [
        (0, Z0), (0.024, Z0), (0.024, 0.3305), (0.0525, 0.3305), (0.0525, 0.3285), (0.0575, 0.3285),
        (0.0575, 0.3555), (0.0530, 0.3555), (0.0515, 0.3385), (0.035, 0.3385), (0.032, 0.3415),
        (0.032, 0.3542), (0.0312, 0.355), (0, 0.355)], c, silver, 128)
    cut(hub, [k.bevel(prism(f"_cw{i}", sector(c, 0.0365, 0.0485, 90 + 72 * i - 24, 90 + 72 * i + 24), 0.320, 0.345, silver),
                      0.003, 3) for i in range(5)])
    k.bevel(hub, 0.0007, 2, angle=40)
    zl("crank_damper_rubber", [(0.0572, 0.3300), (0.0633, 0.3300), (0.0633, 0.3540), (0.0572, 0.3540)], c, rubber, 128)
    ring = zl("crank_damper_ring", [(0.063, 0.3285), (0.066, RZ0), (0.084, RZ0)] + ribs(R_CRANK) +
              [(0.084, RZ1), (0.0765, RZ1), (0.0755, RZ1 - 0.0012), (0.0700, RZ1 - 0.0012), (0.0690, RZ1), (0.066, RZ1), (0.063, RZ1 - 0.0025)],
              c, steel, 128)
    marks = [prism(f"_tm{i}", [pol(c, 0.0800 if i != 3 else 0.0772, 40 + 4 * (i - 3) - 0.4),
                               pol(c, 0.0860, 40 + 4 * (i - 3) - 0.4), pol(c, 0.0860, 40 + 4 * (i - 3) + 0.4),
                               pol(c, 0.0800 if i != 3 else 0.0772, 40 + 4 * (i - 3) + 0.4)], RZ1 - 0.0008, RZ1 + 0.002, steel)
             for i in range(7)]
    marks += [k.cyl(f"_bal{i}", (*pol(c, 0.0728, a), RZ1 - 0.0045), (*pol(c, 0.0728, a), RZ1 + 0.002), 0.0024, steel, seg=20)
              for i, a in enumerate((205, 216, 227, 300))]
    cut(ring, marks)
    F("crank_center", (c[0], c[1], 0.355), 0.016, 0.012, nut=False)
    for i in range(6):
        p = pol(c, 0.0245, 30 + 60 * i)
        F(f"crank_damper_{i + 1}", (p[0], p[1], 0.355), 0.006, 0.010, nut=False)

    # timing pointer on the cover, pointing at the degree marks
    tp = prism("timing_pointer", hull([(*pol(c, 0.103, 33), 0.008), (*pol(c, 0.118, 44), 0.006)]), Z0, 0.319, steel)
    finger = prism("_tp_f", [pol(c, 0.0965, 37.6), pol(c, 0.1005, 37.6), pol(c, 0.1005, 42.4), pol(c, 0.0965, 42.4)],
                   Z0, 0.3565, steel)
    tip = prism("_tp_t", [pol(c, 0.0872, 40), pol(c, 0.098, 38.1), pol(c, 0.098, 41.9)], 0.3535, 0.3564, steel)
    union(tp, [finger, tip])
    k.bevel(tp, 0.0004, 1)
    p = pol(c, 0.103, 33)
    F("timing_pointer", (p[0], p[1], 0.319), 0.006, 0.004, nut=False)

    # crank position sensor reading the damper edge
    s0, s1, s2 = pol(c, 0.0935, 12), pol(c, 0.112, 12), pol(c, 0.106, 23)
    sens = prism("crank_sensor", hull([(s0[0], s0[1], 0.006), (s1[0], s1[1], 0.0075)]), Z0, 0.3285, poly)
    sflange = prism("_cs_flange", hull([(s1[0], s1[1], 0.0075), (s2[0], s2[1], 0.0078)]), Z0, 0.321, poly)
    splug = prism("_cs_plug", hull([(*pol(c, 0.118, 9), 0.0045), (*pol(c, 0.132, 4), 0.0045)]), 0.3165, 0.3275, poly)
    union(sens, [sflange, splug])
    k.bevel(sens, 0.0008, 2, angle=40)
    F("crank_sensor", (s2[0], s2[1], 0.321), 0.006, 0.006, nut=False)

    # ========================================================================= pump / cam pulley (+x, purple hub)
    c = PUMP
    zl("pump_pulley_hub", [(0, Z0), (0.017, Z0), (0.017, 0.3225), (0.0515, 0.3225), (0.052, 0.323), (0.052, 0.3255),
                           (0.0515, 0.326), (0.024, 0.326), (0.024, 0.332), (0.0085, 0.332), (0.0085, 0.3490),
                           (0.0075, 0.3500), (0, 0.3500)], c, purple)
    pp = zl("pump_pulley", [(0.0085, 0.332), (0.055, 0.332), (0.055, RZ0), (0.061, RZ0)] + ribs(R_PUMP) +
            [(0.061, RZ1), (0.0560, RZ1), (0.0545, 0.338), (0.027, 0.338), (0.0255, 0.3455), (0.0105, 0.3455),
             (0.0085, 0.3440)], c, silver)
    cut(pp, [k.bevel(prism(f"_pw{i}", sector(c, 0.0305, 0.0505, 54 + 72 * i - 26, 54 + 72 * i + 26), 0.325, 0.345, silver),
                     0.003, 3) for i in range(5)])
    for i in range(5):
        p = pol(c, 0.0175, 90 + 72 * i)
        F(f"pump_pulley_{i + 1}", (p[0], p[1], 0.3455), 0.006, 0.0135, nut=False, thread=0.006)

    # ========================================================================= left pulley (-x, dished, centre bolt)
    c = LEFT
    zl("left_pulley_hub", [(0, Z0), (0.012, Z0), (0.012, 0.3265), (0.015, 0.3275), (0.015, 0.341), (0.016, 0.342),
                           (0.021, 0.342), (0.021, 0.348), (0, 0.348)], c, steel)
    # bearing housing bolted to the cover behind the pulley (its two bolts show through the lightening holes)
    lh_ears = [pol(c, 0.0355, 215), pol(c, 0.0355, 325)]
    lhs = prism("left_pulley_housing", hull([(c[0], c[1], 0.017)] + [(x, y, 0.0068) for x, y in lh_ears]), Z0, 0.3205, silver)
    union(lhs, [zl("_lh_snout", [(0, 0.318), (0.017, 0.318), (0.017, 0.3245), (0.016, 0.3255), (0, 0.3255)], c, silver)])
    cut(lhs, [k.cyl("_lh_bore", (c[0], c[1], 0.31), (c[0], c[1], 0.33), 0.0117, silver, seg=64)])
    k.bevel(lhs, 0.0007, 2, angle=40)
    for i, (x, y) in enumerate(lh_ears):
        F(f"left_pulley_housing_{i + 1}", (x, y, 0.3205), 0.006, 0.0055, nut=False)
    lp = zl("left_pulley", [(0, 0.348), (0.024, 0.348), (0.049, 0.3335), (0.049, RZ0), (0.055, RZ0)] + ribs(R_LEFT) +
            [(0.055, RZ1), (0.0500, RZ1), (0.0485, 0.3400), (0.0260, 0.3540), (0, 0.3540)], c, steel)
    cut(lp, [k.cyl(f"_lh{i}", (*pol(c, 0.0365, 35 + 60 * i), 0.32), (*pol(c, 0.0365, 35 + 60 * i), 0.37), 0.0078, steel, seg=32)
             for i in range(6)])
    k.bevel(lp, 0.0005, 2, angle=50)
    F("left_pulley_center", (c[0], c[1], 0.354), 0.012, 0.006, nut=False, thread=0.012)
    k.cyl("left_pulley_dowel", (*pol(c, 0.0175, 200), 0.3465), (*pol(c, 0.0175, 200), 0.3555), 0.0022, dark, seg=16)

    # ========================================================================= water pump (back-side drive)
    c = WP
    wph = zl("water_pump_housing", [(0, Z0), (0.034, Z0), (0.034, 0.3235), (0.0325, 0.325), (0.019, 0.325),
                                    (0.017, 0.327), (0.017, 0.3340), (0, 0.3340)], c, silver)
    wp_ears = [(0.0, 0.473), (0.027, 0.4655), (-0.027, 0.4655)]
    crown = prism("_wp_crown", hull([(c[0], c[1], 0.030)] + [(x, y, 0.0085) for x, y in wp_ears]), Z0, 0.322, silver)
    rib_w = prism("_wp_rib", [(-0.003, 0.44), (0.003, 0.44), (0.003, 0.4635), (-0.003, 0.4635)], Z0, 0.3245, silver)
    union(wph, [crown, rib_w])
    k.bevel(wph, 0.0008, 2, angle=40)
    for i, (x, y) in enumerate(wp_ears):
        F(f"water_pump_housing_{i + 1}", (x, y, 0.322), 0.006, 0.007, nut=False)
    zl("water_pump_hub", [(0, 0.3335), (0.012, 0.3335), (0.012, 0.3345), (0.022, 0.3345), (0.022, 0.339),
                          (0.009, 0.339), (0.009, 0.3425), (0, 0.3425)], c, dark)
    wpp = zl("water_pump_pulley", [(0.009, 0.339), (0.0415, 0.339), (0.0415, RZ0)] + flat_rim(R_WP) +
             [(0.0415, RZ1), (0.0415, 0.342), (0.009, 0.342)], c, steel)
    cut(wpp, [k.cyl(f"_wh{i}", (*pol(c, 0.031, 45 + 90 * i), 0.33), (*pol(c, 0.031, 45 + 90 * i), 0.35), 0.0055, steel, seg=32)
              for i in range(4)])
    k.bevel(wpp, 0.0005, 2, angle=50)
    for i in range(4):
        p = pol(c, 0.016, 90 * i)
        F(f"water_pump_pulley_{i + 1}", (p[0], p[1], 0.342), 0.006, 0.003, nut=False, thread=0.0045)
    zl("water_pump_nose_cap", [(0, 0.342), (0.0094, 0.342), (0.0094, 0.3475), (0.0075, 0.350), (0.003, 0.351),
                               (0, 0.351)], c, purple, 48)

    # ========================================================================= spring tensioner
    base = zl("tensioner_base", [(0, Z0), (0.0215, Z0), (0.0215, 0.3205), (0.020, 0.322), (0.020, 0.358), (0, 0.358)],
              TPIV, silver)
    t_ear = (-0.028, 0.3455)
    ear = prism("_tens_ear", hull([(TPIV[0], TPIV[1], 0.019), (t_ear[0], t_ear[1], 0.0085)]), Z0, 0.321, silver)
    union(base, [ear])
    k.bevel(base, 0.0008, 2, angle=40)
    a_s = 250.0
    sp = [(*pol(TPIV, 0.0265, a_s - 30), 0.3215), (*pol(TPIV, 0.0235, a_s - 12), 0.3222)]
    nsp = 88                                   # 6.29 turns
    for i in range(nsp + 1):
        sp.append((*pol(TPIV, 0.0214, a_s + 360.0 * i / 14), 0.3225 + 0.0325 * i / nsp))
    a_e = a_s + 360.0 * nsp / 14
    sp += [(*pol(TPIV, 0.0228, a_e + 9), 0.3558), (*pol(TPIV, 0.0245, a_e + 16), 0.3570), (*pol(TPIV, 0.0245, a_e + 18), 0.3588)]
    k.tube("tensioner_spring", sp, 0.0017, dark, seg=8)
    F("tensioner_base", (t_ear[0], t_ear[1], 0.321), 0.006, 0.006, nut=False)
    arm = prism("tensioner_arm", hull([(TPIV[0], TPIV[1], 0.020), (TENS[0], TENS[1], 0.0105)]), 0.358, 0.368, silver)
    mid = ((TPIV[0] + TENS[0]) / 2, (TPIV[1] + TENS[1]) / 2)
    ang = math.degrees(math.atan2(TENS[1] - TPIV[1], TENS[0] - TPIV[0]))
    drive = k.lathe("_tens_hex", [(0, 0.367), (0.0085, 0.367), (0.0085, 0.3725), (0.0075, 0.3735), (0, 0.3735)],
                    (*pol(TPIV, 0.034, ang), 0), (0, 0, 1), silver, 6)
    stop2 = prism("_tens_tab", [pol(TPIV, 0.0185, 2), pol(TPIV, 0.0275, 2), pol(TPIV, 0.0275, -14),
                                pol(TPIV, 0.0185, -14)], 0.3585, 0.368, silver)
    union(arm, [drive, stop2])
    cut(arm, [k.cyl("_tens_sq", (*pol(TPIV, 0.034, ang), 0.3695), (*pol(TPIV, 0.034, ang), 0.378), 0.0048, silver, seg=4)])
    k.bevel(arm, 0.001, 2, angle=40)
    F("tensioner_pivot", (TPIV[0], TPIV[1], 0.368), 0.010, 0.010, nut=False)
    zl("tensioner_bearing", [(0, 0.327), (0.0125, 0.327), (0.0125, 0.3565), (0.0118, 0.3565), (0.0112, 0.3558),
                             (0.0075, 0.3558), (0.0068, 0.358), (0, 0.358)], TENS, dark, 64)
    zl("tensioner_pulley", [(0.0122, 0.3300), (0.0205, 0.3300), (0.0215, 0.3275)] + flat_rim(R_TENS, 0.3275, 0.3573, lips=False) +
       [(0.0215, 0.3573), (0.0205, 0.3550), (0.0122, 0.3550)], TENS, purple)
    F("tensioner_pulley", (TENS[0], TENS[1], 0.368), 0.008, 0.010, nut=False, thread=0.012)

    # ========================================================================= idler + alternator adjuster bracket
    e1, e2 = (0.140, 0.392), (0.112, 0.417)
    wl, wr = pol(ALT_PIVOT, 0.1492, 97), pol(ALT_PIVOT, 0.1492, 83)
    brk = prism("idler_adjuster_bracket", hull([(e1[0], e1[1], 0.0095), (e2[0], e2[1], 0.0095), (IDLER[0], IDLER[1], 0.014)]),
                Z0, 0.323, silver)
    wing = prism("_brk_wing", hull([(IDLER[0], IDLER[1], 0.012), (wl[0], wl[1], 0.0095), (wr[0], wr[1], 0.0095)]),
                 Z0, 0.323, silver)
    boss = k.cyl("_brk_boss", (IDLER[0], IDLER[1], 0.322), (IDLER[0], IDLER[1], 0.327), 0.0095, silver)
    rib1 = prism("_brk_rib", hull([(e1[0] + 0.011, e1[1] + 0.012, 0.0025), (IDLER[0], IDLER[1], 0.0025)]), 0.322, 0.3255, silver)
    rib2 = prism("_brk_rib2", hull([(e2[0] + 0.016, e2[1] + 0.0015, 0.0025), (IDLER[0], IDLER[1], 0.0025)]), 0.322, 0.3255, silver)
    union(brk, [wing, boss, rib1, rib2])
    slot = prism("_brk_slot", arc(ALT_PIVOT, 0.1537, 84.5, 95.5, 12) + arc(pol(ALT_PIVOT, 0.1492, 95.5), 0.0045, 95.5, 275.5, 10) +
                 arc(ALT_PIVOT, 0.1447, 95.5, 84.5, 12) + arc(pol(ALT_PIVOT, 0.1492, 84.5), 0.0045, 264.5, 444.5, 10),
                 0.31, 0.33, silver)
    pocket = k.bevel(prism("_brk_pocket", hull([(0.139, 0.401, 0.003), (0.123, 0.4175, 0.003), (0.158, 0.4235, 0.003)]),
                           0.3205, 0.33, silver), 0.001, 2)
    cut(brk, [slot, pocket])
    k.bevel(brk, 0.0008, 2, angle=40)
    F("idler_bracket_1", (e1[0], e1[1], 0.323), 0.008, 0.008, nut=False)
    F("idler_bracket_2", (e2[0], e2[1], 0.323), 0.008, 0.008, nut=False)
    zl("idler_bearing", [(0, 0.327), (0.012, 0.327), (0.012, 0.3565), (0.0113, 0.3565), (0.0107, 0.3558),
                         (0.0072, 0.3558), (0.0066, 0.357), (0, 0.357)], IDLER, dark, 64)
    idl = zl("idler_pulley", [(0.0117, 0.3305), (0.0215, 0.3305), (0.0225, RZ0)] + flat_rim(R_IDLER) +
             [(0.0225, RZ1), (0.0215, 0.3535), (0.0117, 0.3535)], IDLER, poly)
    spokes = [prism(f"_isp{i}", [pol(IDLER, 0.0125, 30 * i - 4.2), pol(IDLER, 0.0225, 30 * i - 2.3),
                                 pol(IDLER, 0.0225, 30 * i + 2.3), pol(IDLER, 0.0125, 30 * i + 4.2)], 0.3285, 0.3563, poly)
              for i in range(12)]
    idl = k.join("idler_pulley_ribbed", [idl] + spokes)
    idl.name = "idler_pulley"
    zl("idler_dust_cap", [(0, 0.357), (0.0105, 0.357), (0.0105, 0.3582), (0.0095, 0.3592), (0, 0.3592)], IDLER, steel, 48)
    F("idler_pulley", (IDLER[0], IDLER[1], 0.3592), 0.008, 0.0322, nut=False, thread=0.006)

    # ========================================================================= alternator
    c = ALT
    ZR0, ZR1, ZS1, ZF1 = 0.186, 0.232, 0.262, 0.310        # rear housing | stator | front housing
    RB = 0.065
    # front housing (drive end)
    fh = zl("alternator_front_housing", [(0, ZF1), (0.0195, ZF1), (0.0205, 0.309), (0.0205, 0.3055), (0.027, 0.3035),
                                         (0.059, 0.2985), (RB, 0.2905), (RB, ZS1), (0.0595, ZS1), (0.0595, 0.2875),
                                         (0.055, 0.293), (0.026, 0.2975), (0, 0.2975)], c, silver)
    cutters = [k.bevel(prism(f"_afw{i}", sector(c, 0.0295, 0.0525, 36 * i + 18 - 12, 36 * i + 18 + 12, 6), 0.283, 0.32, silver),
                       0.002, 2) for i in range(10)]
    cutters += [prism(f"_afs{i}", sector(c, 0.056, 0.070, 22.5 * i + 4, 22.5 * i + 18.5, 4), 0.2675, 0.2835, silver)
                for i in range(16)]
    cut(fh, cutters)
    lugs = []
    for i, a in enumerate((45, 135, 225, 315)):
        p = pol(c, 0.0715, a)
        lugs.append(prism(f"_afl{i}", hull([(p[0], p[1], 0.0065), (*pol(c, 0.062, a - 9), 0.003), (*pol(c, 0.062, a + 9), 0.003)]),
                          0.268, 0.280, silver))
    lugs.append(prism("_af_piv", hull([(ALT_PIVOT[0], ALT_PIVOT[1], 0.011), (*pol(c, 0.062, 238), 0.003), (*pol(c, 0.062, 272), 0.003)]),
                      0.280, 0.305, silver))
    lugs.append(prism("_af_ear_web", hull([(ALT_EAR[0], ALT_EAR[1], 0.010), (*pol(c, 0.062, 90), 0.003), (*pol(c, 0.062, 120), 0.003)]),
                      0.276, 0.2985, silver))
    lugs.append(k.cyl("_af_ear", (ALT_EAR[0], ALT_EAR[1], 0.292), (ALT_EAR[0], ALT_EAR[1], Z0), 0.0108, silver))
    union(fh, lugs)
    k.bevel(fh, 0.0007, 2, angle=40)
    # stator lamination pack
    lam = [(0.048, ZR1), (0.0652, ZR1)]
    n_l = 20
    for i in range(n_l):
        z = ZR1 + (ZS1 - ZR1) * i / n_l
        dz = (ZS1 - ZR1) / n_l
        lam += [(0.0656, z + 0.15 * dz), (0.0656, z + 0.6 * dz), (0.0651, z + 0.75 * dz), (0.0651, z + dz)]
    lam += [(0.048, ZS1)]
    zl("alternator_stator", lam, c, dark)
    # rear housing (slip-ring end)
    rh = zl("alternator_rear_housing", [(0, ZR0), (0.058, ZR0), (RB, 0.193), (RB, ZR1), (0.0595, ZR1), (0.0595, 0.197),
                                        (0.054, 0.193), (0, 0.193)], c, silver)
    cut(rh, [prism(f"_ars{i}", sector(c, 0.056, 0.070, 22.5 * i + 4, 22.5 * i + 18.5, 4), 0.2075, 0.2265, silver)
             for i in range(16)])
    lugs = []
    for i, a in enumerate((45, 135, 225, 315)):
        p = pol(c, 0.0715, a)
        lugs.append(prism(f"_arl{i}", hull([(p[0], p[1], 0.0065), (*pol(c, 0.062, a - 9), 0.003), (*pol(c, 0.062, a + 9), 0.003)]),
                          0.212, 0.226, silver))
    lugs.append(prism("_ar_piv", hull([(ALT_PIVOT[0], ALT_PIVOT[1], 0.011), (*pol(c, 0.062, 238), 0.003), (*pol(c, 0.062, 272), 0.003)]),
                      0.193, 0.215, silver))
    lugs.append(prism("_ar_top", hull([(ALT_TOP[0], ALT_TOP[1], 0.009), (*pol(c, 0.062, 100), 0.003), (*pol(c, 0.062, 124), 0.003)]),
                      0.200, 0.212, silver))
    union(rh, lugs)
    k.bevel(rh, 0.0007, 2, angle=40)
    for i, a in enumerate((45, 135, 225, 315)):
        p = pol(c, 0.0715, a)
        F(f"alternator_through_{i + 1}", (p[0], p[1], 0.280), 0.005, 0.012, nut=False, thread=0.052)
    # copper end windings (visible through the housing slots)
    for tag, zf, s in (("front", ZS1, 1), ("rear", ZR1, -1)):
        loops = []
        n_w = 36
        for i in range(n_w):
            a0, a1 = 360 / n_w * i, 360 / n_w * (i + 2.3)
            am = (a0 + a1) / 2
            p0, p1 = pol(c, 0.0515, a0), pol(c, 0.0555, a1)
            m0, m1 = pol(c, 0.052, a0 + 2), pol(c, 0.0555, a1 - 2)
            mm = pol(c, 0.054, am)
            loops.append(k.tube(f"_w{tag}{i}", [(p0[0], p0[1], zf - s * 0.001), (m0[0], m0[1], zf + s * 0.009),
                                                (mm[0], mm[1], zf + s * 0.0145), (m1[0], m1[1], zf + s * 0.009),
                                                (p1[0], p1[1], zf - s * 0.001)], 0.0021, copper, seg=8))
        loops.append(zl(f"_wband{tag}", [(0.0495, zf - s * 0.0008), (0.0575, zf - s * 0.0008), (0.0575, zf + s * 0.007),
                                         (0.0495, zf + s * 0.007)], c, copper, 72))
        k.join(f"alternator_windings_{tag}", loops)
    # internal fan behind the drive-end windows
    fan = [zl("_fan_disc", [(0, 0.2835), (0.0495, 0.2835), (0.0495, 0.2852), (0.012, 0.2852), (0.012, 0.298), (0, 0.298)], c, steel, 72)]
    for i in range(11):
        a = 360 / 11 * i + (7 if i % 2 else 0)
        fan.append(prism(f"_fan_b{i}", [pol(c, 0.031, a), pol(c, 0.031, a + 3.5), pol(c, 0.049, a + 16), pol(c, 0.049, a + 14)],
                         0.2848, 0.2925, steel))
    k.join("alternator_fan", fan)
    # rear cover with terminal and plug
    rc = zl("alternator_rear_cover", [(0, 0.171), (0.050, 0.171), (0.054, 0.175), (0.054, ZR0), (0, ZR0)], c, poly, 72)
    tb = pol(c, 0.036, 20)
    post = k.box("_arc_post", (tb[0], tb[1], 0.1685), (0.016, 0.016, 0.009), poly)
    plug = k.box("_arc_plug", (c[0] - 0.022, c[1] + 0.030, 0.1655), (0.022, 0.014, 0.015), poly)
    vents = [prism(f"_arc_v{i}", sector(c, 0.020 + 0.006 * (i % 3), 0.0235 + 0.006 * (i % 3), 200 + 30 * (i // 3) , 224 + 30 * (i // 3), 4),
                   0.168, 0.1735, poly) for i in range(12)]
    union(rc, [post, plug])
    cut(rc, vents)
    k.bevel(rc, 0.0008, 2, angle=40)
    F("alternator_bplus", (tb[0], tb[1], 0.164), 0.006, 0.006, direction=(0, 0, 1), nut=False)
    for i, a in enumerate((80, 200, 320)):
        p = pol(c, 0.046, a)
        F(f"alternator_rear_cover_{i + 1}", (p[0], p[1], 0.171), 0.004, 0.015, direction=(0, 0, 1), nut=False)
    # pulley on the shaft nose
    zl("alternator_pulley", [(0, 0.309), (0.008, 0.309), (0.008, 0.312), (0.013, 0.312), (0.013, 0.3245), (0.0145, RZ0),
                             (0.0295, RZ0)] + ribs(R_ALT) + [(0.0295, RZ1), (0.0185, RZ1), (0.017, 0.3565), (0.017, 0.350),
                                                               (0, 0.350)], c, steel, 96)
    F("alternator_pulley", (c[0], c[1], 0.350), 0.010, 0.010, nut=False)

    # alternator bracket on the block side
    bx = BLOCK_X
    plate = prism("alternator_bracket", hull([(0.168, 0.213, 0.008), (0.237, 0.213, 0.008), (0.237, 0.292, 0.008), (0.168, 0.292, 0.008)]),
                  bx, bx + 0.008, silver, axis="x")
    sleeve = k.cyl("_ab_sleeve", (ALT_PIVOT[0], ALT_PIVOT[1], 0.215), (ALT_PIVOT[0], ALT_PIVOT[1], 0.280), 0.011, silver)
    web = prism("_ab_web", hull([(ALT_PIVOT[0], ALT_PIVOT[1], 0.0105), (bx + 0.003, 0.214, 0.003), (bx + 0.003, 0.262, 0.003)]),
                0.217, 0.243, silver)
    gus = prism("_ab_gusset", hull([(ALT_PIVOT[0], ALT_PIVOT[1] - 0.004, 0.003), (bx + 0.004, 0.232, 0.003)]), 0.243, 0.278, silver)
    gus2 = prism("_ab_gusset2", [(0.176, 0.262), (0.200, 0.262), (0.176, 0.296)], 0.199, 0.205, silver)
    union(plate, [sleeve, web, gus, gus2])
    cut(plate, [k.bevel(prism("_ab_pocket", hull([(0.190, 0.228, 0.004), (0.190, 0.250, 0.004), (0.206, 0.243, 0.004)]),
                              0.236, 0.25, silver), 0.001, 2)])
    k.bevel(plate, 0.001, 2, angle=40)
    for i, (y, z) in enumerate(((0.287, 0.175), (0.287, 0.232), (0.252, 0.172))):
        F(f"alternator_bracket_{i + 1}", (bx + 0.008, y, z), 0.008, 0.008, direction=(-1, 0, 0), nut=False)
    F("alternator_pivot", (ALT_PIVOT[0], ALT_PIVOT[1], 0.305), 0.010, 0.115)
    # upper stay: strip bolted to the block's accessory pad above the alternator, arm out to the rear-housing top ear
    st = prism("alternator_upper_stay", hull([(0.169, 0.401, 0.003), (0.241, 0.401, 0.003), (0.241, 0.418, 0.003), (0.169, 0.418, 0.003)]),
               bx, bx + 0.006, silver, axis="x")
    s_arm = prism("_aus_arm", hull([(bx + 0.003, 0.4005, 0.0), (bx + 0.003, 0.4185, 0.0), (ALT_TOP[0], ALT_TOP[1], 0.009)]),
                  0.212, 0.224, silver)
    s_g1 = prism("_aus_g1", [(bx + 0.004, 0.212), (bx + 0.004, 0.193), (0.200, 0.212)], 0.4065, 0.4125, silver, axis="y")
    s_g2 = prism("_aus_g2", [(bx + 0.004, 0.224), (0.196, 0.224), (bx + 0.004, 0.2255)], 0.4065, 0.4125, silver, axis="y")
    union(st, [s_arm, s_g1, s_g2])
    k.bevel(st, 0.0008, 2, angle=40)
    for i, z in enumerate((0.178, 0.234)):
        F(f"alternator_upper_stay_{i + 1}", (bx + 0.006, 0.4095, z), 0.008, 0.006, direction=(-1, 0, 0), nut=False)
    F("alternator_upper_stay_ear", (ALT_TOP[0], ALT_TOP[1], 0.224), 0.008, 0.012, nut=False, thread=0.010)
    F("alternator_adjuster", (ALT_EAR[0], ALT_EAR[1], 0.323), 0.008, 0.008, nut=False, thread=0.014)

    # ========================================================================= A/C compressor (electric scroll) on -x
    c = AC
    body = zl("ac_compressor_body", [(0, 0.178), (0.0508, 0.178), (0.0508, 0.184), (0.047, 0.185)] +
              [pt for i in range(9) for pt in ((0.047, 0.190 + 0.010 * i), (0.0495, 0.1915 + 0.010 * i),
                                               (0.0495, 0.1955 + 0.010 * i), (0.047, 0.197 + 0.010 * i))] +
              [(0.047, 0.279), (0.0508, 0.280), (0.0508, 0.286), (0, 0.286)], c, silver)
    ears = []
    ac_ears = [pol(c, 0.060, 35), pol(c, 0.060, -35)]
    for i, e in enumerate(ac_ears):
        q = pol(c, 0.040, (35, -35)[i])
        for j, (za, zb) in enumerate(((0.262, 0.280), (0.184, 0.200))):
            ears.append(k.bevel(prism(f"_ace{i}{j}", hull([(e[0], e[1], 0.0085), (q[0], q[1], 0.012)]), za, zb, silver), 0.0008, 2))
    ac_px, ac_pz = (c[0] - 0.022, c[0] + 0.008), 0.262          # ports forward of z 0.24 (exhaust riser is behind)
    ears += [k.bevel(k.box(f"_acp{i}", (x, c[1] + 0.044, ac_pz), (0.022, 0.012, 0.018), silver), 0.001, 2) for i, x in enumerate(ac_px)]
    union(body, ears)
    lobes = [pol(c, 0.047, 18 + 72 * i) for i in range(5)]
    fhd = zl("ac_compressor_front_head", [(0, 0.286), (0.0500, 0.286), (0.0500, 0.297), (0.047, 0.300), (0, 0.300)], c, silver)
    union(fhd, [k.cyl(f"_acl{i}", (p[0], p[1], 0.286), (p[0], p[1], 0.300), 0.0078, silver, seg=32) for i, p in enumerate(lobes)])
    k.bevel(fhd, 0.0007, 2, angle=40)
    for i, p in enumerate(lobes):
        F(f"ac_front_head_{i + 1}", (p[0], p[1], 0.300), 0.006, 0.014, nut=False)
    inv = zl("ac_inverter_cover", [(0, 0.300), (0.0385, 0.300), (0.0385, 0.3075), (0.036, 0.310), (0, 0.310)], c, dark, 72)
    fins = [k.box(f"_acf{i}", (c[0], c[1] - 0.0075 + 0.006 * i, 0.3105), (0.050, 0.0028, 0.003), dark) for i in range(3)]
    union(inv, fins)
    k.bevel(inv, 0.0006, 2, angle=40)
    k.text("ac_label", "e-A/C", (c[0] - 0.021, c[1] + 0.008, 0.3097), (1, 0, 0), (0, 1, 0), 0.011, 0.0012, silver)
    for i, a in enumerate((45, 135, 225, 315)):
        p = pol(c, 0.0335, a)
        F(f"ac_inverter_{i + 1}", (p[0], p[1], 0.310), 0.004, 0.010, nut=False)
    hv = k.box("ac_hv_connector", (c[0], c[1] - 0.021, 0.3155), (0.024, 0.013, 0.012), orange, r=0.002)
    rhd = zl("ac_compressor_rear_head", [(0, 0.158), (0.044, 0.158), (0.050, 0.163), (0.050, 0.178), (0, 0.178)], c, silver)
    plugr = zl("_ac_rplug", [(0, 0.1545), (0.011, 0.1545), (0.012, 0.1555), (0.012, 0.1585), (0, 0.1585)], c, silver, 6)
    union(rhd, [plugr])
    px = ac_px
    k.bevel(rhd, 0.0008, 2, angle=40)
    for i, (x, m, nm) in enumerate(((px[0], blue, "suction"), (px[1], gold, "discharge"))):
        y0 = c[1] + 0.050
        k.lathe(f"ac_port_fitting_{nm}", [(0, 0), (0.0085, 0), (0.0085, 0.0032), (0.0075, 0.004), (0, 0.004)],
                (x, y0, ac_pz), (0, 1, 0), steel, 6)
        k.lathe(f"ac_port_cap_{nm}", [(0, 0.0037), (0.0070, 0.0037), (0.0070, 0.0072), (0.0058, 0.0085), (0, 0.0085)],
                (x, y0, ac_pz), (0, 1, 0), m, 32)
    # bracket on the -x block side
    bxn = -BLOCK_X
    acb = prism("ac_bracket", hull([(0.210, 0.340, 0.008), (0.254, 0.340, 0.008), (0.254, 0.460, 0.008), (0.210, 0.460, 0.008)]),
                bxn - 0.008, bxn, silver, axis="x")
    parts = []
    for i, e in enumerate(ac_ears):
        parts.append(k.cyl(f"_acs{i}", (e[0], e[1], 0.200), (e[0], e[1], 0.262), 0.0085, silver))
        parts.append(prism(f"_acw{i}", [(e[0] - 0.004, e[1] - 0.0085), (bxn - 0.004, e[1] - 0.0085), (bxn - 0.004, e[1] + 0.0085),
                                         (e[0] - 0.004, e[1] + 0.0085)], 0.203, 0.259, silver))
    parts.append(prism("_acb_rib", [(bxn - 0.006, ac_ears[1][1]), (bxn - 0.013, ac_ears[1][1]), (bxn - 0.013, ac_ears[0][1]),
                                    (bxn - 0.006, ac_ears[0][1])], 0.228, 0.234, silver))
    union(acb, parts)
    k.bevel(acb, 0.001, 2, angle=40)
    for i, (y, z) in enumerate(((0.457, 0.213), (0.457, 0.250), (0.343, 0.231))):
        F(f"ac_bracket_{i + 1}", (bxn - 0.008, y, z), 0.008, 0.008, direction=(1, 0, 0), nut=False, thread=0.007)
    for i, e in enumerate(ac_ears):
        F(f"ac_mount_{i + 1}", (e[0], e[1], 0.280), 0.008, 0.096)

    # ========================================================================= serpentine belt
    seq = [(CRANK, R_CRANK + GAP, 1), (ALT, R_ALT + GAP, 1), (IDLER, R_IDLER + GAP + TB, -1), (PUMP, R_PUMP + GAP, 1),
           (WP, R_WP + GAP + TB, -1), (LEFT, R_LEFT + GAP, 1), (TENS, R_TENS + GAP + TB, -1)]
    n = len(seq)
    tang = []
    for i in range(n):
        (ca, ra, sa), (cb, rb, sb) = seq[i], seq[(i + 1) % n]
        ra, rb = sa * ra, sb * rb
        dx, dy = cb[0] - ca[0], cb[1] - ca[1]
        an = math.atan2(dy, dx) - math.acos((ra - rb) / math.hypot(dx, dy))
        tang.append(an)
    path = []          # (x, y, nx, ny): reference curve (rib roots) and outward normal
    for i in range(n):
        cc, r, s = seq[i]
        a_in, a_out = tang[i - 1], tang[i]
        sweep = ((a_out - a_in) * s) % (2 * math.pi)
        m = max(2, int(math.ceil(math.degrees(sweep) / 2.5)))
        for j in range(m + 1):
            a = a_in + s * sweep * j / m
            nx, ny = math.cos(a), math.sin(a)
            path.append((cc[0] + s * r * nx, cc[1] + s * r * ny, nx, ny))
    ch = 0.0005
    sec = [(TB - ch, BZ0), (TB, BZ0 + ch), (TB, BZ1 - ch), (TB - ch, BZ1), (0.0, BZ1)]
    for i in reversed(range(NRIB)):
        zc = BZ0 + PITCH * (i + 0.5)
        sec += [(0.0, zc + PITCH / 2 - LAND), (-HR, zc + 0.00035), (-HR, zc - 0.00035), (0.0, zc - PITCH / 2 + LAND)]
    sec += [(0.0, BZ0)]
    ns, npth = len(sec), len(path)
    vs = [V(x + u * nx, y + u * ny, z) for (x, y, nx, ny) in path for (u, z) in sec]
    fs = [(i * ns + j, i * ns + (j + 1) % ns, ((i + 1) % npth) * ns + (j + 1) % ns, ((i + 1) % npth) * ns + j)
          for i in range(npth) for j in range(ns)]
    k._new("serpentine_belt", vs, fs, rubber)

    for o in k.objects(k.SECTION):
        if not o.name.startswith(("bolt_", "washer_", "nut_", "ac_label")):
            clean(o)
        k.smooth(o, 35)

# Note: the -x accessory sits wholly in the second envelope box (x <= -0.16) and the belt pulleys in the first
# (x >= -0.16).  build.py requires each part to fit in ONE box, so a belt reaching the -x accessory cannot pass;
# the accessory is therefore an electric (inverter-driven) A/C compressor with no pulley.
