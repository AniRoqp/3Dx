"""Section 30 — front brakes, steering rack + shaft, front sway bar.
Model coordinates: x right, y up, z front (metres). Both sides come from one function with sx = +1 / -1.
All interface numbers are from PARTS.md."""
import math

# ------------------------------------------------------------------ datums (PARTS.md)
HY, FZ = 0.330, 1.300              # hub height, front axle line
HUB_FACE = 0.780                   # hat mounting face
DISC_X0, DISC_X1 = 0.699, 0.731    # friction ring
DISC_RI, DISC_RO = 0.105, 0.190
EAR_OUT, EAR_IN = 0.6634, 0.6434   # knuckle caliper ear faces
CAL_BOLT_Z, CAL_BOLT_Y = 1.150, (0.300, 0.360)
TRE = (0.625, 0.335, 1.440)        # steering arm boss centre; top 0.347 / bottom 0.323
BOSS_TOP, BOSS_BOT = 0.347, 0.323
RACK_Y, RACK_Z = 0.335, 1.440
RACK_HALF, RACK_R = 0.250, 0.026
INNER_X = 0.290
SUB_TOP = 0.300
SADDLE_X, SADDLE_DZ = 0.160, 0.036
PINION_X = 0.130
BEARING = (0.300, 0.620, 1.010)
PAD_Z0, PAD_Z1 = 0.995, 1.025      # bearing block z range
SWAY_Y, SWAY_Z, SWAY_R = 0.330, 1.710, 0.012
SWAY_BLOCK_X, RAIL_BOT, SWAY_DZ = 0.360, 0.350, 0.028
LINK_TOP = (0.500, 0.400, 1.400)
LINK_BOT = (0.500, 0.262, 1.397)
HOSE_TAB = (0.410, 0.410, 1.010)   # plate z 1.0075 .. 1.0125

# ------------------------------------------------------------------ own dimensions
HAT_T = 0.007
HAT_BARREL_RI, HAT_BARREL_RO = 0.084, 0.091
HAT_FLANGE_R, HAT_FLANGE_T = 0.123, 0.006
HAT_BOLT_R, HAT_BOLTS = 0.114, 10
CAL_RI, CAL_RO, CAL_BRIDGE_RI = 0.112, 0.222, 0.194
CAL_X_OUT = 0.7666                 # outboard face of the outboard half (mirror of the ear face about the disc)
CAL_SPLIT = 0.715
CAL_CH_IN, CAL_CH_OUT = 0.683, 0.747   # pad channel faces
CAL_HALF_LEN = 0.125               # along y
CAL_ZMAX = 1.202                   # body spans z 1.078 .. 1.202: centred on z = 1.140
PISTON_R, PISTON_PCR = 0.016, 0.155
PISTON_ANG = (-24.0, 0.0, 24.0)
PAD_BACK_T = 0.0045
SADDLE_HW = 0.0095                 # saddle half width in x
TR_BALL_Y = 0.300                  # tie-rod end ball centre height


def vadd(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def vsub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def vmul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def vlen(a): return math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
def vnorm(a): return vmul(a, 1.0 / vlen(a))
def vcross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def along(p, d, t): return vadd(p, vmul(d, t))


def fillet_path(corners, R, n=10):
    """Polyline through `corners` with every inner corner rounded to radius R."""
    out = [corners[0]]
    for i in range(1, len(corners) - 1):
        c = corners[i]
        d1 = vnorm(vsub(c, corners[i - 1]))
        d2 = vnorm(vsub(corners[i + 1], c))
        cosphi = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1] + d1[2] * d2[2]))
        phi = math.acos(cosphi)
        t = R * math.tan(phi / 2)
        s, e = along(c, d1, -t), along(c, d2, t)
        ctr = along(c, vnorm(vsub(d2, d1)), R / math.cos(phi / 2))
        vs, ve = vsub(s, ctr), vsub(e, ctr)
        for j in range(n + 1):
            u = j / n
            w = vnorm(vadd(vmul(vs, 1 - u), vmul(ve, u)))
            out.append(along(ctr, w, R))
    out.append(corners[-1])
    return out


