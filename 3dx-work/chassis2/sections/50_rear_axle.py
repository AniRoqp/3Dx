"""50_rear_axle — 9-inch style rear axle: banjo housing weldment with every axle-side clevis/bracket,
bolted third member + pinion support + pinion flange, billet finned cover, housing-end flanges, axle shafts
with hub flanges and wheel studs, vented/drilled rear discs, 4-piston calipers with pads.
Model coordinates: x right, y up, z front. Metres. All numbers from PARTS.md."""
import math


def build(k):
    # ------------------------------------------------------------------ datums (PARTS.md)
    AY, AZ = 0.330, -1.200            # axle centre line (along x)
    PY = 0.340                        # pinion axis height (x = 0, along z)
    TUBE_R = 0.042
    TUBE_END = 0.700
    Z_COVER_FACE = -1.285             # housing rear (cover) flange face
    Z_FRONT_FACE = -1.100             # housing front face (third member bolts here)
    Z_PINION_FACE = -1.000            # pinion flange front face
    HUB_FACE = 0.780
    STUD_TIP = 0.820
    STUD_PCD_R = 0.057
    DISC_RI, DISC_RO = 0.090, 0.170
    DISC_X0, DISC_X1 = 0.703, 0.731
    CAL_FACE = 0.6674                 # caliper bracket outboard face
    CAL_Z = -1.340                    # caliper centre
    LA = (0.450, 0.250, -1.150)       # lower link clevis
    UA = (0.300, 0.445, -1.180)       # upper link clevis
    SL = (0.565, 0.275, -1.300)       # shock lower clevis
    PA = (-0.400, 0.415, -1.360)      # track bar clevis (left only)
    ARB_X, ARB_FACE_Y = 0.220, 0.243
    WB = (0.345, 0.190, -1.290)       # wheelie bar cross pin

    # ------------------------------------------------------------------ materials
    m_house = k.mat("cast_axle_grey", 0x5F646B, 0.5, 0.75)
    m_weld = k.mat("cast_weld_bead", 0x4B4F55, 0.65, 0.7)
    m_billet = k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9)
    m_steel = k.mat("brushed_steel", 0x8D9096, 0.45, 0.9)
    m_alu = k.mat("cast_alu_silver", 0xB9BDC3, 0.4, 0.85)
    m_disc = k.mat("cast_iron_disc", 0x55585C, 0.6, 0.8)
    m_red = k.mat("caliper_red", 0xC8102E, 0.35, 0.3)
    m_rub = k.mat("rubber_black", 0x141414, 0.85, 0)
    m_pad = k.mat("rubber_pad", 0x3A3632, 0.9, 0)
    m_chrome = k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1)
    m_blue = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6)

    # ------------------------------------------------------------------ helpers
    cnt = [0]

    def tmp():
        cnt[0] += 1
        return f"_t50_{cnt[0]}"

    def circ(u, v, r, n=28, a0=0.0, a1=360.0):
        full = abs(a1 - a0) >= 360
        m = n if full else n + 1
        return [(u + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                 v + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(m)]

    def hull(pts):
        pts = sorted(set((round(p[0], 7), round(p[1], 7)) for p in pts))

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

    def rprism(name, o, U, V, N, pts, t0, t1, m):
        """Prism: polygon pts (u,v) in the plane through o spanned by U,V, extruded t0..t1 along N."""
        n = len(pts)
        vs = []
        for t in (t0, t1):
            for u, v in pts:
                vs.append(k.V(o[0] + U[0] * u + V[0] * v + N[0] * t,
                              o[1] + U[1] * u + V[1] * v + N[1] * t,
                              o[2] + U[2] * u + V[2] * v + N[2] * t))
        fs = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return k._new(name, vs, fs, m)

    AXF = {"x": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),     # pts = (y, z)
           "y": ((1, 0, 0), (0, 0, 1), (0, 1, 0)),     # pts = (x, z)
           "z": ((1, 0, 0), (0, 1, 0), (0, 0, 1))}     # pts = (x, y)

    def prism(name, pts, a0, a1, m, axis):
        U, V, N = AXF[axis]
        return rprism(name, (0, 0, 0), U, V, N, pts, min(a0, a1), max(a0, a1), m)

    def cut(ob, cutters):
        c = cutters[0] if len(cutters) == 1 else k.join(tmp(), cutters)
        return k.boolean(ob, c)

    def hole(axis, u, v, r, a0, a1, seg=24):
        lo, hi = min(a0, a1) - 0.004, max(a0, a1) + 0.004
        if axis == "x":
            return k.cyl(tmp(), (lo, u, v), (hi, u, v), r, None, seg=seg)
        if axis == "y":
            return k.cyl(tmp(), (u, lo, v), (u, hi, v), r, None, seg=seg)
        return k.cyl(tmp(), (u, v, lo), (u, v, hi), r, None, seg=seg)

    def plate(name, axis, pts, a0, a1, m, holes=(), bev=0.0012):
        ob = prism(name, pts, a0, a1, m, axis)
        if holes:
            cut(ob, [hole(axis, u, v, r, a0, a1) for u, v, r in holes])
        if bev:
            k.bevel(ob, bev, 2)
        return ob

    def lathe(name, prof, origin, axis, m, seg=64, bev=0.0):
        ob = k.lathe(name, prof, origin, axis, m, seg)
        if bev:
            k.bevel(ob, bev, 2)
        return k.smooth(ob, 24)

    def cyl(name, p, q, r, m, seg=48, bev=0.0, r2=None):
        ob = k.cyl(name, p, q, r, m, r2=r2, seg=seg)
        if bev:
            k.bevel(ob, bev, 2)
        return k.smooth(ob)

    def bead(name, x, R, r=0.003, m=None):
        """Weld bead ring around the axle axis at x, mean radius R."""
        prof = [(R + r * math.cos(2 * math.pi * i / 8), x + r * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        return k.smooth(k.lathe(name, prof, (0, AY, AZ), (1, 0, 0), m or m_weld, 48))

    def tube_arc(a_lo, a_hi, R=0.036, n=8):
        """Points (y, z) just inside the axle tube wall; angle from +z towards +y, degrees."""
        return [(AY + R * math.sin(math.radians(a_lo + (a_hi - a_lo) * i / n)),
                 AZ + R * math.cos(math.radians(a_lo + (a_hi - a_lo) * i / n))) for i in range(n + 1)]

    def weld_arc(x, a_lo, a_hi, R=0.0428, r=0.0026, n=10):
        """Fillet weld where a bracket plate face (plane x) meets the tube: arc a_lo..a_hi (see tube_arc)."""
        pts = [(x, AY + R * math.sin(math.radians(a_lo + (a_hi - a_lo) * i / n)),
                AZ + R * math.cos(math.radians(a_lo + (a_hi - a_lo) * i / n))) for i in range(n + 1)]
        return k.tube(tmp(), pts, r, m_weld, seg=8)

    def polar(r, deg, cx=0.0, cy=AY):
        return cx + r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg))

    # ================================================================== housing weldment
    H = []   # pieces of the welded housing

    # banjo ring (axis along z)
    H.append(lathe(tmp(), [(0, Z_COVER_FACE + 0.006), (0.150, Z_COVER_FACE + 0.006), (0.152, -1.200), (0.150, -1.120), (0.140, -1.108),
                           (0.140, Z_FRONT_FACE), (0, Z_FRONT_FACE)], (0, AY, 0), (0, 0, 1), m_house, 96, bev=0.0015))

    # seam weld of the two housing stampings round the banjo
    H.append(k.smooth(k.lathe(tmp(), [(0.152 + 0.0035 * math.cos(2 * math.pi * i / 8), -1.200 + 0.0035 * math.sin(2 * math.pi * i / 8))
                                      for i in range(8)], (0, AY, 0), (0, 0, 1), m_weld, 96)))

    # scalloped rear flange (10 bolt bosses) — the cover has the same outline
    COVER_BOLT_R, COVER_BOLT_D = 0.154, 0.008
    cover_angles = [18 + 36 * i for i in range(10)]

    def scallop_outline(base_r=0.1485, boss_r=0.0125, n=360):
        out = []
        for i in range(n):
            a = 360.0 * i / n
            r = base_r
            for b in cover_angles:
                d = math.radians((a - b + 180) % 360 - 180)
                s = COVER_BOLT_R * math.sin(d)
                if abs(s) < boss_r and math.cos(d) > 0:
                    r = max(r, COVER_BOLT_R * math.cos(d) + math.sqrt(boss_r ** 2 - s ** 2))
            out.append(polar(r, a))
        return out

    H.append(plate(tmp(), "z", scallop_outline(), Z_COVER_FACE, Z_COVER_FACE + 0.012, m_house))

    # drain plug boss, flat bottom
    DRAIN_Y = AY - 0.158
    H.append(cyl(tmp(), (0, DRAIN_Y, -1.190), (0, AY - 0.135, -1.190), 0.015, m_house, bev=0.0015))

    def housing_side(sx):
        side = "right" if sx > 0 else "left"
        X = lambda v: sx * v

        # tapered horn (truncated front/back like a stamped 9-inch centre)
        horn = k.lathe(tmp(), [(0, -0.006), (0.138, -0.006), (0.138, 0.05), (0.128, 0.08), (0.108, 0.11), (0.085, 0.15),
                               (0.066, 0.19), (0.052, 0.23), (0.045, 0.262), (0, 0.262)], (0, AY, AZ), (sx, 0, 0), m_house, 72)
        k.boolean(horn, k.box(tmp(), (X(0.13), AY, (-1.281 - 1.106) / 2), (0.30, 0.40, 1.281 - 1.106), None), "INTERSECT")
        k.bevel(horn, 0.005, 3)
        H.append(k.smooth(horn))
        # tube
        H.append(cyl(tmp(), (X(0.230), AY, AZ), (X(TUBE_END - 0.002), AY, AZ), TUBE_R, m_house, seg=64))
        H.append(bead(tmp(), X(0.263), 0.0445, 0.0035))
        # reinforcement: welded gusset fins horn -> tube (top and bottom) and an end sleeve
        for sy in (1, -1):
            H.append(plate(tmp(), "z", [(X(0.100), AY + sy * 0.137), (X(0.115), AY + sy * 0.137), (X(0.262), AY + sy * 0.054),
                                        (X(0.262), AY + sy * 0.030), (X(0.100), AY + sy * 0.030)], AZ - 0.0035, AZ + 0.0035, m_house))
        H.append(lathe(tmp(), [(0, 0.612), (0.0465, 0.612), (0.0465, 0.650), (0, 0.650)], (0, AY, AZ), (sx, 0, 0), m_house, 64, bev=0.0012))
        H.append(bead(tmp(), X(0.611), 0.044))

        # housing-end flange (4-bolt), bolt pattern shared with the bearing retainer
        H.append(plate(tmp(), "x", end_outline, X(0.688), X(TUBE_END), m_house,
                       holes=[(y, z, 0.0050) for y, z in end_bolts]))
        H.append(bead(tmp(), X(0.6865), 0.0435, 0.0028))

        # caliper bracket: outboard face on |x| = 0.6674, 20 mm thick
        H.append(plate(tmp(), "x", hull(circ(AY, AZ, 0.060, 40) + circ(0.288, -1.407, 0.008, 16) + circ(0.372, -1.407, 0.008, 16)),
                       X(CAL_FACE - 0.020), X(CAL_FACE), m_house,
                       holes=[(0.300, -1.330, 0.0055), (0.360, -1.330, 0.0055)], bev=0.0015))
        H.append(bead(tmp(), X(CAL_FACE + 0.0005), 0.044))

        # lower link clevis LA: plates normal to x, inner faces +-0.021, 8 mm
        la = hull(circ(LA[1], LA[2], 0.022) + tube_arc(-115, -5))
        for i, (a, b) in enumerate(((0.021, 0.029), (-0.029, -0.021))):
            H.append(plate(tmp(), "x", la, X(LA[0] + a), X(LA[0] + b), m_house, holes=[(LA[1], LA[2], 0.0062)]))
        H.append(k.box(tmp(), (X(LA[0]), 0.262, -1.184), (0.046, 0.058, 0.006), m_house, r=0.001))

        # upper link clevis UA
        ua = hull(circ(UA[1], UA[2], 0.022) + tube_arc(25, 140))
        for a, b in ((0.021, 0.029), (-0.029, -0.021)):
            H.append(plate(tmp(), "x", ua, X(UA[0] + a), X(UA[0] + b), m_house, holes=[(UA[1], UA[2], 0.0062)]))
        H.append(k.box(tmp(), (X(UA[0]), 0.412, -1.2205), (0.046, 0.086, 0.006), m_house, r=0.001))

        # shock lower clevis SL: inner faces +-0.020, 7 mm
        sl = hull(circ(SL[1], SL[2], 0.020) + tube_arc(180, 248))
        for a, b in ((0.020, 0.027), (-0.027, -0.020)):
            H.append(plate(tmp(), "x", sl, X(SL[0] + a), X(SL[0] + b), m_house, holes=[(SL[1], SL[2], 0.0062)]))
        H.append(k.box(tmp(), (X(SL[0]), 0.292, -1.2585), (0.044, 0.040, 0.005), m_house, r=0.001))

        # wheelie-bar bracket: twin plates centred |x| 0.33 and 0.36, 5 mm, pin hole at WB
        wb = hull(circ(WB[1], WB[2], 0.018) + tube_arc(195, 275))
        for xc in (0.330, 0.360):
            H.append(plate(tmp(), "x", wb, X(xc - 0.0025), X(xc + 0.0025), m_house,
                           holes=[(WB[1], WB[2], 0.0062), (0.243, -1.262, 0.009)]))

        # rear ARB drop bracket: flat bottom face y = 0.243, z -1.405..-1.335, |x| 0.195..0.245
        arb = hull([(ARB_FACE_Y + 0.004, -1.4035), (ARB_FACE_Y + 0.004, -1.3365), (0.268, -1.4035)] + tube_arc(183, 262, R=0.040))
        for a, b in ((0.195, 0.200), (0.240, 0.245)):
            H.append(plate(tmp(), "x", arb, X(a), X(b), m_house, holes=[(0.287, -1.305, 0.011)]))
        # fillet welds at the bracket roots
        for xs, lo, hi, R in ((0.4795, -112, -8, 0.0428), (0.4205, -112, -8, 0.0428), (0.3295, 28, 137, 0.0428), (0.2705, 28, 137, 0.0428),
                              (0.5925, 183, 245, 0.0428), (0.5375, 183, 245, 0.0428), (0.3630, 198, 272, 0.0428), (0.3270, 198, 272, 0.0428),
                              (0.2455, 186, 259, 0.0495), (0.1945, 186, 259, 0.0645)):
            H.append(weld_arc(X(xs), lo, hi, R))
        pad = k.box(tmp(), (X(ARB_X), ARB_FACE_Y + 0.005, -1.370), (0.050, 0.010, 0.070), m_house)
        cut(pad, [hole("y", X(ARB_X), -1.370 + dz, 0.0045, ARB_FACE_Y, ARB_FACE_Y + 0.010) for dz in (-0.024, 0.024)])
        H.append(k.bevel(pad, 0.001, 2))

    # housing-end flange / bearing retainer outline, in (y, z)
    end_bolts = [(AY + sy * 0.038, AZ + sz * 0.044) for sy in (1, -1) for sz in (1, -1)]
    end_outline = hull(circ(AY, AZ, 0.056, 40) + [p for y, z in end_bolts for p in circ(y, z, 0.014, 20)])

    for sx in (1, -1):
        housing_side(sx)

    # track bar bracket (left only): clevis plates normal to z, inner faces +-0.020, 7 mm, on a 3-sided box
    pax, pay, paz = PA
    tb = hull(circ(pax, pay, 0.021) + [(-0.4285, 0.3235), (-0.372, 0.3235), (-0.4285, 0.404)])
    for a, b in ((0.020, 0.027), (-0.027, -0.020)):
        H.append(plate(tmp(), "z", tb, paz + a, paz + b, m_house, holes=[(pax, pay, 0.0062)]))
    H.append(plate(tmp(), "x", hull([(0.3205, -1.3885), (0.4055, -1.3885), (0.4055, -1.3315)] + tube_arc(135, 215)), -0.431, -0.424, m_house,
                   holes=[(0.362, -1.290, 0.013)]))
    H.append(plate(tmp(), "y", [(-0.4295, -1.3855), (-0.3735, -1.3855), (-0.3735, -1.3345), (-0.400, -1.228), (-0.4295, -1.228)],
                   0.322, 0.328, m_house))

    # vent boss on the right tube top
    VENT_X, VENT_Y = 0.500, AY + 0.047
    H.append(cyl(tmp(), (VENT_X, AY + 0.030, AZ), (VENT_X, VENT_Y, AZ), 0.009, m_house, seg=32, bev=0.001))

    housing = k.join("rear_axle_housing", H)

    # ================================================================== centre: cover, third member, pinion
    # billet finned cover: flange 12 mm on z = -1.285, fins to z = -1.330
    cov = [plate(tmp(), "z", scallop_outline(), Z_COVER_FACE - 0.012, Z_COVER_FACE, m_billet,
                 holes=[polar(COVER_BOLT_R, a) + (0.0045,) for a in cover_angles], bev=0.0012)]
    cov.append(lathe(tmp(), [(0, -1.292), (0.139, -1.292), (0.139, -1.301), (0.133, -1.309), (0.118, -1.3155), (0.090, -1.318),
                             (0, -1.318)], (0, AY, 0), (0, 0, 1), m_billet, 96))
    for i in range(12):
        dy = -0.099 + 0.018 * i
        L = math.sqrt(0.127 ** 2 - dy ** 2)
        if abs(dy) < 0.02:      # the two centre fins stop either side of the fill-plug boss
            outs = [[(s * L, -1.310), (s * (L - 0.016), -1.330), (s * 0.041, -1.330), (s * 0.032, -1.310)] for s in (1, -1)]
        else:
            outs = [[(-L, -1.310), (-L + 0.016, -1.330), (L - 0.016, -1.330), (L, -1.310)]]
        for o in outs:
            cov.append(k.bevel(prism(tmp(), o, AY + dy - 0.0028, AY + dy + 0.0028, m_billet, "y"), 0.0009, 2))
    cov.append(cyl(tmp(), (0, AY, -1.312), (0, AY, -1.322), 0.026, m_billet, bev=0.0012))
    k.join("diff_cover", cov)
    for i, a in enumerate(cover_angles):
        x, y = polar(COVER_BOLT_R, a)
        k.fasten(f"diff_cover_{i + 1}", (x, y, Z_COVER_FACE - 0.012), (0, 0, 1), COVER_BOLT_D, 0.012, nut=False)
    # fill plug on the cover boss
    k.join("diff_fill_plug", [lathe(tmp(), [(0, 0), (0.015, 0), (0.015, 0.0025), (0, 0.0025)], (0, AY, -1.322), (0, 0, -1), m_blue, 32),
                              lathe(tmp(), [(0, 0.0025), (0.010, 0.0025), (0.010, 0.007), (0.0085, 0.008), (0, 0.008)],
                                    (0, AY, -1.322), (0, 0, -1), m_blue, 6)])
    # drain plug under the banjo
    k.join("diff_drain_plug", [lathe(tmp(), [(0, 0), (0.012, 0), (0.012, 0.002), (0, 0.002)], (0, DRAIN_Y, -1.190), (0, -1, 0), m_steel, 32),
                               lathe(tmp(), [(0, 0.002), (0.008, 0.002), (0.008, 0.007), (0.0068, 0.008), (0, 0.008)],
                                     (0, DRAIN_Y, -1.190), (0, -1, 0), m_steel, 6)])
    # axle vent
    k.join("axle_vent", [lathe(tmp(), [(0, 0), (0.0065, 0), (0.0065, 0.006), (0, 0.006)], (VENT_X, VENT_Y, AZ), (0, 1, 0), m_steel, 6),
                         lathe(tmp(), [(0, 0.006), (0.0035, 0.006), (0.0035, 0.012), (0.006, 0.012), (0.006, 0.019), (0.0045, 0.0205),
                                       (0, 0.0205)], (VENT_X, VENT_Y, AZ), (0, 1, 0), m_steel, 24)])

    # third member (bolted on the front face z = -1.100)
    TM_T = 0.012
    tm = [lathe(tmp(), [(0, Z_FRONT_FACE), (0.138, Z_FRONT_FACE), (0.138, Z_FRONT_FACE + TM_T), (0, Z_FRONT_FACE + TM_T)],
                (0, AY, 0), (0, 0, 1), m_alu, 96, bev=0.0015),
          lathe(tmp(), [(0, -1.094), (0.110, -1.094), (0.110, -1.088), (0.107, -1.080), (0.097, -1.072), (0.084, -1.066),
                        (0.072, -1.062), (0, -1.062)], (0, AY, 0), (0, 0, 1), m_alu, 96)]
    for a in range(18, 360, 36):        # cast webs between the flange bolts, buttressing the pinion support
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        fin = rprism(tmp(), (0, AY, 0), (c, s, 0), (0, 0, 1), (-s, c, 0),
                     [(0.0745, -1.056), (0.081, -1.056), (0.118, -1.082), (0.118, -1.091), (0.0745, -1.091)], -0.0045, 0.0045, m_alu)
        tm.append(k.bevel(fin, 0.0012, 2))
    k.join("third_member", tm)
    for i in range(10):
        x, y = polar(0.125, 36 * i)
        k.fasten(f"third_member_{i + 1}", (x, y, Z_FRONT_FACE + TM_T), (0, 0, -1), 0.010, TM_T, nut=False)

    # pinion support (bearing retainer) bolted to the third member nose, bored for the flange hub and seal
    lathe("pinion_support", [(0, -1.062), (0.060, -1.062), (0.060, -1.054), (0.039, -1.054), (0.036, -1.036), (0.036, -1.026),
                             (0.0297, -1.026), (0.0297, -1.031), (0.0225, -1.031), (0.0225, -1.040), (0, -1.040)],
          (0, PY, 0), (0, 0, 1), m_alu, 72, bev=0.0008)
    for i in range(5):
        x, y = polar(0.049, 90 + 72 * i, 0, PY)
        k.fasten(f"pinion_support_{i + 1}", (x, y, -1.054), (0, 0, -1), 0.008, 0.008, nut=False)
    lathe("pinion_seal", [(0.0217, -1.031), (0.030, -1.031), (0.030, -1.0245), (0.0217, -1.0245)], (0, PY, 0), (0, 0, 1), m_rub, 48)
    pf = lathe("pinion_flange", [(0, -1.040), (0.022, -1.040), (0.022, -1.010), (0.045, -1.010), (0.045, Z_PINION_FACE),
                                 (0, Z_PINION_FACE)], (0, PY, 0), (0, 0, 1), m_steel, 72)
    cut(pf, [hole("z", *polar(0.032, 45 + 90 * i, 0, PY), 0.0043, -1.010, Z_PINION_FACE) for i in range(4)])
    k.bevel(pf, 0.0008, 2)

    # ================================================================== wheel ends
    def wheel_end(sx):
        side = "right" if sx > 0 else "left"
        X = lambda v: sx * v
        ax = (sx, 0, 0)
        O = (0, AY, AZ)

        # bearing retainer plate + 4 bolts through the housing-end flange
        plate(f"axle_bearing_retainer_{side}", "x", end_outline, X(0.700), X(0.706), m_steel,
              holes=[(AY, AZ, 0.030)] + [(y, z, 0.0050) for y, z in end_bolts], bev=0.001)
        for i, (y, z) in enumerate(end_bolts):
            k.fasten(f"axle_retainer_{side}_{i + 1}", (X(0.706), y, z), (-sx, 0, 0), 0.010, 0.018)

        # axle shaft with hub flange (wheel face |x| = 0.780, pilot to 0.795)
        sh = k.lathe(f"axle_shaft_{side}", [(0, 0.700), (0.0303, 0.700), (0.0303, 0.712), (0.026, 0.716), (0.024, 0.758),
                                           (0.036, 0.770), (0.078, 0.770), (0.078, HUB_FACE), (0.035, HUB_FACE), (0.035, 0.795),
                                           (0.012, 0.795), (0.008, 0.790), (0, 0.790)], O, ax, m_steel, 80)
        studs = [(AY + STUD_PCD_R * math.sin(math.radians(90 + 72 * i)), AZ + STUD_PCD_R * math.cos(math.radians(90 + 72 * i)))
                 for i in range(5)]
        cut(sh, [hole("x", y, z, 0.0060, X(0.770), X(HUB_FACE), seg=20) for y, z in studs])
        k.smooth(k.bevel(sh, 0.001, 2), 24)
        for i, (y, z) in enumerate(studs):
            lathe(f"wheel_stud_{side}_{i + 1}", [(0, 0.766), (0.0085, 0.766), (0.0095, 0.767), (0.0095, 0.770), (0.0063, 0.770),
                                                (0.0063, 0.781), (0.0060, 0.782), (0.0060, 0.8185), (0.0048, STUD_TIP), (0, STUD_TIP)],
                  (0, y, z), ax, m_steel, 20)

        # brake disc: hat on the hub face, vented + drilled friction ring
        d = k.lathe(f"rear_brake_disc_{side}", [(0.0355, HUB_FACE), (0.081, HUB_FACE), (0.081, 0.727), (DISC_RI, 0.727), (DISC_RI, DISC_X0),
                                               (DISC_RO, DISC_X0), (DISC_RO, DISC_X1), (0.095, DISC_X1), (0.088, 0.738),
                                               (0.088, 0.787), (0.0355, 0.787)], O, ax, m_disc, 120)
        k.bevel(d, 0.0008, 2)
        NV = 36
        slots = []
        for i in range(NV):
            a = 2 * math.pi * i / NV
            slots.append(rprism(tmp(), O, (0, math.cos(a), math.sin(a)), (0, -math.sin(a), math.cos(a)), (1, 0, 0),
                                [(0.100, -0.0042), (0.176, -0.0085), (0.176, 0.0085), (0.100, 0.0042)],
                                min(X(0.7125), X(0.7215)), max(X(0.7125), X(0.7215)), None))
        cut(d, slots)
        drills = [hole("x", y, z, 0.0065, X(0.778), X(0.789), seg=20) for y, z in studs]
        for i in range(NV):
            for rr, off in ((0.112, 0.0), (0.131, 0.33), (0.150, 0.66)):
                if (i + int(off * 3)) % 3:
                    continue
                a = 2 * math.pi * (i + 0.5) / NV
                drills.append(hole("x", AY + rr * math.cos(a), AZ + rr * math.sin(a), 0.0032, X(DISC_X0), X(DISC_X1), seg=12))
        for i in range(10):                 # cooling holes through the hat wall
            a = math.radians(18 + 36 * i)
            drills.append(k.cyl(tmp(), (X(0.759), AY + 0.070 * math.cos(a), AZ + 0.070 * math.sin(a)),
                                (X(0.759), AY + 0.096 * math.cos(a), AZ + 0.096 * math.sin(a)), 0.0055, None, seg=16))
        cut(d, drills)
        k.smooth(d, 24)

        # ---- caliper (4-piston, fixed), inboard face on the bracket face 0.6674, centred z = -1.340
        # polar layout about the axle: th measured from straight back (-z) towards +y
        def pol(r, th):
            a = math.radians(th)
            return (AY + r * math.sin(a), AZ - r * math.cos(a))

        def sector(r0, r1, t0, t1, n=14, ch=0.0):
            do, di = (math.degrees(ch / r1), math.degrees(ch / r0)) if ch else (0, 0)
            out = [pol(r1, t0 + do + (t1 - t0 - 2 * do) * i / n) for i in range(n + 1)]
            inn = [pol(r0, t1 - di - (t1 - t0 - 2 * di) * i / n) for i in range(n + 1)]
            if ch:
                out = [pol(r1 - ch, t0)] + out + [pol(r1 - ch, t1)]
                inn = [pol(r0 + ch, t1)] + inn + [pol(r0 + ch, t0)]
            return out + inn

        XI0, XI1 = CAL_FACE, 0.693          # inboard half
        XO0, XO1 = 0.741, 0.767             # outboard half
        C_RI, C_RO, C_TH = 0.097, 0.200, 29.0
        pins = [pol(0.1755, -9), pol(0.1755, 9)]
        body = []
        for x0, x1 in ((XI0, XI1), (XO0, XO1)):
            body.append(plate(tmp(), "x", sector(C_RI, C_RO, -C_TH, C_TH, 16, ch=0.007), X(x0), X(x1), m_red,
                              holes=[(y, z, 0.0025) for y, z in pins], bev=0.002))
        for t0, t1, n in ((18, 30, 5), (-30, -18, 5), (-2.4, 2.4, 2)):      # bridge legs + centre tie over the disc edge
            body.append(k.bevel(prism(tmp(), sector(0.176 if n > 2 else 0.182, 0.2055, t0, t1, n, ch=0.003),
                                      X(XI0 + 0.001), X(XO1 - 0.001), m_red, "x"), 0.0015, 2))
        for th in (-10.5, 10.5):            # piston bores show as raised bosses on the outboard face
            y, z = pol(0.142, th)
            body.append(lathe(tmp(), [(0, XO1 - 0.002), (0.0205, XO1 - 0.002), (0.0205, XO1 + 0.003), (0.017, XO1 + 0.005),
                                      (0, XO1 + 0.005)], (0, y, z), ax, m_red, 48, bev=0.0008))
        body.append(k.box(tmp(), (X(XO1 + 0.001), AY, AZ - 0.142), (0.005, 0.007, 0.046), m_red, r=0.001))
        for th in (-22, 22):                # cast stiffening ribs on the outboard face
            y0, z0 = pol(0.112, th)
            y1, z1 = pol(0.186, th * 0.8)
            body.append(k.bevel(k.cyl(tmp(), (X(XO1 + 0.0005), y0, z0), (X(XO1 + 0.0005), y1, z1), 0.0045, m_red, seg=4), 0.001, 2))
        k.join(f"rear_caliper_{side}", body)
        for i, y in enumerate((0.300, 0.360)):
            k.fasten(f"rear_caliper_{side}_{i + 1}", (X(CAL_FACE - 0.020), y, -1.330), (sx, 0, 0), 0.010, 0.020, nut=False, thread=0.012)
        for i, (r, th) in enumerate(((0.190, -24.5), (0.190, 24.5), (0.106, -24), (0.106, 24))):   # bridge bolts
            y, z = pol(r, th)
            k.fasten(f"rear_caliper_bridge_{side}_{i + 1}", (X(XO1), y, z), (-sx, 0, 0), 0.006, 0.012, nut=False)

        # pads: steel backing plate (with pin ears) + friction material against the disc
        for nm, xb0, xb1, xa, xb in (("inner", XI1, XI1 + 0.004, XI1 + 0.003, DISC_X0), ("outer", XO0 - 0.004, XO0, DISC_X1, XO0 - 0.003)):
            bp = plate(tmp(), "x", hull(sector(0.101, 0.170, -16, 16) + circ(*pins[0], 0.0062, 12) + circ(*pins[1], 0.0062, 12)),
                       X(xb0), X(xb1), m_steel, holes=[(y, z, 0.0032) for y, z in pins], bev=0.0006)
            fr = prism(tmp(), hull(sector(0.103, 0.168, -15, 15)), X(xa), X(xb), m_pad, "x")
            k.join(f"rear_brake_pad_{nm}_{side}", [bp, fr])
        for i, (y, z) in enumerate(pins):
            lathe(f"rear_pad_pin_{side}_{i + 1}", [(0, 0.6705), (0.0028, 0.6705), (0.0028, XO1), (0.0048, XO1), (0.0048, XO1 + 0.0022),
                                                  (0, XO1 + 0.0022)], (0, y, z), ax, m_chrome, 16)
        # bleed nipples on the top bridge-leg end, crossover pipe on the bottom one
        c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
        ty, tz = pol(0.1905, 30)
        by, bz = pol(0.1905, -30)
        for nm, xc in (("inner", 0.681), ("outer", 0.753)):
            k.join(f"rear_bleed_nipple_{nm}_{side}",
                   [lathe(tmp(), [(0, -0.0006), (0.0045, -0.0006), (0.0045, 0.005), (0, 0.005)], (X(xc), ty, tz), (0, c30, s30), m_steel, 6),
                    lathe(tmp(), [(0, 0.005), (0.0026, 0.005), (0.0026, 0.010), (0.0034, 0.0105), (0.0034, 0.012), (0.0022, 0.013),
                                  (0, 0.013)], (X(xc), ty, tz), (0, c30, s30), m_steel, 16)])
            lathe(f"rear_crossover_fitting_{nm}_{side}", [(0, -0.0006), (0.0048, -0.0006), (0.0048, 0.007), (0.003, 0.008), (0, 0.008)],
                  (X(xc), by, bz), (0, -c30, s30), m_steel, 6)
        k.tube(f"rear_crossover_pipe_{side}", [(X(xx), by - c30 * dd, bz + s30 * dd) for xx, dd in
                                              ((0.681, 0.0055), (0.681, 0.016), (0.689, 0.022), (0.717, 0.024), (0.745, 0.022),
                                               (0.753, 0.016), (0.753, 0.0055))], 0.0024, m_steel, seg=12)

        # wheelie-bar cross pin with a retaining clip
        lathe(f"wheelie_bar_pin_{side}", [(0, 0.3655), (0.0085, 0.3655), (0.010, 0.3645), (0.010, 0.3625), (0.0060, 0.3625),
                                         (0.0060, 0.320), (0.0045, 0.3185), (0, 0.3185)], (0, WB[1], WB[2]), ax, m_chrome, 24)
        lathe(f"wheelie_bar_pin_clip_{side}", [(0.0057, 0.3275), (0.0105, 0.3275), (0.0105, 0.3257), (0.0057, 0.3257)],
              (0, WB[1], WB[2]), ax, m_steel, 24)

    for sx in (1, -1):
        wheel_end(sx)
    k.smooth(housing, 24)
