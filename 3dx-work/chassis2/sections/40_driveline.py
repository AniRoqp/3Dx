"""40_driveline — mid-plate, bellhousing, gearbox, mount, shifter, carbon driveshaft with U-joints.

Model coordinates: x right, y up, z front. Gearbox axis x = 0, y = 0.430 along z.
"""
import math

# ----------------------------------------------------------------------------- datums (PARTS.md)
AY = 0.430                       # gearbox axis height
PZ0, PZ1 = 0.956, 0.968          # mid-plate rear / front face
PLATE_X, PLATE_Y0, PLATE_Y1 = 0.325, 0.220, 0.640
BELL_R, BELL_BOLT_R = 0.205, 0.185
BELL_FL = 0.012                  # bellhousing front flange thickness
BELL_Z0 = 0.800                  # bellhousing rear face = gearbox front face
CASE_Z0, CASE_Z1 = 0.310, 0.788  # gearbox case rear face / front flange rear face
CASE_X, CASE_Y0, CASE_Y1 = 0.082, 0.338, 0.512
TAIL_Z0 = 0.135                  # tailhousing end / seal collar face (PARTS caps it at z >= 0.10); leaves 36 mm of slip barrel exposed
XM_TOP, XM_BOT, XM_Z = 0.265, 0.215, 0.450   # gearbox crossmember
C1 = (0.0, 0.430, 0.075)         # front U-joint centre
C2 = (0.0, 0.340, -0.950)        # rear U-joint centre
PINION_Z = -1.000
PINION_FL = 0.010               # axle pinion flange thickness (axle section); nuts sit behind it
TUBE_R = 0.045

# U-joint
TRUN_R, SHOULDER_R, CAP_R = 0.0085, 0.011, 0.0135
CAP_IN, CAP_OUT = 0.0275, 0.0455
BORE_R = CAP_R - 0.0003          # press fit in ears / saddles / straps
YOKE_R = 0.049                   # tube-yoke swing radius


def add(a, b, s=1.0):
    return (a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s)