def build(k):
    M = dict(
        disc=k.mat("cast_iron_disc", 0x55585C, 0.6, 0.8),
        billet=k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9),
        steel=k.mat("brushed_steel", 0x8D9096, 0.45, 0.9),
        red=k.mat("caliper_red", 0xC8102E, 0.35, 0.3),
        rubber=k.mat("rubber_black", 0x141414, 0.85, 0.0),
        pad=k.mat("rubber_pad", 0x3A3632, 0.9, 0.0),
        chrome=k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1.0),
        alu=k.mat("cast_alu_silver", 0xB9BDC3, 0.4, 0.85),
        purple=k.mat("brushed_arm_purple", 0x5A4FC0, 0.35, 0.8),
        braid=k.mat("braid_line", 0x8F949A, 0.5, 0.7),
        blue=k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        poly=k.mat("poly_bushing_yellow", 0xD4A017, 0.6, 0.0),
        black=k.mat("cast_frame_black", 0x2B2E33, 0.55, 0.6),
    )

    # ================================================================== per-side parts
    def side(sx):
        sd = "right" if sx > 0 else "left"

        def P(x, y, z):
            return (sx * x, y, z)

        def PV(p):
            return (sx * p[0], p[1], p[2])

        def lx(name, prof, material, seg=96):
            """Lathe about the wheel axis; prof = [(r, |x|), ...]."""
            return k.lathe(name, [(r, x) for r, x in prof], (0, HY, FZ), (sx, 0, 0), material, seg)

        def lax(name, prof, origin, axis, material, seg=32):
            """Lathe about an arbitrary axis given in right-side coordinates."""
            return k.lathe(name, prof, PV(origin), PV(axis), material, seg)

        def pol(r, deg, x):
            """Point on the wheel-axis polar grid: deg = 0 points to the rear (-z), +deg goes up."""
            a = math.radians(deg)
            return P(x, HY + r * math.sin(a), FZ - r * math.cos(a))

        # ---------------------------------------------------------------- disc
        e = 0.0012
        disc = lx(f"_disc_{sd}", [(DISC_RI, DISC_X0 + e), (DISC_RI + e, DISC_X0), (DISC_RO - e, DISC_X0), (DISC_RO, DISC_X0 + e),
                                  (DISC_RO, DISC_X1 - e), (DISC_RO - e, DISC_X1), (DISC_RI + e, DISC_X1), (DISC_RI, DISC_X1 - e)],
                  M["disc"], 144)
        xm = (DISC_X0 + DISC_X1) / 2
        NV = 48
        vents = []
        for i in range(NV):                                   # radial vent channels between the two friction plates
            a = 360.0 * (i + 0.5) / NV
            vents.append(k.cyl(f"_vent_{sd}_{i}", pol(DISC_RI - 0.004, a, xm), pol(DISC_RO + 0.004, a + 9.0, xm), 0.0047, None, seg=10))
        k.boolean(disc, k.join(f"_vents_{sd}", vents))
        holes, slots = [], []
        NS = 24
        for i in range(NS):
            a0 = 360.0 * i / NS
            if i % 3 == 0:                                    # slot sector
                for xf in (DISC_X0, DISC_X1):
                    slots.append(k.cyl(f"_slot_{sd}_{i}_{int(xf * 1000)}", pol(0.119, a0 - 5.5, xf), pol(0.183, a0 + 5.5, xf), 0.0022, None, seg=8))
            else:                                             # drilled sector
                rr = (0.126, 0.152, 0.178) if i % 3 == 1 else (0.139, 0.166)
                for j, r in enumerate(rr):
                    aa = a0 + (j - 1) * 2.2
                    holes.append(k.cyl(f"_hole_{sd}_{i}_{j}", pol(r, aa, DISC_X0 - 0.004), pol(r, aa, DISC_X1 + 0.004), 0.0032, None, seg=12))
        k.boolean(disc, k.join(f"_holes_{sd}", holes))
        k.boolean(disc, k.join(f"_slots_{sd}", slots))
        k.smooth(disc)
        disc.name = f"brake_disc_front_{sd}"
        disc.data.name = disc.name

        # ---------------------------------------------------------------- aluminium hat (bolted to the disc, slipped over the studs)
        fx0, fx1 = DISC_X1, DISC_X1 + HAT_FLANGE_T
        hx1 = HUB_FACE + HAT_T
        c = 0.001
        hat = lx(f"brake_hat_front_{sd}", [
            (0.0355, HUB_FACE), (0.0355, hx1), (HAT_BARREL_RO - 0.003, hx1), (HAT_BARREL_RO, hx1 - 0.003),
            (HAT_BARREL_RO, fx1 + 0.004), (HAT_BARREL_RO + 0.004, fx1), (HAT_FLANGE_R - c, fx1), (HAT_FLANGE_R, fx1 - c),
            (HAT_FLANGE_R, fx0), (HAT_BARREL_RI, fx0), (HAT_BARREL_RI, HUB_FACE)], M["billet"], 120)
        cut = []
        for i in range(5):
            a = 90 + 72 * i
            cut.append(k.cyl(f"_hs_{sd}_{i}", pol(0.057, a, HUB_FACE - 0.003), pol(0.057, a, hx1 + 0.003), 0.0065, None, seg=24))
            cut.append(k.cyl(f"_hl_{sd}_{i}", pol(0.060, a + 36, HUB_FACE - 0.003), pol(0.060, a + 36, hx1 + 0.003), 0.0095, None, seg=24))
        for i in range(HAT_BOLTS):                            # scallops between the hat bolts
            a = 360.0 * i / HAT_BOLTS
            cut.append(k.cyl(f"_hc_{sd}_{i}", pol(HAT_FLANGE_R + 0.004, a, fx0 - 0.003), pol(HAT_FLANGE_R + 0.004, a, fx1 + 0.003), 0.011, None, seg=24))
        for i in range(10):                                   # cooling windows in the barrel
            a = 18 + 36.0 * i
            cut.append(k.cyl(f"_hw_{sd}_{i}", pol(HAT_BARREL_RI - 0.006, a, 0.762), pol(HAT_BARREL_RO + 0.006, a, 0.762), 0.0075, None, seg=20))
        k.boolean(hat, k.join(f"_hatcut_{sd}", cut))
        k.smooth(hat)
        for i in range(HAT_BOLTS):
            a = 360.0 * (i + 0.5) / HAT_BOLTS
            k.fasten(f"brake_hat_{i}_{sd}", pol(HAT_BOLT_R, a, fx1), (-sx, 0, 0), 0.006, HAT_FLANGE_T, nut=False, thread=0.007)

        # ---------------------------------------------------------------- caliper (two halves, split at the disc mid-plane)
        def trim_box(name, x0, x1, hl, zmax=CAL_ZMAX):
            return k.box(name, P((x0 + x1) / 2, HY, (1.0 + zmax) / 2), (abs(x1 - x0) + 0.02, 2 * hl, zmax - 1.0), None)

        def caliper_half(tag, xo, xc):
            """xo = outer face, xc = pad channel face."""
            b = 0.0025
            body = lx(f"_cal_{tag}_{sd}", [
                (CAL_RI, xo), (CAL_RO - b, xo), (CAL_RO, xo + math.copysign(b, CAL_SPLIT - xo)), (CAL_RO, CAL_SPLIT),
                (CAL_BRIDGE_RI, CAL_SPLIT), (CAL_BRIDGE_RI, xc), (CAL_RI, xc)], M["red"], 144)
            k.boolean(body, trim_box(f"_calbox_{tag}_{sd}", min(xo, CAL_SPLIT), max(xo, CAL_SPLIT), CAL_HALF_LEN), "INTERSECT")
            # pad window through the bridge
            k.boolean(body, k.box(f"_calwin_{tag}_{sd}", P((xc + CAL_SPLIT) / 2 + math.copysign(0.0034, CAL_SPLIT - xc), HY, 1.083),
                                  (abs(CAL_SPLIT - xc) + 0.008, 0.100, 0.060), None))
            # flat land for the centre bridge bar
            k.boolean(body, k.box(f"_calland_{tag}_{sd}", P((xo + xc) / 2, HY, 1.066), (abs(xc - xo) + 0.01, 0.024, 0.040), None))
            # weight-relief pockets on the rim between the bridge bolts
            for i, dy in enumerate((-0.088, 0.088)):
                zz = FZ - math.sqrt(CAL_RO ** 2 - dy ** 2)
                k.boolean(body, k.cyl(f"_calpk_{tag}_{sd}_{i}", P(xo - math.copysign(0.01, CAL_SPLIT - xo), HY + dy, zz - 0.004),
                                      P(CAL_SPLIT, HY + dy, zz - 0.004), 0.0075, None, seg=24))
            if tag == "out":                                  # machined pockets between the piston bosses
                for i, a in enumerate((-12.0, 12.0)):
                    cpt = pol(0.150, a, 0)
                    k.boolean(body, k.cyl(f"_calpo_{sd}_{i}", (sx * (xo - 0.0025), cpt[1], cpt[2]), (sx * (xo + 0.01), cpt[1], cpt[2]), 0.0085, None, seg=24))
            k.bevel(body, 0.0012, 2, 40)
            k.smooth(body)
            return body

        cal_in = caliper_half("in", EAR_OUT, CAL_CH_IN)
        cal_out = caliper_half("out", CAL_X_OUT, CAL_CH_OUT)
        extras_out = []
        for i, a in enumerate(PISTON_ANG):                    # piston bosses on the outboard face
            cpt = pol(PISTON_PCR, a, 0)
            extras_out.append(k.lathe(f"_calboss_{sd}_{i}", [(0, 0), (0.0225, 0), (0.0225, 0.0035), (0.0205, 0.0052), (0.012, 0.0052), (0.0105, 0.004), (0, 0.004)],
                                      (sx * (CAL_X_OUT - 0.001), cpt[1], cpt[2]), (sx, 0, 0), M["red"], 48))
        # raised lettering on the outboard face (reads along the caliper, tops toward the rim)
        if sx > 0:
            extras_out.append(k.text(f"_callogo_{sd}", "RACING", (CAL_X_OUT - 0.0004, HY + 0.026, 1.1185), (0, -1, 0), (0, 0, -1), 0.0085, 0.0016, M["billet"]))
        else:
            extras_out.append(k.text(f"_callogo_{sd}", "RACING", (-(CAL_X_OUT - 0.0004), HY - 0.026, 1.1185), (0, 1, 0), (0, 0, -1), 0.0085, 0.0016, M["billet"]))
        cal_out = k.join(f"brake_caliper_outboard_half_{sd}", [cal_out] + extras_out)
        cal_in = k.join(f"brake_caliper_inboard_half_{sd}", [cal_in])
        k.smooth(cal_out)

        # bridge bolts holding the two halves together (heads on the outboard face)
        for i, dy in enumerate((-0.108, -0.066, 0.066, 0.108)):
            zz = FZ - math.sqrt(0.2085 ** 2 - dy ** 2)
            k.fasten(f"caliper_bridge_{i}_{sd}", P(CAL_X_OUT, HY + dy, zz), (-sx, 0, 0), 0.008, CAL_X_OUT - CAL_SPLIT, nut=False, thread=0.014)
        # the two caliper mounting bolts (through the knuckle ear, blind into the caliper)
        for i, y in enumerate(CAL_BOLT_Y):
            k.fasten(f"caliper_mount_{i}_{sd}", P(EAR_IN, y, CAL_BOLT_Z), (sx, 0, 0), 0.010, EAR_OUT - EAR_IN, nut=False, thread=0.014)

        # centre bridge bar across the pad window, on the flat lands (z = 1.086)
        LAND_Z = 1.086
        bar = k.box(f"brake_caliper_bridge_bar_{sd}", P((EAR_OUT + CAL_X_OUT) / 2, HY, LAND_Z - 0.004), (CAL_X_OUT - EAR_OUT - 0.004, 0.018, 0.008), M["billet"], r=0.0012)
        for i, x in enumerate(((EAR_OUT + CAL_CH_IN) / 2, (CAL_X_OUT + CAL_CH_OUT) / 2)):
            k.fasten(f"caliper_bridge_bar_{i}_{sd}", P(x, HY, LAND_Z - 0.008), (0, 0, 1), 0.005, 0.008, nut=False, thread=0.008)

        # pistons (3 per side), standing proud of the channel faces onto the pad backing plates
        for tag, xc, d in (("in", CAL_CH_IN, 1), ("out", CAL_CH_OUT, -1)):
            for i, a in enumerate(PISTON_ANG):
                cpt = pol(PISTON_PCR, a, 0)
                k.lathe(f"brake_piston_{tag}_{i}_{sd}", [(0, -0.004), (PISTON_R, -0.004), (PISTON_R, 0.0015), (PISTON_R + 0.0015, 0.0015), (PISTON_R + 0.0015, 0.0025),
                                                         (PISTON_R, 0.0025), (PISTON_R, 0.0035), (0, 0.0035)],
                        (sx * xc, cpt[1], cpt[2]), (sx * d, 0, 0), M["chrome"], 40)

        # pads: backing plate + friction material, ears up into the window for the pins
        PIN_DY, PIN_R = 0.032, 0.199
        pin_z = FZ - PIN_R
        for tag, xb0, xb1, xf in (("in", CAL_CH_IN + 0.0035, CAL_CH_IN + 0.0035 + PAD_BACK_T, DISC_X0),
                                  ("out", CAL_CH_OUT - 0.0035, CAL_CH_OUT - 0.0035 - PAD_BACK_T, DISC_X1)):
            back = lx(f"_padback_{tag}_{sd}", [(0.124, xb0), (DISC_RO, xb0), (DISC_RO, xb1), (0.124, xb1)], M["steel"], 144)
            k.boolean(back, trim_box(f"_padbackbox_{tag}_{sd}", xb0, xb1, 0.104, CAL_ZMAX - 0.005), "INTERSECT")
            ears = [k.box(f"_padear_{tag}_{sd}_{i}", P((xb0 + xb1) / 2, HY + s * PIN_DY, 1.1035), (PAD_BACK_T, 0.015, 0.021), M["steel"]) for i, s in enumerate((-1, 1))]
            fr = lx(f"_padfr_{tag}_{sd}", [(0.127, xb1), (0.188, xb1), (0.188, xf), (0.127, xf)], M["pad"], 144)
            k.boolean(fr, trim_box(f"_padfrbox_{tag}_{sd}", xb1, xf, 0.098, CAL_ZMAX - 0.009), "INTERSECT")
            # wear groove across the friction face
            k.boolean(fr, k.box(f"_padgr_{tag}_{sd}", P(xf, HY, 1.14), (0.006, 0.003, 0.12), None))
            k.bevel(back, 0.0006, 1, 40)
            k.join(f"brake_pad_{tag}board_front_{sd}", [back] + ears + [fr])
        # pad retaining pins across the window, heads on the outboard face
        for i, s in enumerate((-1, 1)):
            y = HY + s * PIN_DY
            pin = k.cyl(f"_pin_{sd}_{i}", P(EAR_OUT + 0.006, y, pin_z), P(CAL_X_OUT, y, pin_z), 0.003, M["chrome"], seg=20)
            head = k.lathe(f"_pinhead_{sd}_{i}", [(0, 0), (0.0055, 0), (0.0055, 0.002), (0.0045, 0.003), (0, 0.003)], P(CAL_X_OUT, y, pin_z), (sx, 0, 0), M["chrome"], 24)
            k.join(f"brake_pad_pin_{i}_{sd}", [pin, head])
        # anti-rattle spring plate over the pads, hooked under the pins
        k.box(f"brake_pad_spring_{sd}", P(CAL_SPLIT, HY, pin_z + 0.0038), (CAL_CH_OUT - CAL_CH_IN - 0.004, 2 * PIN_DY + 0.012, 0.0016), M["steel"], r=0.0005)

        # bleed nipples on the upper end faces, crossover pipe on the lower end faces
        y_top, y_bot = HY + CAL_HALF_LEN, HY - CAL_HALF_LEN
        for tag, x in (("in", (EAR_OUT + CAL_CH_IN) / 2), ("out", (CAL_X_OUT + CAL_CH_OUT) / 2)):
            base = P(x, y_top, 1.150)
            k.lathe(f"brake_bleed_nipple_{tag}_{sd}", [(0, -0.004), (0.003, -0.004), (0.003, 0), (0.0052, 0), (0.0052, 0.004), (0.003, 0.0045), (0.003, 0.008),
                                                       (0.0036, 0.0085), (0.0036, 0.0095), (0.0024, 0.0115), (0, 0.0115)], base, (0, 1, 0), M["steel"], 6)
            k.lathe(f"brake_bleed_cap_{tag}_{sd}", [(0.0022, 0.0078), (0.0046, 0.0078), (0.0046, 0.0125), (0.0036, 0.0138), (0, 0.0138), (0, 0.0113), (0.0022, 0.0113)],
                    base, (0, 1, 0), M["rubber"], 20)
            fb = P(x, y_bot, 1.160)
            k.lathe(f"brake_crossover_union_{tag}_{sd}", [(0, -0.004), (0.0028, -0.004), (0.0028, 0), (0.0055, 0), (0.0055, 0.005), (0.0035, 0.0058), (0.0035, 0.008), (0, 0.008)],
                    fb, (0, -1, 0), M["steel"], 6)
        xa, xb = (EAR_OUT + CAL_CH_IN) / 2, (CAL_X_OUT + CAL_CH_OUT) / 2
        yb_ = y_bot - 0.006
        k.tube(f"brake_crossover_pipe_{sd}", [P(xa, yb_, 1.160), P(xa, yb_ - 0.010, 1.160), P(xa + 0.008, yb_ - 0.018, 1.160), P(xb - 0.008, yb_ - 0.018, 1.160),
                                              P(xb, yb_ - 0.010, 1.160), P(xb, yb_, 1.160)], 0.0024, M["steel"], seg=16)

        # ---------------------------------------------------------------- banjo, braided hose, bulkhead fitting
        BJ = (EAR_OUT, 0.426, 1.142)                          # on the inboard face of the inboard half, above the knuckle ear
        BJ_T = 0.012
        nd = vnorm((0.0, 0.58, -0.81))
        eye_c = (BJ[0] - BJ_T / 2, BJ[1], BJ[2])
        eye = k.lathe(f"_banjo_eye_{sd}", [(0.0048, 0), (0.0092, 0), (0.0092, BJ_T), (0.0048, BJ_T)], PV(BJ), (-sx, 0, 0), M["steel"], 32)
        neck = k.cyl(f"_banjo_neck_{sd}", PV(along(eye_c, nd, 0.007)), PV(along(eye_c, nd, 0.026)), 0.0036, M["steel"], seg=20)
        fer = lax(f"_banjo_fer_{sd}", [(0, 0.022), (0.0054, 0.022), (0.0058, 0.0235), (0.0058, 0.037), (0.0052, 0.038), (0, 0.038)], eye_c, nd, M["steel"], 24)
        k.join(f"brake_banjo_fitting_{sd}", [eye, neck, fer])
        k.fasten(f"brake_banjo_{sd}", P(BJ[0] - BJ_T, BJ[1], BJ[2]), (sx, 0, 0), 0.010, BJ_T, nut=False, thread=0.012)

        hx, hy, hz = HOSE_TAB
        bf = k.lathe(f"brake_bulkhead_fitting_{sd}", [(0, -0.022), (0.003, -0.022), (0.0046, -0.020), (0.0046, 0.0025), (0.0088, 0.0025), (0.0088, 0.0085),
                                                      (0.0058, 0.0095), (0.0058, 0.012), (0.0062, 0.013), (0.0062, 0.027), (0.0056, 0.028), (0, 0.028)],
                     P(hx, hy, hz), (0, 0, 1), M["steel"], 6)
        k.lathe(f"brake_bulkhead_locknut_{sd}", [(0.0043, -0.0025), (0.0082, -0.0025), (0.0082, -0.0075), (0.0072, -0.0085), (0.0043, -0.0085)],
                P(hx, hy, hz), (0, 0, 1), M["steel"], 6)
        h0 = along(eye_c, nd, 0.030)
        h1 = (hx, hy, hz + 0.022)
        k.tube(f"brake_hose_front_{sd}", [PV(h0), PV(along(eye_c, nd, 0.058)), P(0.632, 0.478, 1.073), P(0.585, 0.477, 1.060), P(0.530, 0.458, 1.058),
                                          P(0.470, 0.430, 1.064), P(0.432, 0.414, 1.066), P(hx + 0.003, hy + 0.001, hz + 0.050), P(hx, hy, hz + 0.036), PV(h1)], 0.0044, M["braid"], seg=16)

        # ---------------------------------------------------------------- rack saddle clamp (block + cap + rubber) on the subframe
        sxc = SADDLE_X
        blk = k.box(f"rack_saddle_block_{sd}", P(sxc, (SUB_TOP + RACK_Y) / 2, RACK_Z), (2 * SADDLE_HW, RACK_Y - SUB_TOP, 0.096), M["billet"])
        k.boolean(blk, k.cyl(f"_sadbore_{sd}", P(sxc - 0.02, RACK_Y, RACK_Z), P(sxc + 0.02, RACK_Y, RACK_Z), 0.0312, None, seg=64))
        k.bevel(blk, 0.001, 2, 40)
        CAP_TOP = RACK_Y + 0.030
        cap = k.box(f"rack_saddle_cap_{sd}", P(sxc, (RACK_Y + CAP_TOP) / 2, RACK_Z), (2 * SADDLE_HW, CAP_TOP - RACK_Y, 0.096), M["billet"])
        k.boolean(cap, k.cyl(f"_sadbore2_{sd}", P(sxc - 0.02, RACK_Y, RACK_Z), P(sxc + 0.02, RACK_Y, RACK_Z), 0.0312, None, seg=64))
        arch = k.lathe(f"_sadarch_{sd}", [(0.0330, -SADDLE_HW + 0.0015), (0.0372, -SADDLE_HW + 0.0015), (0.0372, SADDLE_HW - 0.0015), (0.0330, SADDLE_HW - 0.0015)],
                       P(sxc, RACK_Y, RACK_Z), (1, 0, 0), M["billet"], 64)
        k.boolean(arch, k.box(f"_sadcut_{sd}", P(sxc, RACK_Y - 0.049, RACK_Z), (0.05, 0.1, 0.2), None))
        k.bevel(arch, 0.001, 2, 40)
        k.bevel(cap, 0.001, 2, 40)
        cap.name = f"_sadcapbox_{sd}"
        cap = k.join(f"rack_saddle_cap_{sd}", [cap, arch])
        k.smooth(cap)
        k.smooth(blk)
        k.lathe(f"rack_saddle_rubber_{sd}", [(RACK_R - 0.0003, -0.012), (0.0315, -0.012), (0.0315, 0.012), (RACK_R - 0.0003, 0.012)],
                P(sxc, RACK_Y, RACK_Z), (1, 0, 0), M["rubber"], 64)
        for i, s in enumerate((-1, 1)):
            k.fasten(f"rack_saddle_{i}_{sd}", P(sxc, CAP_TOP, RACK_Z + s * SADDLE_DZ), (0, -1, 0), 0.008, CAP_TOP - SUB_TOP, nut=False)

        # ---------------------------------------------------------------- tie rod: inner joint, rod, adjuster, jam nuts, outer end
        J = (INNER_X, RACK_Y, RACK_Z)
        T = (TRE[0], TR_BALL_Y, TRE[2])
        L = vlen(vsub(T, J))
        u = vnorm(vsub(T, J))
        # inner rod with its ball socket (inside the bellows) and the rack-end neck
        thr = []
        s0 = 0.118
        for i in range(14):                                   # rolled thread look near the adjuster
            thr += [(0.0078, s0 + i * 0.003), (0.0090, s0 + i * 0.003 + 0.0015)]
        k.smooth(lax(f"tie_rod_inner_{sd}", [(0, -0.041), (0.0105, -0.041), (0.0105, -0.019), (0.016, -0.017), (0.019, -0.010), (0.019, 0.006), (0.016, 0.014),
                                              (0.0105, 0.019), (0.009, 0.024), (0.009, 0.100), (0.0105, 0.102), (0.0105, 0.114), (0.009, 0.116)] + thr +
                     [(0.0078, 0.168), (0, 0.168)], J, u, M["steel"], 40))
        lax(f"tie_rod_jam_nut_inner_{sd}", [(0.0082, 0.150), (0.0135, 0.150), (0.0145, 0.151), (0.0145, 0.158), (0.0082, 0.158)], J, u, M["steel"], 6)
        adj = lax(f"tie_rod_adjuster_{sd}", [(0, 0.158), (0.0145, 0.158), (0.0145, 0.228), (0, 0.228)], J, u, M["purple"], 6)
        for i, sa in enumerate((0.166, 0.220)):               # turned relief grooves on the hex adjuster
            ring = lax(f"_adjring_{sd}_{i}", [(0.0116, sa - 0.002), (0.02, sa - 0.002), (0.02, sa + 0.002), (0.0116, sa + 0.002)], J, u, None, 32)
            k.boolean(adj, ring)
        k.bevel(adj, 0.0006, 2, 40)
        lax(f"tie_rod_jam_nut_outer_{sd}", [(0.0082, 0.228), (0.0145, 0.228), (0.0145, 0.235), (0.0135, 0.236), (0.0082, 0.236)], J, u, M["steel"], 6)
        thr = []
        for i in range(12):
            thr += [(0.0078, 0.218 + i * 0.003), (0.0090, 0.218 + i * 0.003 + 0.0015)]
        shank = lax(f"_tre_shank_{sd}", [(0, 0.216)] + thr + [(0.0090, 0.256), (0.0105, 0.262), (0.0105, 0.275), (0.012, L - 0.045), (0.012, L - 0.006), (0, L - 0.006)],
                    J, u, M["black"], 32)
        flats = lax(f"_tre_flats_{sd}", [(0, 0.262), (0.0128, 0.262), (0.0128, 0.274), (0, 0.274)], J, u, M["black"], 6)
        hsg = k.lathe(f"_tre_housing_{sd}", [(0, -0.013), (0.0105, -0.013), (0.0165, -0.008), (0.0172, -0.002), (0.0172, 0.005), (0.014, 0.0105), (0, 0.0105)],
                      PV(T), (0, 1, 0), M["black"], 48)
        tre = k.join(f"tie_rod_end_{sd}", [shank, flats, hsg])
        k.smooth(tre)
        # ball stud up through the knuckle boss
        k.smooth(k.lathe(f"tie_rod_end_stud_{sd}", [(0, -0.008), (0.008, -0.007), (0.0105, 0.0), (0.008, 0.007), (0.0065, 0.010), (0.0065, 0.014),
                                                    (0.0082, BOSS_BOT - TR_BALL_Y), (0.0078, BOSS_TOP - TR_BALL_Y - 0.0004), (0.0046, BOSS_TOP - TR_BALL_Y),
                                                    (0.0046, BOSS_TOP - TR_BALL_Y + 0.0165), (0.0038, BOSS_TOP - TR_BALL_Y + 0.0175), (0, BOSS_TOP - TR_BALL_Y + 0.0175)],
                         PV(T), (0, 1, 0), M["steel"], 32))
        k.smooth(k.lathe(f"tie_rod_end_boot_{sd}", [(0.0074, 0.0085), (0.0150, 0.0085), (0.0172, 0.012), (0.0178, 0.0155), (0.0160, 0.0195), (0.0125, BOSS_BOT - TR_BALL_Y),
                                                    (0.0074, BOSS_BOT - TR_BALL_Y)], PV(T), (0, 1, 0), M["rubber"], 40))
        k.lathe(f"tie_rod_end_grease_nipple_{sd}", [(0, 0.003), (0.0022, 0.003), (0.0022, 0), (0.0042, 0), (0.0042, -0.003), (0.0022, -0.0035), (0.0018, -0.006),
                                                    (0.0028, -0.0068), (0.0028, -0.008), (0.0015, -0.0092), (0, -0.0092)],
                P(T[0], TR_BALL_Y - 0.013, T[2]), (0, 1, 0), M["steel"], 6)
        k.lathe(f"washer_tie_rod_end_{sd}", [(0.0045, 0), (0.0110, 0), (0.0110, 0.0016), (0.0045, 0.0016)], P(TRE[0], BOSS_TOP, TRE[2]), (0, 1, 0), M["steel"], 32)
        ny = BOSS_TOP + 0.0016
        nut = k.lathe(f"nut_tie_rod_end_castle_{sd}", [(0.0052, 0), (0.0092, 0), (0.0098, 0.0008), (0.0098, 0.0068), (0.0082, 0.0075), (0.0082, 0.0108), (0.0052, 0.0108)],
                      P(TRE[0], ny, TRE[2]), (0, 1, 0), M["steel"], 6)
        for i in range(3):
            a = math.radians(60 * i + 30)
            d = (math.cos(a) * 0.012, 0, math.sin(a) * 0.012)
            cpt = (TRE[0], ny + 0.0108, TRE[2])
            k.boolean(nut, k.cyl(f"_castle_{sd}_{i}", PV(vsub(cpt, d)), PV(vadd(cpt, d)), 0.0013, None, seg=8))
        yc = ny + 0.0108
        k.tube(f"tie_rod_end_cotter_pin_{sd}", [P(TRE[0], yc, TRE[2] - 0.0115), P(TRE[0], yc, TRE[2] + 0.0105), P(TRE[0] + 0.0012, yc - 0.0025, TRE[2] + 0.0125)],
               0.0008, M["steel"], seg=8, smooth_path=False)

        # ---------------------------------------------------------------- bellows boot + clamps
        A0 = (RACK_HALF - 0.014, RACK_Y, RACK_Z)
        xb1_ = 0.326
        B1 = (xb1_, J[1] + u[1] / u[0] * (xb1_ - J[0]), RACK_Z)
        w = vnorm(vsub(B1, A0))
        Lb = vlen(vsub(B1, A0))
        outer = [(0.0257, 0.0), (0.0290, 0.0), (0.0290, 0.013), (0.0262, 0.015)]
        NC = 7
        a_s, a_e = 0.016, 0.072
        for i in range(NC):
            f0 = i / NC
            aa = a_s + (a_e - a_s) * f0
            pitch = (a_e - a_s) / NC
            rp = 0.0288 - 0.0036 * f0
            rv = rp - 0.0050
            outer += [(rv, aa), (rp - 0.0006, aa + pitch * 0.38), (rp, aa + pitch * 0.5), (rp - 0.0006, aa + pitch * 0.62)]
        outer += [(0.0200, a_e), (0.0128, a_e + 0.008), (0.0128, Lb), (0.0087, Lb)]
        inner = [(0.0087, a_e + 0.008), (0.0180, a_e - 0.004), (0.0200, a_e - 0.012), (0.0200, 0.016), (0.0257, 0.014)]
        k.smooth(lax(f"rack_boot_{sd}", outer + inner, A0, w, M["rubber"], 56))
        for tag, a0, a1, r0 in (("large", 0.004, 0.010, 0.0287), ("small", Lb - 0.008, Lb - 0.002, 0.0125)):
            band = lax(f"_boot_band_{tag}_{sd}", [(r0, a0), (r0 + 0.0015, a0), (r0 + 0.0015, a1), (r0, a1)], A0, w, M["steel"], 56)
            cc = along(A0, w, (a0 + a1) / 2)
            scr = k.box(f"_boot_scr_{tag}_{sd}", P(cc[0], cc[1] + 0.3 * r0, cc[2] + r0 + 0.001), (a1 - a0, 0.009, 0.005), M["steel"], r=0.0008)
            k.join(f"rack_boot_clamp_{tag}_{sd}", [band, scr])

        # ---------------------------------------------------------------- sway bar bushing block, cap, bushing, collar
        bx = SWAY_BLOCK_X
        ub = k.box(f"sway_bar_bushing_block_{sd}", P(bx, (SWAY_Y + RAIL_BOT) / 2, SWAY_Z), (0.030, RAIL_BOT - SWAY_Y, 0.080), M["billet"])
        k.boolean(ub, k.cyl(f"_swbore_{sd}", P(bx - 0.03, SWAY_Y, SWAY_Z), P(bx + 0.03, SWAY_Y, SWAY_Z), 0.0187, None, seg=48))
        k.bevel(ub, 0.001, 2, 40)
        CAPB = SWAY_Y - 0.022
        lc = k.box(f"sway_bar_bushing_strap_{sd}", P(bx, (SWAY_Y + CAPB) / 2, SWAY_Z), (0.030, SWAY_Y - CAPB, 0.080), M["billet"])
        k.boolean(lc, k.cyl(f"_swbore2_{sd}", P(bx - 0.03, SWAY_Y, SWAY_Z), P(bx + 0.03, SWAY_Y, SWAY_Z), 0.0187, None, seg=48))
        arch = k.lathe(f"_swarch_{sd}", [(0.0200, -0.013), (0.0238, -0.013), (0.0238, 0.013), (0.0200, 0.013)], P(bx, SWAY_Y, SWAY_Z), (1, 0, 0), M["billet"], 48)
        k.boolean(arch, k.box(f"_swcut_{sd}", P(bx, SWAY_Y + 0.049, SWAY_Z), (0.06, 0.1, 0.2), None))
        k.bevel(arch, 0.001, 2, 40)
        k.bevel(lc, 0.001, 2, 40)
        lc.name = f"_swstrapbox_{sd}"
        lc = k.join(f"sway_bar_bushing_strap_{sd}", [lc, arch])
        k.smooth(lc)
        k.smooth(ub)
        k.lathe(f"sway_bar_bushing_{sd}", [(SWAY_R - 0.0003, -0.0175), (0.0175, -0.0175), (0.019, -0.016), (0.019, 0.016), (0.0175, 0.0175), (SWAY_R - 0.0003, 0.0175)],
                P(bx, SWAY_Y, SWAY_Z), (1, 0, 0), M["poly"], 48)
        for i, s in enumerate((-1, 1)):
            k.fasten(f"sway_bar_block_{i}_{sd}", P(bx, CAPB, SWAY_Z + s * SWAY_DZ), (0, 1, 0), 0.008, RAIL_BOT - CAPB, nut=False)
        col = k.lathe(f"_swcol_{sd}", [(SWAY_R - 0.0003, 0), (0.0185, 0), (0.0185, 0.009), (SWAY_R - 0.0003, 0.009)], P(bx - 0.0175 - 0.009, SWAY_Y, SWAY_Z), (sx, 0, 0), M["blue"], 40)
        k.boolean(col, k.box(f"_swcolcut_{sd}", P(bx - 0.022, SWAY_Y, SWAY_Z + 0.016), (0.02, 0.0016, 0.012), None))
        k.bevel(col, 0.0006, 1, 40)
        col.name = f"sway_bar_lock_collar_{sd}"
        col.data.name = col.name
        k.smooth(col)

        # ---------------------------------------------------------------- sway bar end link: two forks, threaded stud, hex body, jam nuts
        Hu, Hl = LINK_TOP, LINK_BOT
        LOW_EAR_IN = 0.0057                                   # inboard ear of the lower fork is 3.2 mm thick: room for a washer under the head
        v = vnorm(vsub(Hl, Hu))
        LL = vlen(vsub(Hl, Hu))

        def fork(name, H, d, cut_dy, flat=None, ear_in=0.007):
            f = k.cyl(name, P(H[0] - ear_in, H[1], H[2]), P(H[0] + 0.007, H[1], H[2]), 0.011, M["billet"], seg=40)
            k.boolean(f, k.cyl("_fk_" + name, PV(along(H, d, 0.0098)), PV(along(H, d, 0.034)), 0.0088, None, seg=32), "UNION")
            k.boolean(f, k.box("_fs_" + name, P(H[0], H[1] + cut_dy, H[2]), (0.005, 0.034, 0.05), None))
            if flat is not None:                              # cheeks milled flat on the side facing the lower arm tube
                k.boolean(f, k.box("_ff_" + name, P(H[0], flat - 0.01, H[2]), (0.03, 0.02, 0.05), None))
            k.bevel(f, 0.0007, 2, 40)
            k.smooth(f)
            return f
        fork(f"sway_link_fork_upper_{sd}", Hu, v, 0.001)        # slot open to 16 mm below the hole
        fork(f"sway_link_fork_lower_{sd}", Hl, vmul(v, -1), -0.001, flat=Hl[1] - 0.0052, ear_in=LOW_EAR_IN)
        thr = []
        for i in range(30):
            thr += [(0.0034, 0.026 + i * 0.0029), (0.0042, 0.026 + i * 0.0029 + 0.00145)]
        lax(f"sway_link_stud_{sd}", [(0, 0.024)] + thr + [(0.0034, LL - 0.024), (0, LL - 0.024)], Hu, v, M["steel"], 16)
        lax(f"sway_link_jam_nut_upper_{sd}", [(0.0038, 0.034), (0.0072, 0.034), (0.0072, 0.0385), (0.0066, 0.039), (0.0038, 0.039)], Hu, v, M["steel"], 6)
        lax(f"sway_link_jam_nut_lower_{sd}", [(0.0038, LL - 0.034), (0.0072, LL - 0.034), (0.0072, LL - 0.0385), (0.0066, LL - 0.039), (0.0038, LL - 0.039)], Hu, v, M["steel"], 6)
        body = lax(f"sway_link_adjuster_{sd}", [(0.0038, 0.047), (0.0070, 0.047), (0.0085, 0.050), (0.0085, LL - 0.050), (0.0070, LL - 0.047), (0.0038, LL - 0.047)], Hu, v, M["purple"], 6)
        k.bevel(body, 0.0005, 1, 40)
        k.fasten(f"sway_link_upper_{sd}", P(Hu[0] + 0.007, Hu[1], Hu[2]), (-sx, 0, 0), 0.008, 0.014)
        # lower: head inboard, nut outboard, washers under both. The lower-arm tube passes 9.7 mm below the hole on the
        # inboard side, so this joint uses small-pattern washers (r 7.0 instead of the kit's 8.4, which would cut 1.2 mm
        # into the tube): kit bolt + nut, washers turned here to the same thickness the kit uses (0.16 d).
        wt8 = 0.16 * 0.008
        k.fasten(f"sway_link_lower_{sd}", P(Hl[0] - LOW_EAR_IN - wt8, Hl[1], Hl[2]), (sx, 0, 0), 0.008, LOW_EAR_IN + 0.007 + 2 * wt8, washer=False)
        for nm, x0 in ((f"washer_sway_link_lower_{sd}", Hl[0] - LOW_EAR_IN - wt8), (f"washer_sway_link_lower_{sd}_nut", Hl[0] + 0.007)):
            k.lathe(nm, [(0.00416, 0), (0.0070, 0), (0.0070, wt8), (0.00416, wt8)], P(x0, Hl[1], Hl[2]), (sx, 0, 0), k.mat("brushed_zinc_hardware", 0xB9BCC2, 0.35, 1.0), 32)

    side(1)
    side(-1)

    # ================================================================== rack housing (one casting), right-hand pinion
    c = 0.002
    half = [(0.0215, 0.0), (0.0215, 0.086), (0.0235, 0.088), (0.0235, 0.092), (0.0215, 0.094), (0.0215, 0.098), (RACK_R, 0.102), (RACK_R, 0.186), (0.0225, 0.190),
            (0.0225, 0.224), (RACK_R, 0.228), (RACK_R, 0.2385), (0.0246, 0.2395), (0.0246, 0.2435), (RACK_R, 0.2445), (RACK_R, RACK_HALF - c), (RACK_R - c, RACK_HALF), (0, RACK_HALF)]
    prof = [(r, -a) for r, a in reversed(half)] + half[1:]
    main = k.lathe("_rack_main", prof, (0, RACK_Y, RACK_Z), (1, 0, 0), M["alu"], 72)
    pieces = [main]
    pieces.append(k.box("_rack_rib_v", (0, RACK_Y, RACK_Z), (0.200, 0.051, 0.005), M["alu"], r=0.0012))
    pieces.append(k.box("_rack_rib_h", (0, RACK_Y, RACK_Z), (0.200, 0.005, 0.051), M["alu"], r=0.0012))
    for i, x in enumerate((-0.2075, 0.2075)):
        pieces.append(k.box(f"_rack_rib_e{i}", (x, RACK_Y, RACK_Z), (0.040, 0.005, 0.051), M["alu"], r=0.0012))
        pieces.append(k.box(f"_rack_rib_f{i}", (x, RACK_Y, RACK_Z), (0.040, 0.051, 0.005), M["alu"], r=0.0012))
    # pinion tower (axis passes 12 mm behind the rack axis), preload plug boss on the front
    PB = (PINION_X, RACK_Y, RACK_Z - 0.012)
    p = vnorm((0.0, 0.64, -0.768))
    pieces.append(k.lathe("_rack_pinion_tower", [(0, -0.024), (0.0145, -0.024), (0.0165, -0.021), (0.0165, 0.047), (0.0175, 0.048), (0.0175, 0.056), (0.0145, 0.058),
                                                 (0.0145, 0.066), (0.0125, 0.068), (0, 0.068)], PB, p, M["alu"], 48))
    pieces.append(k.lathe("_rack_plug_boss", [(0, 0.0), (0.0145, 0.0), (0.0145, 0.027), (0.0135, 0.028), (0, 0.028)], (PINION_X, RACK_Y, RACK_Z), (0, 0, 1), M["alu"], 40))
    for i, xo in enumerate((-0.030, -0.014)):                 # webs from the tower to the tube (inboard side; the saddle is outboard)
        pieces.append(k.cyl(f"_rack_web_{i}", (PINION_X + xo, RACK_Y + 0.012, RACK_Z - 0.016), along(PB, p, 0.040), 0.005, M["alu"], seg=12))
    fdir = vnorm(vcross(p, (1, 0, 0)))
    for i, s in enumerate((-1, 1)):
        o = vmul(fdir, s * 0.0235)
        pieces.append(k.cyl(f"_rack_cov_ear_{i}", vadd(along(PB, p, 0.048), o), vadd(along(PB, p, 0.056), o), 0.0078, M["alu"], seg=24))
    rack = k.join("steering_rack_housing", pieces)
    for i, s in enumerate((-1, 1)):
        k.fasten(f"steering_pinion_cover_{i}", vadd(along(PB, p, 0.056), vmul(fdir, s * 0.0235)), vmul(p, -1), 0.005, 0.008, nut=False, thread=0.006)
    k.smooth(rack)
    k.lathe("steering_rack_preload_plug", [(0, 0.026), (0.0095, 0.026), (0.0095, 0.036), (0.0085, 0.037), (0.0085, 0.041), (0.0075, 0.042), (0, 0.042)],
            (PINION_X, RACK_Y, RACK_Z), (0, 0, 1), M["steel"], 6)
    k.lathe("steering_rack_preload_locknut", [(0.0092, 0.028), (0.0145, 0.028), (0.0145, 0.033), (0.0135, 0.034), (0.0092, 0.034)],
            (PINION_X, RACK_Y, RACK_Z), (0, 0, 1), M["steel"], 6)

    # ================================================================== steering shaft: pinion stub, 2 U-joints, intermediate shaft, support bearing
    B = BEARING
    s_ax = vnorm((0.15, 0.21, -0.966))          # upper stub axis through the spherical support bearing (15 deg off the pad
    #                                             normal, so the stub end clears the r 16 hole in the frame pad)
    Lj = along(PB, p, 0.128)                    # lower U-joint centre
    Uj = along(B, s_ax, -0.088)                 # upper U-joint centre
    d = vnorm(vsub(Uj, Lj))                     # intermediate shaft axis
    Ld = vlen(vsub(Uj, Lj))

    spl = []
    for i in range(10):
        spl += [(0.0074, 0.074 + i * 0.0022), (0.0082, 0.074 + i * 0.0022 + 0.0011)]
    k.smooth(k.lathe("steering_pinion_input_shaft", [(0, 0.060), (0.0095, 0.060), (0.0095, 0.070), (0.0082, 0.072)] + spl + [(0.0080, 0.098), (0.0080, 0.112), (0, 0.112)],
                     PB, p, M["steel"], 24))
    k.lathe("steering_pinion_seal", [(0.0078, 0.066), (0.0118, 0.066), (0.0118, 0.0705), (0.0105, 0.0715), (0.0078, 0.0715)], PB, p, M["rubber"], 32)

    def yoke(name, C, a, e_pin, material, extra=()):
        """U-joint yoke at centre C; `a` points from the joint centre along this yoke's shaft; ears on +-e_pin."""
        ps = [k.lathe("_yc_" + name, [(0.0, 0.021), (0.0128, 0.021), (0.0135, 0.023), (0.0135, 0.046), (0.0125, 0.048), (0.0, 0.048)], C, a, material, 32)]
        for i, sg in enumerate((-1, 1)):
            o = vmul(e_pin, sg * 0.0128)
            ps.append(k.cyl(f"_ya_{name}_{i}", vadd(along(C, a, 0.030), o), vadd(along(C, a, -0.003), o), 0.0058, material, seg=16))
            ps.append(k.lathe(f"_yb_{name}_{i}", [(0, 0.0085), (0.0088, 0.0085), (0.0088, 0.0160), (0.0078, 0.0170), (0, 0.0170)], C, vmul(e_pin, sg), material, 24))
        ob = k.join(name, ps + list(extra))
        k.smooth(ob)
        return ob

    def cross(name, C, e1, e2):
        ps = [k.cyl("_x1_" + name, along(C, e1, -0.0162), along(C, e1, 0.0162), 0.0046, M["chrome"], seg=16),
              k.cyl("_x2_" + name, along(C, e2, -0.0162), along(C, e2, 0.0162), 0.0046, M["chrome"], seg=16),
              k.sphere("_x0_" + name, C, 0.0072, M["chrome"], seg=16)]
        return k.join(name, ps)

    def pinch(name, C, a, t, q):
        """Pinch-bolt lug on a yoke collar: lug axis q (bolt direction) offset from the shaft axis along m."""
        m = vcross(a, q)
        cc = vadd(along(C, a, t), vmul(m, 0.0135))
        lug = k.cyl("_lug_" + name, along(cc, q, -0.0105), along(cc, q, 0.0105), 0.0068, M["steel"], seg=24)
        return lug, along(cc, q, -0.0105)

    # lower joint: pinion-side yoke (clamped on the splines), cross, shaft-side yoke
    eA = vnorm(vcross(p, d))
    eB = vnorm(vcross(d, eA))
    lug, seat = pinch("lower", Lj, vmul(p, -1), 0.036, eA)
    yoke("steering_ujoint_lower_yoke", Lj, vmul(p, -1), eA, M["steel"], [lug])
    k.fasten("steering_ujoint_lower_pinch", seat, eA, 0.006, 0.021)
    cross("steering_ujoint_lower_cross", Lj, eA, eB)
    # upper joint
    eC = vnorm(vcross(d, s_ax))
    eD = vnorm(vcross(s_ax, eC))
    # intermediate shaft with both of its yokes welded on; lower half is the larger collapsible sleeve
    sh = k.lathe("_ishaft", [(0, 0.044), (0.0115, 0.044), (0.0115, Ld * 0.52), (0.0128, Ld * 0.52 + 0.001), (0.0128, Ld * 0.52 + 0.010), (0.0092, Ld * 0.52 + 0.012),
                             (0.0092, Ld - 0.044), (0, Ld - 0.044)], Lj, d, M["chrome"], 32)
    y1 = yoke("_iy1", Lj, d, eB, M["steel"])
    y2 = yoke("_iy2", Uj, vmul(d, -1), eC, M["steel"])
    k.smooth(k.join("steering_intermediate_shaft", [sh, y1, y2]))
    cross("steering_ujoint_upper_cross", Uj, eC, eD)
    lug, seat = pinch("upper", Uj, s_ax, 0.036, eD)
    # stub runs through the bearing ball and out through the frame pad hole: circlip groove behind the ball, then a
    # splined end (to z 0.985) for the column to couple to
    SB = 0.088                                  # Uj -> bearing centre
    g0, g1, t_end = SB + 0.0142, SB + 0.0156, SB + 0.0259
    stub = k.lathe("_stub", [(0, 0.044), (0.0080, 0.044), (0.0080, g0), (0.0062, g0), (0.0062, g1), (0.0074, g1), (0.0074, g1 + 0.0012), (0.0066, g1 + 0.0018),
                             (0.0066, t_end - 0.0008), (0.0058, t_end), (0, t_end)], Uj, s_ax, M["steel"], 32)
    teeth = []
    for i in range(14):
        a = 2 * math.pi * i / 14
        o = vadd(vmul(eC, 0.0066 * math.cos(a)), vmul(eD, 0.0066 * math.sin(a)))
        teeth.append(k.cyl(f"_stub_spline_{i}", vadd(along(Uj, s_ax, g1 + 0.0010), o), vadd(along(Uj, s_ax, t_end - 0.0010), o), 0.0010, M["steel"], seg=8))
    yoke("steering_ujoint_upper_yoke", Uj, s_ax, eD, M["steel"], [lug, stub] + teeth)
    clip = k.lathe("steering_shaft_circlip", [(0.0060, g0 + 0.0002), (0.0096, g0 + 0.0002), (0.0096, g1 - 0.0002), (0.0060, g1 - 0.0002)], Uj, s_ax, M["black"], 32)
    k.boolean(clip, k.cyl("_clip_gap", along(Uj, s_ax, g0 + 0.0008), vadd(along(Uj, s_ax, g0 + 0.0008), vmul(eC, 0.02)), 0.0022, None, seg=8))
    k.fasten("steering_ujoint_upper_pinch", seat, eD, 0.006, 0.021)

    # support bearing block on the frame pad (front face z = 0.995), spherical insert, lock collar
    zc = B[2]
    SB_BOLT_DX, PAD_T = 0.034, 0.008            # the frame pad's two holes are at x 0.300 +- 0.034; pad is z 0.987 .. 0.995
    ring = k.lathe("_sb_ring", [(0.0165, PAD_Z0), (0.0250, PAD_Z0), (0.0250, PAD_Z1 - 0.0015), (0.0235, PAD_Z1),
                                (0.0215, PAD_Z1), (0.0165, zc + 0.006), (0.0165, zc - 0.006)], (B[0], B[1], 0), (0, 0, 1), M["billet"], 64)
    fl = [ring]
    for i, s in enumerate((-1, 1)):                           # oval two-bolt flange: web + round ear each side (welded into the housing ring)
        fl.append(k.box(f"_sb_web{i}", (B[0] + s * 0.0275, B[1], PAD_Z0 + 0.005), (0.019, 0.026, 0.010), M["billet"], r=0.0008))
        fl.append(k.lathe(f"_sb_ear{i}", [(0, PAD_Z0), (0.0130, PAD_Z0), (0.0130, PAD_Z0 + 0.0092), (0.0122, PAD_Z0 + 0.010), (0, PAD_Z0 + 0.010)],
                          (B[0] + s * SB_BOLT_DX, B[1], 0), (0, 0, 1), M["billet"], 40))
    k.smooth(k.join("steering_support_bearing_block", fl))
    k.lathe("steering_support_bearing_race", [(0.0130, zc - 0.006), (0.0168, zc - 0.006), (0.0168, zc + 0.006), (0.0130, zc + 0.006)], (B[0], B[1], 0), (0, 0, 1), M["steel"], 48)
    k.sphere("steering_support_spherical_bearing", B, 0.0136, M["chrome"], seg=32)
    k.lathe("steering_support_lock_collar", [(0.0077, -0.026), (0.0135, -0.026), (0.0135, -0.018), (0.0077, -0.018)], B, s_ax, M["blue"], 32)
    for i, s in enumerate((-1, 1)):
        k.fasten(f"steering_support_block_{i}", (B[0] + s * SB_BOLT_DX, B[1], PAD_Z0 + 0.010), (0, 0, -1), 0.008, 0.010 + PAD_T)   # nut + washer on the pad rear face

    # ================================================================== sway bar (one bent bar with flattened, drilled ends)
    E = (0.4985, 0.397, 1.446)
    Cn = (0.452, SWAY_Y, SWAY_Z)
    pts = fillet_path([(-E[0], E[1], E[2]), (-Cn[0], Cn[1], Cn[2]), Cn, E], 0.042, 12)
    pieces = [k.tube("_sway_tube", pts, SWAY_R, M["steel"], seg=24, smooth_path=False)]
    for sx in (-1, 1):
        t = "r" if sx > 0 else "l"
        pieces.append(k.box(f"_sway_swage_{t}", (sx * 0.4995, 0.3985, 1.437), (0.013, 0.0235, 0.026), M["steel"], r=0.003))
        pieces.append(k.box(f"_sway_flat_{t}", (sx * LINK_TOP[0], LINK_TOP[1], 1.417), (0.005, 0.0235, 0.034), M["steel"]))
        pieces.append(k.cyl(f"_sway_eye_{t}", (sx * (LINK_TOP[0] - 0.0025), LINK_TOP[1], LINK_TOP[2]), (sx * (LINK_TOP[0] + 0.0025), LINK_TOP[1], LINK_TOP[2]), 0.012, M["steel"], seg=40))
    k.smooth(k.join("sway_bar_front", pieces))