def build(k):
    M = {
        "billet": k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9),
        "steel": k.mat("brushed_steel", 0x8D9096, 0.45, 0.9),
        "cast": k.mat("cast_alu_silver", 0xB9BDC3, 0.4, 0.85),
        "rubber": k.mat("rubber_black", 0x141414, 0.85, 0.0),
        "pad": k.mat("rubber_pad", 0x3A3632, 0.9, 0.0),
        "chrome": k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1.0),
        "carbon": k.mat("carbon_shaft", 0x17181A, 0.35, 0.3),
        "blue": k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        "braid": k.mat("braid_line", 0x8F949A, 0.5, 0.7),
    }
    AX = (0.0, AY, 0.0)
    Z = (0, 0, 1)

    def zl(name, prof, material, seg=64):
        """Lathe about the gearbox axis; profile = (radius, z)."""
        return k.lathe(name, prof, AX, Z, material, seg)

    def polar(r, deg, z):
        a = math.radians(deg)
        return (r * math.cos(a), AY + r * math.sin(a), z)

    def cut(ob, cutters):
        c = cutters[0] if len(cutters) == 1 else k.join("_cut_" + ob.name, cutters)
        return k.boolean(ob, c)

    def sm(ob, a=18):
        """Smooth shading that keeps bevel steps crisp, so flat faces stay flat."""
        return k.smooth(ob, angle=a)

    def flat_plate(ob, angle=18):
        """Per-face normals for a machined plate: drop the bevel's custom normals (they smear across the
        boolean n-gons), keep hole walls / bevel steps smooth-with-sharp-edges, shade the big faces flat."""
        me = ob.data
        for nm in ("custom_normal",):
            a = me.attributes.get(nm)
            if a is not None:
                me.attributes.remove(a)
        k.smooth(ob, angle=angle)
        for p in me.polygons:
            if p.area > 2e-4:
                p.use_smooth = False
        me.update()
        return ob

    def bead(name, rz, deg, r, material):
        """Round cast rib lying on a surface of revolution about the gearbox axis."""
        return k.tube(name, [polar(rr, deg, zz) for rr, zz in rz], r, material, seg=12)

    # ========================================================================= mid-plate
    plate = k.box("mid_plate", (0, (PLATE_Y0 + PLATE_Y1) / 2, (PZ0 + PZ1) / 2),
                  (2 * PLATE_X, PLATE_Y1 - PLATE_Y0, PZ1 - PZ0), M["billet"])
    zc = (PZ0 + PZ1) / 2
    cutters = []

    def hole(n, x, y, r, seg=40):
        cutters.append(k.cyl("_ph_" + n, (x, y, PZ0 - 0.01), (x, y, PZ1 + 0.01), r, None, seg=seg))

    for sx, sd in ((1, "r"), (-1, "l")):
        # top corner chamfer (clears the steering shaft support) and small bottom chamfer
        n = (0.080 * sx, 0.085, 0)
        ln = math.hypot(n[0], n[1])
        n = (n[0] / ln, n[1] / ln, 0)
        p0 = (0.2825 * sx, 0.600, zc)
        cutters.append(k.cyl("_pc_top_" + sd, p0, add(p0, n, 0.2), 0.3, None, seg=4))
        n2 = (0.7071 * sx, -0.7071, 0)
        p1 = (0.3125 * sx, 0.2325, zc)
        cutters.append(k.cyl("_pc_bot_" + sd, p1, add(p1, n2, 0.2), 0.3, None, seg=4))
        hole("exh_" + sd, 0.270 * sx, 0.300, 0.037, 64)
        for i, deg in enumerate((30, 150, 270)):
            a = math.radians(deg)
            hole(f"exb_{sd}{i}", 0.270 * sx + 0.047 * math.cos(a), 0.300 + 0.047 * math.sin(a), 0.0045, 20)
        for i, y in enumerate((0.375, 0.425)):
            hole(f"mnt_{sd}{i}", 0.300 * sx, y, 0.0047, 16)
        # lightening holes
        hole("lt1_" + sd, 0.268 * sx, 0.505, 0.024)
        hole("lt2_" + sd, 0.225 * sx, 0.575, 0.018)
        hole("lt3_" + sd, 0.150 * sx, 0.612, 0.012)
        hole("lt4_" + sd, 0.237 * sx, 0.400, 0.011)
        hole("dowel_" + sd, 0.1985 * sx, 0.430, 0.005, 20)
    hole("centre", 0, AY, 0.070, 72)
    bell_pts = [polar(BELL_BOLT_R, 22.5 + 45 * i, 0) for i in range(8)]
    for i, p in enumerate(bell_pts):
        hole(f"bell{i}", p[0], p[1], 0.0047, 16)
    # crank-flange relief ring of small holes inside the bell circle (weight + air)
    for i in range(8):
        p = polar(0.118, 45 * i, 0)
        hole(f"relief{i}", p[0], p[1], 0.016 if i % 2 == 0 else 0.010, 28)
    cut(plate, cutters)
    k.bevel(plate, 0.0012, 2, angle=40)
    flat_plate(plate)

    # plate -> frame tabs: 4 x M10, head on the plate front face, nut behind the 8 mm tab
    for sx, sd in ((1, "right"), (-1, "left")):
        for y, nm in ((0.425, "upper"), (0.375, "lower")):
            k.fasten(f"mid_plate_mount_{nm}_{sd}", (0.300 * sx, y, PZ1), (0, 0, -1), 0.010, (PZ1 - PZ0) + 0.008)

    # ========================================================================= bellhousing
    bz1 = PZ0 - BELL_FL
    bell = zl("_bell_body", [
        (0.022, BELL_Z0), (0.135, BELL_Z0), (0.135, 0.814), (0.120, 0.821), (0.168, 0.925), (0.168, bz1),
        (BELL_R, bz1), (BELL_R, PZ0), (0.152, PZ0), (0.152, 0.935), (0.100, 0.828), (0.022, 0.828)], M["cast"], 96)
    cut(bell, [k.cyl(f"_bh{i}", (p[0], p[1], bz1 - 0.01), (p[0], p[1], PZ0 + 0.01), 0.0047, None, seg=16)
               for i, p in enumerate(bell_pts)])
    sm(k.bevel(bell, 0.0015, 2, angle=30))
    pieces = [bell]
    for i in range(8):
        if i == 6:
            continue                                   # inspection boss lives at the bottom
        pieces.append(bead(f"_bell_rib{i}", [(0.1215, 0.822), (0.145, 0.874), (0.1675, 0.924), (0.1675, bz1 + 0.001)],
                           45 * i, 0.0055, M["cast"]))
    # rear neck ring (cast stiffening band) and inspection boss
    pieces.append(zl("_bell_band", [(0.140, 0.866), (0.1475, 0.866), (0.1485, 0.874), (0.143, 0.874)], M["cast"], 96))
    boss_y0 = 0.280
    pieces.append(k.box("_bell_insp_boss", (0, (boss_y0 + 0.300) / 2, 0.870), (0.060, 0.300 - boss_y0, 0.030), M["cast"], r=0.002))
    # clutch slave pad on the left flank (flat machined pad with bleed fitting)
    pieces.append(k.cyl("_bell_slave_pad", (-0.120, 0.445, 0.880), (-0.156, 0.445, 0.880), 0.018, M["cast"], seg=40))
    for q in pieces[-2:]:
        sm(q)
    bell = k.join("bellhousing", pieces)
    # bell -> plate: 8 x M10 through plate + flange, nuts on the flange rear face
    for i, p in enumerate(bell_pts):
        k.fasten(f"bellhousing_{i + 1}", (p[0], p[1], PZ1), (0, 0, -1), 0.010, (PZ1 - PZ0) + BELL_FL)
    # inspection cover, 2 x M6
    cov = k.box("bellhousing_inspection_cover", (0, boss_y0 - 0.0015, 0.870), (0.058, 0.003, 0.026), M["steel"])
    cut(cov, [k.cyl(f"_ich{s}", (0.021 * s, boss_y0 - 0.01, 0.870), (0.021 * s, boss_y0 + 0.01, 0.870), 0.0034, None, seg=16) for s in (1, -1)])
    sm(k.bevel(cov, 0.0006, 2))
    for s, sd in ((1, "right"), (-1, "left")):
        k.fasten(f"inspection_cover_{sd}", (0.021 * s, boss_y0 - 0.003, 0.870), (0, 1, 0), 0.006, 0.003, nut=False)
    # clutch slave bleed fitting on the pad (hex body + nipple), sits flat on the pad face
    sl = k.lathe("_slave_hex", [(0, 0), (0.008, 0), (0.008, 0.007), (0.006, 0.008), (0, 0.008)], (-0.156, 0.445, 0.880), (-1, 0, 0), M["blue"], 6)
    sn = k.lathe("_slave_nip", [(0, 0.0075), (0.0035, 0.0075), (0.0035, 0.014), (0.0045, 0.0155), (0.003, 0.018), (0, 0.018)],
                 (-0.156, 0.445, 0.880), (-1, 0, 0), M["blue"], 24)
    k.join("clutch_bleed_fitting", [sl, sn])

    # ========================================================================= gearbox case
    cy = (CASE_Y0 + CASE_Y1) / 2
    cz = (CASE_Z0 + CASE_Z1) / 2
    pieces = [k.box("_case_body", (0, cy, cz + 0.001), (2 * CASE_X, CASE_Y1 - CASE_Y0, CASE_Z1 - CASE_Z0 + 0.002), M["cast"], r=0.016)]
    ff = zl("_case_front_flange", [(0, CASE_Z1), (0.133, CASE_Z1), (0.133, BELL_Z0), (0, BELL_Z0)], M["cast"], 96)
    sm(k.bevel(ff, 0.0012, 2))
    pieces.append(ff)
    rf = zl("_case_rear_flange", [(0, CASE_Z0), (0.092, CASE_Z0), (0.092, CASE_Z0 + 0.014), (0, CASE_Z0 + 0.014)], M["cast"], 96)
    sm(k.bevel(rf, 0.0012, 2))
    pieces.append(rf)
    # input bearing retainer snout through the bell rear wall
    pieces.append(zl("_case_snout", [(0, BELL_Z0 - 0.002), (0.0210, BELL_Z0 - 0.002), (0.0210, 0.895), (0, 0.895)], M["cast"], 48))
    # wrap-around ribs (sides + bottom; the top stays flat for the cover)
    for i, z in enumerate((0.365, 0.515, 0.590, 0.665, 0.740)):
        pieces.append(k.box(f"_case_hoop{i}", (0, (0.3315 + 0.498) / 2, z), (2 * CASE_X + 0.012, 0.498 - 0.3315, 0.008), M["cast"], r=0.0025))
    # longitudinal side ribs
    for sx in (1, -1):
        for j, y in enumerate((0.385, 0.475)):
            pieces.append(k.box(f"_case_rib{sx}{j}", (sx * (CASE_X + 0.002), y, cz), (0.008, 0.007, CASE_Z1 - CASE_Z0 - 0.03), M["cast"], r=0.0025))
        # corner webs from the front flange down to the body
        pieces.append(k.tube(f"_case_web{sx}", [(sx * 0.126, AY, CASE_Z1 + 0.002), (sx * 0.105, AY, 0.770), (sx * 0.084, AY, 0.735)],
                             [0.006, 0.0055, 0.005], M["cast"], seg=12))
    # mount foot under the case, with webs
    foot_y = 0.306
    pieces.append(k.box("_case_foot", (0, (foot_y + 0.345) / 2, XM_Z), (0.140, 0.345 - foot_y, 0.070), M["cast"], r=0.004))
    for sx in (1, -1):
        pieces.append(k.box(f"_case_foot_web{sx}", (sx * 0.074, 0.327, XM_Z), (0.012, 0.030, 0.052), M["cast"], r=0.003))
    # plug bosses: fill (right flank), drain (bottom), reverse switch (left flank)
    FILL = (CASE_X + 0.008, 0.430, 0.615)
    pieces.append(k.cyl("_case_fill_boss", (CASE_X - 0.004, FILL[1], FILL[2]), FILL, 0.017, M["cast"], seg=40))
    DRAIN = (0.0, 0.3315, 0.628)
    pieces.append(k.cyl("_case_drain_boss", (0, CASE_Y0 + 0.004, DRAIN[2]), DRAIN, 0.017, M["cast"], seg=40))
    REV = (-(CASE_X + 0.008), 0.430, 0.400)
    pieces.append(k.cyl("_case_rev_boss", (-(CASE_X - 0.004), REV[1], REV[2]), REV, 0.015, M["cast"], seg=40))
    for q in pieces:
        if q.name in ("_case_snout", "_case_fill_boss", "_case_drain_boss", "_case_rev_boss"):
            sm(q)
    case = k.join("gearbox_case", pieces)

    # side access covers (both flanks), 4 x M5 each
    for sx, sd in ((1, "right"), (-1, "left")):
        xo = sx * (CASE_X + 0.004)
        sc = k.box(f"gearbox_side_cover_{sd}", (sx * (CASE_X + 0.002), 0.430, 0.7025), (0.004, 0.064, 0.055), M["steel"])
        pts = [(0.430 + a * 0.025, 0.7025 + b * 0.0205) for a in (1, -1) for b in (1, -1)]
        cut(sc, [k.cyl(f"_sch{sd}{i}", (xo - sx * 0.01, y, z), (xo + sx * 0.01, y, z), 0.0029, None, seg=12) for i, (y, z) in enumerate(pts)])
        sm(k.bevel(sc, 0.001, 2))
        for i, (y, z) in enumerate(pts):
            k.fasten(f"gearbox_side_cover_{sd}_{i + 1}", (xo, y, z), (-sx, 0, 0), 0.005, 0.004, nut=False)

    # riveted ID tag on the left flank
    tag = k.box("gearbox_id_tag", (-(CASE_X + 0.0006), 0.430, 0.552), (0.0012, 0.022, 0.040), M["billet"])
    for i, zz in enumerate((0.537, 0.567)):
        k.fasten(f"gearbox_id_tag_{i + 1}", (-(CASE_X + 0.0012), 0.430, zz), (1, 0, 0), 0.003, 0.0012, nut=False, washer=False)

    # case front flange -> bellhousing: 6 x M10 blind
    for i, deg in enumerate((90, 160, 200, 270, 340, 20)):
        p = polar(0.119, deg, CASE_Z1)
        k.fasten(f"gearbox_to_bell_{i + 1}", p, (0, 0, 1), 0.010, BELL_Z0 - CASE_Z1, nut=False)

    # input shaft + clutch release bearing (seen through the plate bore)
    sm(k.bevel(zl("gearbox_input_shaft", [(0, 0.8945), (0.0125, 0.8945), (0.0125, 0.930), (0.0105, 0.932), (0.0105, 0.940),
                                        (0.0080, 0.942), (0.0080, 0.951), (0, 0.951)], M["steel"], 40), 0.0005, 2))
    sm(k.bevel(zl("clutch_release_bearing", [(0.0207, 0.858), (0.030, 0.858), (0.030, 0.866), (0.037, 0.868), (0.037, 0.884),
                                           (0.031, 0.888), (0.0207, 0.888)], M["steel"], 64), 0.0006, 2))

    # plugs and switch (sit flat on their bosses)
    def plug(name, p, d, r_fl, r_hex, h, material):
        fl = k.lathe("_pf_" + name, [(0, 0), (r_fl, 0), (r_fl, 0.0022), (0, 0.0022)], p, d, material, 32)
        hx = k.lathe("_ph_" + name, [(0, 0.002), (r_hex, 0.002), (r_hex, h - 0.0012), (r_hex * 0.85, h), (0, h)], p, d, material, 6)
        return [sm(fl), hx]
    k.join("gearbox_fill_plug", plug("fill", FILL, (1, 0, 0), 0.0135, 0.0095, 0.010, M["blue"]))
    k.join("gearbox_drain_plug", plug("drain", DRAIN, (0, -1, 0), 0.0135, 0.0095, 0.010, M["steel"]))
    rs = plug("rev", REV, (-1, 0, 0), 0.0115, 0.0085, 0.009, M["steel"])
    rs.append(k.lathe("_rev_body", [(0, 0.0085), (0.0065, 0.0085), (0.0065, 0.020), (0.0050, 0.0215), (0, 0.0215)], REV, (-1, 0, 0), M["rubber"], 24))
    k.join("gearbox_reverse_switch", rs)

    # ------------------------------------------------------------------------- top cover
    COV_Y0, COV_Y1 = CASE_Y1, CASE_Y1 + 0.010
    cover = k.box("_cover_plate", (0, (COV_Y0 + COV_Y1) / 2, 0.550), (0.124, COV_Y1 - COV_Y0, 0.400), M["cast"])
    cov_bolts = [(sx * 0.054, z) for sx in (1, -1) for z in (0.365, 0.460, 0.555, 0.650, 0.737)]
    cut(cover, [k.cyl(f"_cvh{i}", (x, COV_Y0 - 0.01, z), (x, COV_Y1 + 0.01, z), 0.0034, None, seg=16) for i, (x, z) in enumerate(cov_bolts)])
    sm(k.bevel(cover, 0.002, 3))
    pieces = [cover]
    pieces.append(k.box("_cover_spine", (0, COV_Y1 + 0.002, 0.600), (0.008, 0.006, 0.280), M["cast"], r=0.002))
    for i, z in enumerate((0.490, 0.600, 0.700)):
        pieces.append(k.box(f"_cover_xrib{i}", (0, COV_Y1 + 0.0015, z), (0.088, 0.005, 0.006), M["cast"], r=0.002))
    pieces.append(k.cyl("_cover_breather_boss", (0.028, COV_Y1 - 0.001, 0.727), (0.028, COV_Y1 + 0.003, 0.727), 0.009, M["cast"], seg=32))
    sm(pieces[-1])
    cover = k.join("gearbox_top_cover", pieces)
    CLIP_T = 0.002                                     # P-clip tab thickness under two of the left cover bolts
    CLIP_BOLTS = {5: "speed_sensor", 6: "reverse_switch"}   # cov_bolts index -> lead it holds (x -0.054, z 0.365 / 0.460)
    for i, (x, z) in enumerate(cov_bolts):
        up_ = CLIP_T if i in CLIP_BOLTS else 0.0
        k.fasten(f"top_cover_{i + 1}", (x, COV_Y1 + up_, z), (0, -1, 0), 0.006, COV_Y1 - COV_Y0 + up_, nut=False, thread=0.008)

    def lead_connector(tag, zc_):
        """Moulded 2-pin connector on the end of a sensor lead, parked in a P-clip under a top-cover bolt.
        The connector lies along z over the left case shoulder; lead enters from the rear (-z).
        Returns the point where the lead enters the strain-relief boot."""
        cx, cyy = -0.0725, COV_Y1 - 0.0005
        o = (cx, cyy, zc_)
        body = k.lathe(f"_con_body_{tag}", [(0, -0.026), (0.0034, -0.026), (0.0040, -0.020), (0.0046, -0.0195), (0.0046, -0.0165), (0.0040, -0.016),
                                            (0.0046, -0.0155), (0.0046, -0.0125), (0.0040, -0.012), (0.0060, -0.008), (0.0060, 0.008), (0, 0.008)],
                       o, Z, M["rubber"], 32)
        sm(body)
        head = k.box(f"_con_head_{tag}", (cx, cyy, zc_ + 0.016), (0.0135, 0.0105, 0.018), M["rubber"], r=0.0012)
        # two pin cavities in the mating face
        cut(head, [k.box(f"_con_cav_{tag}{j}", (cx + j * 0.0030, cyy, zc_ + 0.0235), (0.0036, 0.0050, 0.008), None) for j in (1, -1)])
        latch = k.box(f"_con_latch_{tag}", (cx, cyy + 0.0060, zc_ + 0.0135), (0.0060, 0.0030, 0.011), M["rubber"], r=0.0008)
        pins = [k.cyl(f"_con_pin_{tag}{j}", (cx + j * 0.0030, cyy, zc_ + 0.0185), (cx + j * 0.0030, cyy, zc_ + 0.0235), 0.0008, M["chrome"], seg=10) for j in (1, -1)]
        k.join(f"{tag}_connector", [body, head, latch] + pins)
        # P-clip: steel band round the connector barrel + flat tab under the cover bolt
        band = k.lathe(f"_clip_band_{tag}", [(0.0058, -0.0045), (0.0075, -0.0045), (0.0075, 0.0045), (0.0058, 0.0045)], o, Z, M["steel"], 40)
        tab = k.box(f"_clip_tab_{tag}", (-0.0555, COV_Y1 + CLIP_T / 2, zc_), (0.0210, CLIP_T, 0.0130), M["steel"])
        k.boolean(band, tab, "UNION")
        cut(band, [k.cyl(f"_clip_hole_{tag}", (-0.054, COV_Y1 - 0.01, zc_), (-0.054, COV_Y1 + 0.01, zc_), 0.0034, None, seg=16)])
        band.name = f"{tag}_lead_p_clip"
        band.data.name = band.name
        sm(k.bevel(band, 0.0004, 1))
        return (cx, cyy, zc_ - 0.0255)
    BR = (0.028, COV_Y1 + 0.003, 0.727)
    br = [k.lathe("_br_hex", [(0, 0), (0.007, 0), (0.007, 0.005), (0, 0.005)], BR, (0, 1, 0), M["steel"], 6),
          k.lathe("_br_cap", [(0, 0.0045), (0.0035, 0.0045), (0.0035, 0.009), (0.0075, 0.009), (0.0075, 0.014), (0.006, 0.0155), (0, 0.0155)],
                  BR, (0, 1, 0), M["steel"], 28)]
    k.join("gearbox_breather", br)

    # ------------------------------------------------------------------------- shifter
    SZ = 0.400
    SB_Y0, SB_Y1 = COV_Y1, COV_Y1 + 0.012
    sbase = k.box("_shift_base", (0, (SB_Y0 + SB_Y1) / 2, SZ), (0.072, SB_Y1 - SB_Y0, 0.084), M["billet"])
    sh_bolts = [(sx * 0.029, SZ + sz * 0.035) for sx in (1, -1) for sz in (1, -1)]
    cut(sbase, [k.cyl(f"_sbh{i}", (x, SB_Y0 - 0.01, z), (x, SB_Y1 + 0.01, z), 0.0034, None, seg=16) for i, (x, z) in enumerate(sh_bolts)])
    sm(k.bevel(sbase, 0.0025, 3))
    tower = k.lathe("_shift_tower", [(0, SB_Y1 - 0.001), (0.0150, SB_Y1 - 0.001), (0.0150, SB_Y1 + 0.014), (0.0105, SB_Y1 + 0.022), (0, SB_Y1 + 0.022)],
                    (0, 0, SZ), (0, 1, 0), M["billet"], 40)
    k.join("shifter_base", [sbase, sm(tower)])
    for i, (x, z) in enumerate(sh_bolts):
        k.fasten(f"shifter_base_{i + 1}", (x, SB_Y1, z), (0, -1, 0), 0.006, SB_Y1 - SB_Y0, nut=False, thread=0.007)
    ty = SB_Y1 + 0.022
    k.tube("shifter_lever", [(0, ty - 0.0005, SZ), (0, ty + 0.025, SZ), (0, ty + 0.050, SZ), (0, ty + 0.075, SZ), (0, ty + 0.100, SZ - 0.0125),
                             (0, ty + 0.125, SZ - 0.025), (0, ty + 0.142, SZ - 0.025), (0, ty + 0.158, SZ - 0.025)], 0.006, M["chrome"], seg=20)
    b0 = SB_Y1
    outer = [(0.031, b0), (0.031, b0 + 0.004), (0.025, b0 + 0.012), (0.028, b0 + 0.018), (0.021, b0 + 0.026), (0.024, b0 + 0.032),
             (0.017, b0 + 0.040), (0.020, b0 + 0.046), (0.013, b0 + 0.054), (0.0145, b0 + 0.060), (0.0095, b0 + 0.066), (0.0095, b0 + 0.074)]
    inner = [(0.0057, b0 + 0.074), (0.0057, b0 + 0.067), (0.0105, b0 + 0.0595), (0.0095, b0 + 0.0545), (0.0165, b0 + 0.0455),
             (0.0135, b0 + 0.0405), (0.0205, b0 + 0.0315), (0.0175, b0 + 0.0265), (0.0245, b0 + 0.0175), (0.0215, b0 + 0.0125),
             (0.0275, b0 + 0.004), (0.0275, b0)]
    k.smooth(k.lathe("shifter_boot", outer + inner, (0, 0, SZ), (0, 1, 0), M["rubber"], 48), angle=50)
    KZ = SZ - 0.025
    ky = ty + 0.162
    k.lathe("shifter_knob_jam_nut", [(0.0057, ky - 0.012), (0.0095, ky - 0.012), (0.0095, ky - 0.0045), (0.0057, ky - 0.0045)], (0, 0, KZ), (0, 1, 0), M["steel"], 6)
    kn = k.lathe("shifter_knob", [(0, ky - 0.0045), (0.0085, ky - 0.0045), (0.0125, ky), (0.0185, ky + 0.012), (0.0195, ky + 0.020),
                                  (0.0165, ky + 0.029), (0.0090, ky + 0.0345), (0, ky + 0.036)], (0, 0, KZ), (0, 1, 0), M["rubber"], 40)
    k.subsurf(kn, 1)

    # ------------------------------------------------------------------------- rubber mount on the crossmember
    LP_Y1 = XM_TOP + 0.010
    UP_Y0 = foot_y - 0.009
    lp = k.box("gearbox_mount_lower_plate", (0, (XM_TOP + LP_Y1) / 2, XM_Z), (0.130, LP_Y1 - XM_TOP, 0.060), M["steel"])
    sm(k.bevel(lp, 0.002, 2))
    up = k.box("gearbox_mount_upper_plate", (0, (UP_Y0 + foot_y) / 2, XM_Z), (0.140, foot_y - UP_Y0, 0.064), M["steel"])
    cut(up, [k.cyl(f"_uph{s}", (0.055 * s, UP_Y0 - 0.01, XM_Z), (0.055 * s, foot_y + 0.01, XM_Z), 0.0045, None, seg=16) for s in (1, -1)])
    sm(k.bevel(up, 0.002, 2))
    rb = k.box("_mount_rubber_core", (0, (LP_Y1 + UP_Y0) / 2, XM_Z), (0.060, UP_Y0 - LP_Y1 + 0.001, 0.050), M["pad"], r=0.004)
    w1 = k.box("_mount_rubber_wing_a", (0, LP_Y1 + 0.0035, XM_Z), (0.072, 0.008, 0.054), M["pad"], r=0.0025)
    w2 = k.box("_mount_rubber_wing_b", (0, UP_Y0 - 0.0035, XM_Z), (0.072, 0.008, 0.054), M["pad"], r=0.0025)
    k.join("gearbox_mount_rubber", [rb, w1, w2])
    for s, sd in ((1, "right"), (-1, "left")):
        k.fasten(f"gearbox_mount_crossmember_{sd}", (0.040 * s, XM_BOT, XM_Z), (0, 1, 0), 0.010, XM_TOP - XM_BOT, nut=False, thread=0.009)
        k.fasten(f"gearbox_mount_foot_{sd}", (0.055 * s, UP_Y0, XM_Z), (0, 1, 0), 0.008, foot_y - UP_Y0, nut=False)

    # ========================================================================= tailhousing
    TF = CASE_Z0 - 0.012
    tail = zl("_tail_body", [(0, CASE_Z0), (0.085, CASE_Z0), (0.085, TF), (0.060, TF), (0.057, 0.290), (0.042, TAIL_Z0 + 0.060), (0.040, TAIL_Z0 + 0.026),
                             (0.036, TAIL_Z0 + 0.022), (0.036, TAIL_Z0), (0.0305, TAIL_Z0), (0.0305, TAIL_Z0 + 0.012), (0.0215, TAIL_Z0 + 0.012),
                             (0.0215, 0.245), (0, 0.245)], M["cast"], 72)
    tail_pts = [polar(0.073, 60 * i, 0) for i in range(6)]
    cut(tail, [k.cyl(f"_th{i}", (p[0], p[1], TF - 0.01), (p[0], p[1], CASE_Z0 + 0.01), 0.0045, None, seg=16) for i, p in enumerate(tail_pts)])
    sm(k.bevel(tail, 0.0012, 2, angle=30))
    pieces = [tail]
    for i in range(6):
        if i == 2 or i == 3:
            continue          # speed sensor boss between these
        pieces.append(bead(f"_tail_rib{i}", [(0.0585, 0.292), (0.0505, 0.2445), (0.0425, TAIL_Z0 + 0.062), (0.0405, TAIL_Z0 + 0.028)], 30 + 60 * i, 0.0042, M["cast"]))
    SS = (-0.068, 0.430, 0.215)
    pieces.append(k.box("_tail_sensor_boss", (-0.050, 0.430, 0.215), (0.036, 0.036, 0.058), M["cast"], r=0.003))
    pieces.append(zl("_tail_seal_band", [(0.0355, TAIL_Z0 + 0.004), (0.0385, TAIL_Z0 + 0.004), (0.0385, TAIL_Z0 + 0.018), (0.0355, TAIL_Z0 + 0.018)], M["cast"], 64))
    sm(pieces[-1])
    tail = k.join("gearbox_tailhousing", pieces)
    for i, p in enumerate(tail_pts):
        k.fasten(f"tailhousing_{i + 1}", (p[0], p[1], TF), (0, 0, 1), 0.008, CASE_Z0 - TF, nut=False)
    # output seal: steel shell pressed in the bore, rubber lip on the slip-yoke barrel
    k.smooth(zl("output_seal", [(0.0188, TAIL_Z0 + 0.0035), (0.0225, TAIL_Z0 + 0.0010), (0.0308, TAIL_Z0 + 0.0010), (0.0308, TAIL_Z0 + 0.0115), (0.0245, TAIL_Z0 + 0.0115),
                                (0.0245, TAIL_Z0 + 0.0060), (0.0188, TAIL_Z0 + 0.0075)],
                M["rubber"], 64))
    # speed sensor on the left boss: flange plate + body + connector, one M6
    sp = k.box("_ss_flange", (SS[0] - 0.0025, 0.430, 0.217), (0.005, 0.026, 0.050), M["rubber"])
    cut(sp, [k.cyl("_ssh", (SS[0] - 0.01, 0.430, 0.234), (SS[0] + 0.01, 0.430, 0.234), 0.0034, None, seg=16)])
    sm(k.bevel(sp, 0.0015, 2))
    sb = k.lathe("_ss_body", [(0, 0.004), (0.0105, 0.004), (0.0105, 0.014), (0.0085, 0.0155), (0.0085, 0.024), (0, 0.024)], (SS[0], 0.430, 0.206), (-1, 0, 0), M["rubber"], 28)
    k.join("speed_sensor", [sp, sm(sb)])
    k.fasten("speed_sensor", (SS[0] - 0.005, 0.430, 0.234), (1, 0, 0), 0.006, 0.005, nut=False)
    # speed sensor lead: up over the case shoulder to its own 2-pin connector, P-clipped to a top-cover bolt
    w0 = (SS[0] - 0.0235, 0.430, 0.206)
    e_ss = lead_connector("speed_sensor", 0.365)
    k.tube("speed_sensor_wire", [w0, (w0[0] - 0.008, 0.4305, 0.2065), (w0[0] - 0.016, 0.438, 0.212), (-0.109, 0.470, 0.245), (-0.103, 0.500, 0.285),
                                 (-0.088, 0.518, 0.312), (e_ss[0] - 0.003, e_ss[1] + 0.001, e_ss[2] - 0.012), (e_ss[0], e_ss[1], e_ss[2] - 0.004), (e_ss[0], e_ss[1], e_ss[2] + 0.0003)],
           0.0026, M["rubber"], seg=10)
    # reverse switch: its own short pigtail to a second connector on the next cover bolt
    w1p = (REV[0] - 0.0210, REV[1], REV[2])
    e_rs = lead_connector("reverse_switch", 0.460)
    k.tube("reverse_switch_pigtail", [w1p, (w1p[0] - 0.008, 0.4305, 0.4005), (w1p[0] - 0.014, 0.440, 0.403), (-0.114, 0.475, 0.412), (-0.100, 0.505, 0.421),
                                      (e_rs[0] - 0.006, e_rs[1] + 0.002, e_rs[2] - 0.008), (e_rs[0], e_rs[1], e_rs[2] - 0.004), (e_rs[0], e_rs[1], e_rs[2] + 0.0003)],
           0.0026, M["rubber"], seg=10)

    # ========================================================================= driveshaft
    L = math.dist(C1, C2)
    u = tuple((C2[i] - C1[i]) / L for i in range(3))          # shaft axis, front -> rear
    v = (0.0, -u[2], u[1])                                     # perpendicular in the y-z plane (points up)
    X = (1, 0, 0)

    def strap_yoke_blocks(tag, C, s):
        """Two saddle blocks + bridge of a strap-type yoke whose body is on the s*z side of joint centre C."""
        out = []
        for sx in (1, -1):
            b = k.box(f"_{tag}_blk{sx}", (sx * 0.0355, C[1], C[2] + s * 0.012), (0.017, 0.059, 0.024), M["steel"], r=0.0015)
            out.append(b)
        out.append(k.box(f"_{tag}_bridge", (0, C[1], C[2] + s * 0.0195), (0.086, 0.040, 0.009), M["steel"], r=0.0015))
        return out

    def straps(tag, C, s):
        for sx, sd in ((1, "right"), (-1, "left")):
            band = k.lathe(f"_{tag}_band_{sd}", [(BORE_R, 0.029), (0.0158, 0.029), (0.0158, 0.043), (BORE_R, 0.043)], (0, C[1], C[2]), (sx, 0, 0), M["steel"], 48)
            k.boolean(band, k.box(f"_{tag}_bandcut_{sd}", (sx * 0.036, C[1], C[2] + s * 0.02), (0.03, 0.08, 0.04), None))
            for sy in (1, -1):
                ear = k.box(f"_{tag}_ear_{sd}{sy}", (sx * 0.036, C[1] + sy * 0.02175, C[2] - s * 0.0015), (0.014, 0.0155, 0.003), M["steel"])
                k.boolean(band, ear, "UNION")
            cut(band, [k.cyl(f"_{tag}_sh_{sd}{sy}", (sx * 0.036, C[1] + sy * 0.0225, C[2] - 0.01), (sx * 0.036, C[1] + sy * 0.0225, C[2] + 0.01), 0.0034, None, seg=16)
                       for sy in (1, -1)])
            band.name = f"ujoint_strap_{tag}_{sd}"
            band.data.name = band.name
            sm(band)
            for sy, nm in ((1, "upper"), (-1, "lower")):
                k.fasten(f"ujoint_strap_{tag}_{sd}_{nm}", (sx * 0.036, C[1] + sy * 0.0225, C[2] - s * 0.003), (0, 0, s), 0.006, 0.003, nut=False)

    def tube_yoke(name, C, d, material):
        """Bonded aluminium tube yoke: ears on +/-v, body along d from the joint centre C."""
        S = k.lathe("_ty_s_" + name, [(0.0275, -0.0215), (YOKE_R, -0.0215), (YOKE_R, 0.040), (0.0472, 0.047), (0.0472, 0.053), (TUBE_R, 0.055),
                                      (TUBE_R, 0.075), (0.0413, 0.075), (0.0413, 0.110), (0.036, 0.110), (0.036, 0.052), (0, 0.046), (0, 0.031),
                                      (0.0275, 0.031)], C, d, material, 72)
        keep = k.cyl("_ty_lug_" + name, add(C, v, -0.07), add(C, v, 0.07), 0.0195, None, seg=48)
        slab = k.cyl("_ty_slab_" + name, (-0.0192, C[1], C[2]), (0.0192, C[1], C[2]), 0.25, None, seg=32)
        k.boolean(slab, k.cyl("_ty_half_" + name, add(C, d, 0.002), add(C, d, 0.06), 0.12, None, seg=32), "INTERSECT")
        k.boolean(keep, slab, "UNION")
        k.boolean(keep, k.cyl("_ty_rest_" + name, add(C, d, 0.0305), add(C, d, 0.2), 0.1, None, seg=32), "UNION")
        k.boolean(S, keep, "INTERSECT")
        k.boolean(S, k.cyl("_ty_bore_" + name, add(C, v, -0.07), add(C, v, 0.07), BORE_R, None, seg=40))
        lugs = S
        lugs.name = name
        lugs.data.name = name
        sm(lugs)
        return lugs

    def ujoint(tag, C, d):
        """Cross, 4 caps, 4 seals, 2 snap rings (tube-yoke side), grease nipple. d = direction to the tube yoke."""
        hub = k.cyl(f"_x_hub_{tag}", add(C, u, -0.009), add(C, u, 0.009), 0.0145, M["steel"], seg=40)
        sm(k.bevel(hub, 0.002, 2))
        pcs = [hub]
        for nm, a in (("x", X), ("v", v)):
            pcs.append(k.cyl(f"_x_tr_{tag}{nm}", add(C, a, -0.0420), add(C, a, 0.0420), TRUN_R, M["steel"], seg=32))
            pcs.append(k.cyl(f"_x_sh_{tag}{nm}", add(C, a, -0.0265), add(C, a, 0.0265), SHOULDER_R, M["steel"], seg=32))
        for q in pcs[1:]:
            sm(q)
        k.join(f"ujoint_cross_{tag}", pcs)
        for nm, a in (("right", X), ("left", (-1, 0, 0)), ("upper", v), ("lower", (-v[0], -v[1], -v[2]))):
            sm(k.bevel(k.lathe(f"ujoint_cap_{tag}_{nm}", [(TRUN_R - 0.0003, CAP_IN), (CAP_R, CAP_IN), (CAP_R, CAP_OUT), (0, CAP_OUT), (0, 0.0425), (TRUN_R - 0.0003, 0.0425)],
                            C, a, M["chrome"], 40), 0.0006, 2))
            k.lathe(f"ujoint_seal_{tag}_{nm}", [(SHOULDER_R - 0.0003, 0.0245), (0.0128, 0.0245), (0.0128, CAP_IN), (SHOULDER_R - 0.0003, CAP_IN)], C, a, M["rubber"], 32)
            if nm in ("upper", "lower"):
                k.lathe(f"ujoint_snap_ring_{tag}_{nm}", [(0.0085, CAP_OUT), (CAP_R, CAP_OUT), (CAP_R, CAP_OUT + 0.0012), (0.0085, CAP_OUT + 0.0012)], C, a, M["steel"], 32)
        k.lathe(f"grease_nipple_ujoint_{tag}", [(0, 0.0088), (0.0032, 0.0088), (0.0032, 0.0125), (0.0018, 0.0132), (0.0027, 0.0148), (0.0018, 0.0165), (0, 0.0165)],
                C, d, M["steel"], 6)

    # --- front joint: slip yoke (strap type) in the tailhousing, tube yoke bonded in the carbon tube
    sy = strap_yoke_blocks("slip", C1, 1)
    slip = sy[0]
    for p in sy[1:]:
        k.boolean(slip, p, "UNION")
    k.boolean(slip, k.lathe("_slip_barrel", [(0, 0.097), (0.0190, 0.097), (0.0190, 0.203), (0.0175, 0.205), (0.011, 0.205), (0.011, 0.120), (0, 0.120)], (0, C1[1], 0), Z, M["steel"], 48), "UNION")
    k.boolean(slip, k.cyl("_slip_saddle", (-0.06, C1[1], C1[2]), (0.06, C1[1], C1[2]), BORE_R, None, seg=40))
    slip.name = "slip_yoke"
    slip.data.name = "slip_yoke"
    sm(slip)
    # ground + polished barrel (the part that slides through the output seal)
    slip.data.materials.append(M["chrome"])
    for p in slip.data.polygons:
        c = p.center                                  # Blender coords: (x, -z, y)
        if -c.y > 0.0995 and math.hypot(c.x, c.z - C1[1]) < 0.0195:
            p.material_index = 1
    straps("front", C1, 1)
    ujoint("front", C1, u)
    tube_yoke("driveshaft_front_yoke", C1, u, M["billet"])

    # --- carbon tube
    sm(k.lathe("driveshaft_tube", [(0.0410, 0.075), (TUBE_R, 0.075), (TUBE_R, L - 0.075), (0.0410, L - 0.075)], C1, u, M["carbon"], 72))
    for i, t in enumerate((0.118, 0.134)):
        sm(k.lathe(f"driveshaft_index_band_{i + 1}", [(TUBE_R - 0.0004, t), (TUBE_R + 0.0004, t), (TUBE_R + 0.0004, t + 0.010), (TUBE_R - 0.0004, t + 0.010)],
                   C1, u, M["blue"] if i == 0 else M["billet"], 72))
    for tag, C, d in (("front", C1, u), ("rear", C2, (-u[0], -u[1], -u[2]))):
        p = add(add(C, d, 0.065), X, TUBE_R - 0.0004)
        k.cyl(f"driveshaft_balance_weight_{tag}", p, add(p, X, 0.0026), 0.007, M["steel"], seg=24)

    # --- rear joint: tube yoke + flange yoke bolted to the pinion flange
    ur = (-u[0], -u[1], -u[2])
    tube_yoke("driveshaft_rear_yoke", C2, ur, M["billet"])
    ujoint("rear", C2, ur)
    fy = strap_yoke_blocks("flange", C2, -1)
    fl = fy[0]
    for p in fy[1:]:
        k.boolean(fl, p, "UNION")
    FZ = PINION_Z + 0.008
    k.boolean(fl, k.lathe("_fl_neck", [(0, C2[2] - 0.023), (0.0200, C2[2] - 0.023), (0.0200, FZ - 0.003), (0.0230, FZ), (0.045, FZ), (0.045, PINION_Z), (0, PINION_Z)],
                          (0, C2[1], 0), Z, M["steel"], 64), "UNION")
    fl_pts = [(0.032 * math.cos(math.radians(45 + 90 * i)), C2[1] + 0.032 * math.sin(math.radians(45 + 90 * i))) for i in range(4)]
    cs = [k.cyl("_fl_saddle", (-0.06, C2[1], C2[2]), (0.06, C2[1], C2[2]), BORE_R, None, seg=40)]
    cs += [k.cyl(f"_flh{i}", (x, y, PINION_Z - 0.01), (x, y, FZ + 0.004), 0.0037, None, seg=16) for i, (x, y) in enumerate(fl_pts)]
    cut(fl, cs)
    fl.name = "rear_flange_yoke"
    fl.data.name = "rear_flange_yoke"
    sm(fl)
    straps("rear", C2, -1)
    for i, (x, y) in enumerate(fl_pts):
        k.fasten(f"pinion_flange_{i + 1}", (x, y, FZ), (0, 0, -1), 0.008, FZ - PINION_Z + PINION_FL)
