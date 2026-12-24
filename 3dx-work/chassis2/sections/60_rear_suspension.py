"""60_rear_suspension — 4-link, track bar, rear coilovers + remote reservoirs, rear anti-roll bar, rear brake hoses.

Model coordinates: x right, y up, z front (metres). All hard points come from PARTS.md.
Frame and axle are other sections: everything here is built to their interface coordinates.
"""
import math

# ----------------------------------------------------------------------------- hard points (right side)
LFP = (0.440, 0.305, -0.550)      # lower link, frame end
LA = (0.450, 0.250, -1.150)       # lower link, axle end
UFP = (0.330, 0.475, -0.690)      # upper link, frame end
UA = (0.300, 0.445, -1.180)       # upper link, axle end
SL = (0.565, 0.275, -1.300)       # shock lower
ST = (0.505, 0.860, -1.310)       # shock upper
PA = (-0.400, 0.415, -1.360)      # track bar axle end (left only)
PF = (0.375, 0.470, -1.360)       # track bar frame end (right only)
ARB_Y, ARB_Z = 0.220, -1.370      # anti-roll bar axis
ARB_BLOCK_X = 0.220
ARB_BRACKET_Y = 0.243             # flat bottom face of the axle drop bracket
ARB_ARM_END = (0.385, 0.265, -1.020)
ARB_LINK_TOP = (0.385, 0.515, -1.020)
RES_C = (0.392, 0.800, -1.465)    # reservoir centre
HOOP_LEG_A = (0.400, 0.630, -1.420)
HOOP_LEG_B = (0.380, 0.950, -1.420)
HOOP_R = 0.022
BANJO = (0.665, 0.3935, -1.340)      # PARTS gives y 0.380; raised 13.5 mm so the eye clears the caliper bracket top edge
CALIPER_FACE_X = 0.6674           # caliper inboard face the banjo sits on
BRAKE_TAB = (0.350, 0.550, -1.120)

# ----------------------------------------------------------------------------- dimensions
LINK_PLATE_T = 0.008              # 4-link clevis plates
LINK_BALL_W, LINK_SPACER_W = 0.022, 0.010
TRACK_PLATE_T = 0.007
TRACK_BALL_W, TRACK_SPACER_W = 0.020, 0.010
TRACK_R = 0.014
LOWER_TUBE_R, UPPER_TUBE_R = 0.018, 0.016
BOLT_BORE = 0.0061                # M12 clearance bore
BALL_R = 0.0145
HOUSING_RI, HOUSING_RO, HOUSING_W = 0.0140, 0.0215, 0.016
ROD_END_REACH = 0.070             # pivot centre -> tube end face
SHOCK_EYE_W = 0.040
SHOCK_PLATE_T = 0.007
SPRING_R, SPRING_WIRE = 0.045, 0.006
SPRING_T0, SPRING_T1 = 0.100, 0.400       # along the damper axis from SL
BODY_R = 0.025
ARB_R = 0.012
RES_R, RES_HALF = 0.0205, 0.050        # short canister: top cap ends at y 0.850, under the cage gusset/rear stay
RES_CLAMP_OFF = 0.024                 # clamp centres along the canister axis (+/-)
ARB_BRACKET_T = 0.010             # thickness of the axle drop bracket (top face y 0.253)
HOSE_R = 0.0048
BRAKE_HOSE_R = 0.0042


# ----------------------------------------------------------------------------- vector helpers
def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = length(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def perp(v, u):
    """Component of v perpendicular to unit u, normalised."""
    return unit(sub(v, mul(u, dot(v, u))))


def along(p, u, t):
    return add(p, mul(u, t))


def mx(p, sx):
    return (p[0] * sx, p[1], p[2])


def side(sx):
    return "right" if sx > 0 else "left"


def thread(r_crest, r_root, a0, a1, pitch):
    """Saw-tooth thread profile points (radius, axial) from a0 up to a1."""
    pts = []
    n = max(1, int(round((a1 - a0) / pitch)))
    p = (a1 - a0) / n
    for i in range(n):
        a = a0 + i * p
        pts += [(r_root, a), (r_crest, a + 0.35 * p), (r_crest, a + 0.65 * p)]
    pts.append((r_root, a1))
    return pts


def fillet_path(pts, r, n=10):
    """Polyline with every interior corner replaced by an arc of radius r."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p = pts[i]
        d1 = unit(sub(p, pts[i - 1]))
        d2 = unit(sub(pts[i + 1], p))
        c = max(-1.0, min(1.0, dot(d1, d2)))
        th = math.acos(c)
        if th < 1e-4:
            out.append(p)
            continue
        t = r * math.tan(th / 2)
        t1 = along(p, d1, -t)
        nrm = perp(d2, d1)
        cen = along(t1, nrm, r)
        for j in range(n + 1):
            a = th * j / n
            out.append(add(cen, add(mul(nrm, -r * math.cos(a)), mul(d1, r * math.sin(a)))))
    out.append(pts[-1])
    return out


def build(k):
    purple = k.mat("brushed_arm_purple", 0x5A4FC0, 0.35, 0.8)
    billet = k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9)
    steel = k.mat("brushed_steel", 0x8D9096, 0.45, 0.9)
    chrome = k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1.0)
    shock_blue = k.mat("anodized_shock_blue", 0x1F6FD0, 0.3, 0.7)
    spring_dark = k.mat("brushed_spring_dark", 0x23252B, 0.5, 0.5)
    rubber = k.mat("rubber_black", 0x141414, 0.85, 0.0)
    poly = k.mat("poly_bushing_yellow", 0xD4A017, 0.6, 0.0)
    braid = k.mat("braid_line", 0x8F949A, 0.5, 0.7)
    anod = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6)
    brass = k.mat("brushed_bronze_race", 0xA9812F, 0.4, 1.0)

    X = (1.0, 0.0, 0.0)

    def ring_cutters(name, origin, axis, radius, r, n, a0, a1, phase=0.0):
        """n cylinders parallel to `axis` on a circle of `radius` (for spanner scallops)."""
        e1 = perp(X if abs(axis[0]) < 0.9 else (0, 1, 0), axis)
        e2 = cross(axis, e1)
        cs = []
        for i in range(n):
            a = phase + 2 * math.pi * i / n
            d = add(mul(e1, math.cos(a) * radius), mul(e2, math.sin(a) * radius))
            cs.append(k.cyl(f"{name}_c{i}", add(along(origin, axis, a0), d), add(along(origin, axis, a1), d), r, None, seg=16))
        return k.join(name, cs)

    # ------------------------------------------------------------------------- spherical rod end
    def rod_end(name, P, u, bolt_axis, ball_w, sp_w, plate_t, head_dir, zerk_up=True, reach=ROD_END_REACH):
        """Heim joint at P with its threaded shank along unit u (towards the link), jam nut, ball,
        two misalignment spacers and the M12 bolt through the clevis (plates belong to the structure)."""
        h = perp(bolt_axis, u)                       # housing axis: tilts with the link (misalignment)
        w = HOUSING_W / 2
        c = 0.0015
        housing = k.lathe(f"_{name}_housing", [(HOUSING_RI, -w), (HOUSING_RO - c, -w), (HOUSING_RO, -w + c),
                                               (HOUSING_RO, w - c), (HOUSING_RO - c, w), (HOUSING_RI, w)], P, h, steel, 48)
        neck = k.lathe(f"_{name}_neck", [(0, 0.0175), (0.0100, 0.0175), (0.0100, 0.0250), (0.0086, 0.0305),
                                         (0.0086, 0.0325), (0, 0.0325)], P, u, steel, 32)
        flats = k.lathe(f"_{name}_flats", [(0, 0.0235), (0.0108, 0.0235), (0.0108, 0.0290), (0, 0.0290)], P, u, steel, 6)
        shank = k.lathe(f"_{name}_shank", [(0, 0.0315)] + thread(0.0080, 0.0071, 0.0315, reach + 0.0008, 0.0016)
                        + [(0, reach + 0.0008)], P, u, steel, 24)
        n = cross(h, u)
        if n[1] < -0.2 or (abs(n[1]) <= 0.2 and n[2] > 0):
            n = mul(n, -1)
        if not zerk_up:
            n = mul(n, -1)
        zerk = k.lathe(f"_{name}_zerk", [(0, 0.0205), (0.0034, 0.0205), (0.0034, 0.0232), (0.0021, 0.0240), (0.0021, 0.0256),
                                         (0.0029, 0.0264), (0.0021, 0.0278), (0, 0.0278)], P, n, chrome, 12)
        body = k.smooth(k.join(f"{name}_rod_end", [housing, neck, flats, shank, zerk]))
        hw = ball_w / 2
        prof = [(BOLT_BORE, -hw)]
        for i in range(13):
            a = -hw + ball_w * i / 12
            prof.append((math.sqrt(BALL_R ** 2 - a * a), a))
        prof.append((BOLT_BORE, hw))
        k.smooth(k.lathe(f"{name}_ball", prof, P, bolt_axis, chrome, 48))
        # staked PTFE-lined race between ball and housing
        k.smooth(k.lathe(f"{name}_race", [(0.0128, -0.0062), (0.0146, -0.0062), (0.0146, 0.0062), (0.0128, 0.0062),
                                          (0.0141, 0.0)], P, h, brass, 48))
        rf = math.sqrt(BALL_R ** 2 - hw * hw) - 0.0006
        for tag, s in (("a", 1), ("b", -1)):
            k.smooth(k.lathe(f"{name}_spacer_{tag}", [(BOLT_BORE, hw), (rf, hw), (0.0128, hw + sp_w - 0.0018), (0.0128, hw + sp_w),
                                                      (BOLT_BORE, hw + sp_w)], P, mul(bolt_axis, s), billet, 32))
        half = hw + sp_w + plate_t
        k.fasten(name, along(P, head_dir, -half), head_dir, 0.012, 2 * half)
        a0 = reach - 0.0095
        k.lathe(f"{name}_jam_nut", [(0.0074, a0), (0.0118, a0), (0.0130, a0 + 0.0012), (0.0130, reach - 0.0012),
                                    (0.0118, reach), (0.0074, reach)], P, u, steel, 6)
        return body

    # ------------------------------------------------------------------------- link (tube with two rod ends)
    def link(name, A, B, R, bolt_axis, ball_w, sp_w, plate_t, head_a, head_b, tag_a, tag_b, sfx, zerk_up=True):
        u = unit(sub(B, A))
        L = length(sub(B, A))
        e = ROD_END_REACH
        rod_end(f"{name}_{tag_a}{sfx}", A, u, bolt_axis, ball_w, sp_w, plate_t, head_a, zerk_up)
        rod_end(f"{name}_{tag_b}{sfx}", B, mul(u, -1), bolt_axis, ball_w, sp_w, plate_t, head_b, zerk_up)
        rb = 0.0100
        adj = 0.030                                   # long hex adjuster sleeve at the A end
        hexb = 0.012                                  # hex bung at the B end
        sw = 0.032                                    # swage length
        tube = k.lathe(f"_{name}{sfx}_tube", [(0, e + 0.002), (rb, e + 0.002), (rb, e + adj), (R, e + adj + sw), (R, L - e - hexb - sw),
                                              (rb, L - e - hexb), (rb, L - e - 0.002), (0, L - e - 0.002)], A, u, purple, 48)
        hex_a = k.lathe(f"_{name}{sfx}_hexa", [(0, e), (0.0122, e), (0.0134, e + 0.0012), (0.0134, e + 0.0125), (0.0118, e + 0.0135),
                                               (0.0118, e + 0.0165), (0.0134, e + 0.0175), (0.0134, e + adj - 0.0012),
                                               (0.0122, e + adj), (0, e + adj)], A, u, billet, 6)
        hex_b = k.lathe(f"_{name}{sfx}_hexb", [(0, L - e - hexb), (0.0122, L - e - hexb), (0.0134, L - e - hexb + 0.0012),
                                               (0.0134, L - e - 0.0012), (0.0122, L - e), (0, L - e)], A, u, billet, 6)
        pieces = [tube, hex_a, hex_b]
        for i, a in enumerate((e + adj, L - e - hexb)):            # weld beads bung -> swage
            pieces.append(k.lathe(f"_{name}{sfx}_weld{i}", [(0.009, a - 0.0022), (0.0128, a - 0.0018), (0.0139, a),
                                                            (0.0128, a + 0.0018), (0.009, a + 0.0022)], A, u, purple, 32))
        for i, a in enumerate((e + adj + sw + 0.012, L - e - hexb - sw - 0.012)):   # rolled bands at the swage shoulders
            pieces.append(k.lathe(f"_{name}{sfx}_band{i}", [(R - 0.002, a - 0.003), (R + 0.0008, a - 0.0022), (R + 0.0008, a + 0.0022),
                                                            (R - 0.002, a + 0.003)], A, u, purple, 48))
        return k.smooth(k.join(f"{name}_tube{sfx}", pieces))

    # ------------------------------------------------------------------------- coilover
    def coilover(sx):
        s = side(sx)
        p0, p1 = mx(SL, sx), mx(ST, sx)
        a = unit(sub(p1, p0))
        L = length(sub(p1, p0))
        h = perp(X, a)
        rear = perp((0.75 * sx, 0, -0.66), a)      # hose port: outboard-rear, clear of the ST outrigger

        def bearing(name, P):
            R = 0.0140
            prof = [(BOLT_BORE, -0.020), (0.0095, -0.020), (0.0095, -0.0108)]
            for i in range(11):
                t = -0.0105 + 0.021 * i / 10
                prof.append((math.sqrt(R * R - t * t), t))
            prof += [(0.0095, 0.0108), (0.0095, 0.020), (BOLT_BORE, 0.020)]
            k.smooth(k.lathe(name, prof, P, X, chrome, 48))

        def eye(name, P, m):
            w, c = 0.012, 0.0015
            return k.lathe(name, [(0.0135, -w), (0.0190 - c, -w), (0.0190, -w + c), (0.0190, w - c), (0.0190 - c, w), (0.0135, w)],
                           P, h, m, 48)

        # lower eye / rod-end piece with the spring-seat shoulder
        stem = k.lathe(f"_co_stem_{s}", [(0, 0.0165), (0.0130, 0.0165), (0.0130, 0.0420), (0.0150, 0.0440), (0.0150, 0.0560),
                                         (0.0130, 0.0580), (0.0130, 0.0840), (0.0230, 0.0860), (0.0230, 0.0940),
                                         (0.0130, 0.0940), (0.0130, 0.1080), (0.0115, 0.1100), (0, 0.1100)], p0, a, billet, 48)
        k.smooth(k.join(f"rear_coilover_lower_eye_{s}", [eye(f"_co_leye_{s}", p0, billet), stem]))
        bearing(f"rear_coilover_lower_bearing_{s}", p0)
        # rebound adjuster knob on the eye piece
        k.lathe(f"rear_coilover_rebound_knob_{s}", [(0, 0.0140), (0.0062, 0.0140), (0.0062, 0.0158), (0.0050, 0.0162), (0.0050, 0.0170),
                                                    (0.0070, 0.0174), (0.0070, 0.0230), (0.0060, 0.0240), (0, 0.0240)],
                along(p0, a, 0.050), rear, anod, 12)
        # lower spring seat (cup)
        seat = k.lathe(f"rear_coilover_spring_seat_lower_{s}",
                       [(0.0127, 0.0940), (0.0520, 0.0940), (0.0545, 0.0965), (0.0545, SPRING_T0), (0.0385, SPRING_T0),
                        (0.0385, 0.1050), (0.0365, 0.1075), (0.0300, 0.1075), (0.0220, 0.1020), (0.0127, 0.1020)], p0, a, billet, 64)
        k.boolean(seat, ring_cutters(f"_co_seatcut_{s}", p0, a, 0.0560, 0.0042, 10, 0.090, 0.104))
        k.smooth(seat)
        # chrome rod
        k.smooth(k.cyl(f"rear_coilover_rod_{s}", along(p0, a, 0.104), along(p0, a, 0.335), 0.0080, chrome, seg=32))
        # bump stop under the seal head
        k.smooth(k.lathe(f"rear_coilover_bump_stop_{s}",
                         [(0.0078, 0.2600), (0.0125, 0.2600), (0.0150, 0.2650), (0.0128, 0.2715), (0.0170, 0.2780), (0.0148, 0.2845),
                          (0.0195, 0.2910), (0.0195, 0.3000), (0.0078, 0.3000)], p0, a, rubber, 40))
        # body: seal head, threaded tube, top cap, neck and upper eye, hose port boss
        head = k.lathe(f"_co_head_{s}", [(0, 0.3000), (0.0200, 0.3000), (0.0270, 0.3030), (0.0270, 0.3070), (0.0255, 0.3080),
                                         (0.0255, 0.3095), (0.0270, 0.3105), (0.0270, 0.3150), (0, 0.3150)], p0, a, billet, 64)
        tube = k.lathe(f"_co_tube_{s}", [(0, 0.3140)] + thread(0.0262, 0.0250, 0.3140, 0.5180, 0.0030) + [(0, 0.5180)],
                       p0, a, shock_blue, 64)
        cap = k.lathe(f"_co_cap_{s}", [(0, 0.5170), (0.0275, 0.5170), (0.0290, 0.5185), (0.0290, 0.5270), (0.0275, 0.5280),
                                       (0.0275, 0.5300), (0.0290, 0.5310), (0.0290, 0.5440), (0.0260, 0.5480), (0.0150, 0.5500),
                                       (0.0130, 0.5520), (0.0130, L - 0.0160), (0, L - 0.0160)], p0, a, shock_blue, 64)
        pc = along(p0, a, 0.5375)
        boss = k.lathe(f"_co_boss_{s}", [(0, 0.020), (0.0090, 0.020), (0.0090, 0.0335), (0, 0.0335)], pc, rear, shock_blue, 32)
        k.smooth(k.join(f"rear_coilover_body_{s}", [head, tube, cap, boss, eye(f"_co_ueye_{s}", p1, shock_blue)]))
        bearing(f"rear_coilover_upper_bearing_{s}", p1)
        # compression adjuster knob on the cap (front side)
        k.lathe(f"rear_coilover_compression_knob_{s}", [(0, 0.0280), (0.0055, 0.0280), (0.0055, 0.0300), (0.0075, 0.0304), (0.0075, 0.0350),
                                                        (0.0062, 0.0362), (0, 0.0362)], pc, mul(rear, -1), anod, 12)
        # upper spring perch + lock ring on the threaded body
        perch = k.lathe(f"rear_coilover_spring_perch_{s}",
                        [(0.0255, 0.3900), (0.0372, 0.3900), (0.0385, 0.3915), (0.0385, SPRING_T1), (0.0545, SPRING_T1),
                         (0.0545, 0.4070), (0.0500, 0.4120), (0.0255, 0.4120)], p0, a, anod, 64)
        k.boolean(perch, ring_cutters(f"_co_perchcut_{s}", p0, a, 0.0565, 0.0045, 10, 0.396, 0.416))
        k.smooth(perch)
        lock = k.lathe(f"rear_coilover_lock_ring_{s}", [(0.0255, 0.4120), (0.0400, 0.4120), (0.0412, 0.4132), (0.0412, 0.4208),
                                                        (0.0400, 0.4220), (0.0255, 0.4220)], p0, a, billet, 64)
        k.boolean(lock, ring_cutters(f"_co_lockcut_{s}", p0, a, 0.0430, 0.0038, 8, 0.408, 0.426, 0.3))
        k.smooth(lock)
        # spring: closed, ground ends
        e1, e2 = h, cross(a, h)
        turns, pc_, per = 9.5, 0.0128, 36
        n = int(turns * per)

        def wgt(t):
            def ss(x):
                x = max(0.0, min(1.0, x))
                return x * x * (3 - 2 * x)
            return ss((t - 0.8) / 0.7) * ss((turns - 0.8 - t) / 0.7)
        ws = [wgt((i + 0.5) / per) for i in range(n)]
        wa = sum(ws) / per
        rise = SPRING_T1 - SPRING_T0 - 0.009
        pa = (rise - pc_ * (turns - wa)) / wa
        t = SPRING_T0 + 0.0045
        pts = []
        for i in range(n + 1):
            ang = 2 * math.pi * i / per
            pts.append(add(along(p0, a, t), add(mul(e1, SPRING_R * math.cos(ang)), mul(e2, SPRING_R * math.sin(ang)))))
            if i < n:
                t += (pc_ + (pa - pc_) * ws[i]) / per
        spring = k.tube(f"rear_coilover_spring_{s}", pts, SPRING_WIRE, spring_dark, seg=16, smooth_path=False)
        k.boolean(spring, k.cyl(f"_co_grind_{s}", along(p0, a, SPRING_T0), along(p0, a, SPRING_T1), 0.065, None, seg=24), "INTERSECT")
        k.smooth(spring)
        # bolts through the clevises (head outboard)
        hd = (-sx, 0, 0)
        half = SHOCK_EYE_W / 2 + SHOCK_PLATE_T
        k.fasten(f"rear_coilover_lower_{s}", along(p0, hd, -half), hd, 0.012, 2 * half)
        k.fasten(f"rear_coilover_upper_{s}", along(p1, hd, -half), hd, 0.012, 2 * half)

        # ---- hose port fitting on the cap, braided hose to the remote reservoir
        k.lathe(f"rear_coilover_hose_fitting_{s}", [(0, 0.0330), (0.0085, 0.0330), (0.0095, 0.0340), (0.0095, 0.0420), (0.0085, 0.0430),
                                                    (0, 0.0430)], pc, rear, anod, 6)
        k.smooth(k.lathe(f"rear_reservoir_hose_ferrule_shock_{s}",
                         [(0, 0.0425), (0.0060, 0.0425), (0.0068, 0.0435), (0.0068, 0.0475), (0.0060, 0.0480), (0.0060, 0.0495),
                          (0.0068, 0.0500), (0.0068, 0.0590), (0.0058, 0.0600), (0, 0.0600)], pc, rear, billet, 24))

        # ---- remote reservoir on the rear hoop leg
        la, lb = mx(HOOP_LEG_A, sx), mx(HOOP_LEG_B, sx)
        d = unit(sub(lb, la))
        rc = mx(RES_C, sx)
        body = k.lathe(f"_res_body_{s}", [(0, -(RES_HALF - 0.013)), (RES_R, -(RES_HALF - 0.013)), (RES_R, RES_HALF - 0.013), (0, RES_HALF - 0.013)], rc, d, shock_blue, 48)
        capb = k.lathe(f"_res_capb_{s}", [(0, -RES_HALF), (0.0185, -RES_HALF), (0.0215, -RES_HALF + 0.003), (0.0215, -RES_HALF + 0.0085),
                                          (0.0205, -RES_HALF + 0.0095), (0.0205, -RES_HALF + 0.011), (0.0215, -RES_HALF + 0.012),
                                          (0.0215, -RES_HALF + 0.015), (0, -RES_HALF + 0.015)], rc, d, billet, 48)
        capt = k.lathe(f"_res_capt_{s}", [(0, RES_HALF - 0.015), (0.0215, RES_HALF - 0.015), (0.0215, RES_HALF - 0.012), (0.0205, RES_HALF - 0.011),
                                          (0.0205, RES_HALF - 0.0095), (0.0215, RES_HALF - 0.0085), (0.0215, RES_HALF - 0.003),
                                          (0.0185, RES_HALF), (0, RES_HALF)], rc, d, billet, 48)
        valve = k.lathe(f"_res_valve_{s}", [(0, RES_HALF - 0.001), (0.0045, RES_HALF - 0.001), (0.0045, RES_HALF + 0.002),
                                            (0.0030, RES_HALF + 0.003), (0.0030, RES_HALF + 0.0042), (0.0022, RES_HALF + 0.0050),
                                            (0, RES_HALF + 0.0050)], rc, d, chrome, 12)
        bands = [k.lathe(f"_res_band{i}_{s}", [(RES_R - 0.001, t0 - 0.0012), (RES_R + 0.0006, t0 - 0.0006), (RES_R + 0.0006, t0 + 0.0006),
                                               (RES_R - 0.001, t0 + 0.0012)], rc, d, shock_blue, 48) for i, t0 in enumerate((-0.012, 0.0, 0.012))]
        k.smooth(k.join(f"rear_shock_reservoir_{s}", [body, capb, capt, valve] + bands))
        rb = along(rc, d, -RES_HALF)
        dn = mul(d, -1)
        k.lathe(f"rear_reservoir_hose_fitting_{s}", [(0, -0.0006), (0.0085, -0.0006), (0.0095, 0.0006), (0.0095, 0.0105), (0.0085, 0.0115),
                                                     (0, 0.0115)], rb, dn, anod, 6)
        k.smooth(k.lathe(f"rear_reservoir_hose_ferrule_res_{s}",
                         [(0, 0.0110), (0.0060, 0.0110), (0.0068, 0.0120), (0.0068, 0.0160), (0.0060, 0.0165), (0.0060, 0.0180),
                          (0.0068, 0.0185), (0.0068, 0.0265), (0.0058, 0.0275), (0, 0.0275)], rb, dn, billet, 24))
        h0 = along(pc, rear, 0.058)
        h1 = along(pc, rear, 0.082)
        hend = along(rb, dn, 0.0255)
        hpre = along(rb, dn, 0.040)
        mid = [(0.5720, 0.7780, -1.4020), (0.5480, 0.7300, -1.4450), (0.5000, 0.6900, -1.4660), (0.4480, 0.6680, -1.4680),
               (0.4100, 0.6760, -1.4660)]
        k.tube(f"rear_reservoir_hose_{s}", [h0, h1] + [mx(p, sx) for p in mid] + [hpre, hend], HOSE_R, braid, seg=16)
        k.smooth(k.cyl(f"rear_reservoir_hose_sleeve_shock_{s}", along(pc, rear, 0.0595), along(pc, rear, 0.0740), HOSE_R + 0.0010, rubber, seg=24))
        k.smooth(k.cyl(f"rear_reservoir_hose_sleeve_res_{s}", along(rb, dn, 0.0270), along(rb, dn, 0.0400), HOSE_R + 0.0010, rubber, seg=24))

        # ---- two three-piece billet clamps: reservoir <-> hoop leg
        for tag, off in (("lower", -RES_CLAMP_OFF), ("upper", RES_CLAMP_OFF)):
            cr = along(rc, d, off)                                    # reservoir axis point
            tl = (cr[1] - la[1]) / d[1]
            cl = along(la, d, tl)                                     # leg axis point at the same height
            xc, yc = (cr[0] + cl[0]) / 2, cr[1]
            zr, zl = cr[2], cl[2]
            th, hwid, wall = 0.016, 0.036, 0.0285

            def bores(ob, nm):
                k.boolean(ob, k.cyl(f"_{nm}_bl", along(cl, d, -0.03), along(cl, d, 0.03), HOOP_R, None, seg=48))
                k.boolean(ob, k.cyl(f"_{nm}_br", along(cr, d, -0.03), along(cr, d, 0.03), RES_R - 0.0004, None, seg=48))
                return ob
            nm = f"rear_reservoir_clamp_{tag}"
            midp = k.box(f"{nm}_body_{s}", (xc, yc, (zr + zl) / 2), (2 * hwid, th, zl - zr), billet)
            # waist notches between the two bores
            k.boolean(midp, k.join(f"_{nm}_waist_{s}", [
                k.cyl(f"_{nm}_w{j}_{s}", (xc + sgn * (hwid + 0.004), yc - 0.02, (zr + zl) / 2), (xc + sgn * (hwid + 0.004), yc + 0.02, (zr + zl) / 2),
                      0.0125, None, seg=32) for j, sgn in enumerate((-1, 1))]))
            bores(midp, f"{nm}_m_{s}")
            k.bevel(midp, 0.0007, 2)
            rear_cap = bores(k.box(f"{nm}_rear_cap_{s}", (xc, yc, zr - wall / 2), (2 * hwid, th, wall), billet), f"{nm}_r_{s}")
            k.boolean(rear_cap, k.join(f"_{nm}_rch_{s}", [
                k.cyl(f"_{nm}_rch{j}_{s}", (xc + sgn * hwid, yc - 0.02, zr - wall), (xc + sgn * hwid, yc + 0.02, zr - wall), 0.009, None, seg=4)
                for j, sgn in enumerate((-1, 1))]))
            k.bevel(rear_cap, 0.0007, 2)
            front_cap = bores(k.box(f"{nm}_front_cap_{s}", (xc, yc, zl + wall / 2), (2 * hwid, th, wall), billet), f"{nm}_f_{s}")
            k.boolean(front_cap, k.join(f"_{nm}_fch_{s}", [
                k.cyl(f"_{nm}_fch{j}_{s}", (xc + sgn * hwid, yc - 0.02, zl + wall), (xc + sgn * hwid, yc + 0.02, zl + wall), 0.009, None, seg=4)
                for j, sgn in enumerate((-1, 1))]))
            k.bevel(front_cap, 0.0007, 2)
            for j, sgn in enumerate((-1, 1)):
                io = "outer" if sgn * sx > 0 else "inner"
                k.fasten(f"{nm}_rear_{io}_{s}", (xc + sgn * 0.0285, yc, zr - wall), (0, 0, 1), 0.005, wall, nut=False, thread=0.009)
                k.fasten(f"{nm}_front_{io}_{s}", (xc + sgn * 0.0285, yc, zl + wall), (0, 0, -1), 0.005, wall, nut=False, thread=0.009)

    # ------------------------------------------------------------------------- anti-roll bar
    def arb_bar():
        pts = []
        for sx in (1, -1):
            e = mx(ARB_ARM_END, sx)
            kk = (sx * ARB_ARM_END[0], ARB_Y, ARB_Z)
            ad = unit(sub(e, kk))
            seg = [along(e, ad, -0.026), kk]
            pts += seg if sx > 0 else seg[::-1]
        bar = k.tube("_arb_tube", fillet_path(pts, 0.040, 12), ARB_R, steel, seg=24, smooth_path=False)
        pieces = [bar]
        for sx in (1, -1):
            e = mx(ARB_ARM_END, sx)
            sp = k.box(f"_arb_spade_{side(sx)}", (e[0], e[1] - 0.0015, e[2] - 0.016), (0.005, 0.024, 0.032), steel)
            k.boolean(sp, k.cyl(f"_arb_spd_{side(sx)}", (e[0] - 0.0025, e[1], e[2]), (e[0] + 0.0025, e[1], e[2]), 0.0125, None, seg=40), "UNION")
            k.boolean(sp, k.cyl(f"_arb_sph_{side(sx)}", (e[0] - 0.01, e[1], e[2]), (e[0] + 0.01, e[1], e[2]), 0.0041, None, seg=24))
            k.bevel(sp, 0.0006, 2)
            pieces.append(sp)
            ad = unit(sub(e, (e[0], ARB_Y, ARB_Z)))
            c0 = along(e, ad, -0.026)
            pieces.append(k.lathe(f"_arb_weld_{side(sx)}", [(0.008, -0.004), (0.0128, -0.003), (0.0134, -0.001), (0.0105, 0.0015), (0.006, 0.003),
                                                            (0, 0.003), (0, -0.004)], c0, ad, steel, 24))
        k.smooth(k.join("rear_anti_roll_bar", pieces))

    def arb_side(sx):
        s = side(sx)
        bx = sx * ARB_BLOCK_X
        c = (bx, ARB_Y, ARB_Z)
        bw, bz = 0.036, 0.070
        cap_bot = 0.2005

        def drill(ob, nm, y0, y1):
            k.boolean(ob, k.cyl(f"_{nm}_bore", (bx - 0.03, ARB_Y, ARB_Z), (bx + 0.03, ARB_Y, ARB_Z), 0.0165, None, seg=48))
            k.boolean(ob, k.join(f"_{nm}_holes", [k.cyl(f"_{nm}_h{j}", (bx, y0, ARB_Z + dz), (bx, y1, ARB_Z + dz), 0.0042, None, seg=20)
                                                  for j, dz in enumerate((-0.024, 0.024))]))
            return ob
        saddle = k.box(f"rear_arb_saddle_{s}", (bx, (ARB_Y + ARB_BRACKET_Y) / 2, ARB_Z), (bw, ARB_BRACKET_Y - ARB_Y, bz), billet)
        drill(saddle, f"arb_sd_{s}", ARB_Y - 0.01, ARB_BRACKET_Y + 0.01)
        k.bevel(saddle, 0.0010, 2)
        cap = k.box(f"rear_arb_cap_{s}", (bx, (ARB_Y + cap_bot) / 2, ARB_Z), (bw, ARB_Y - cap_bot, bz), billet)
        drill(cap, f"arb_cp_{s}", cap_bot - 0.01, ARB_Y + 0.01)
        # machined relief pockets on the block ends
        k.boolean(cap, k.join(f"_arb_cp_rel_{s}", [k.box(f"_arb_cp_rel{j}_{s}", (bx + sg * bw / 2, ARB_Y - 0.011, ARB_Z), (0.006, 0.008, 0.030), None)
                                                   for j, sg in enumerate((-1, 1))]))
        k.bevel(cap, 0.0010, 2)
        k.smooth(k.lathe(f"rear_arb_bushing_{s}", [(0.0117, -0.022), (0.0195, -0.022), (0.0205, -0.021), (0.0205, -0.018), (0.0170, -0.018),
                                                   (0.0170, 0.018), (0.0205, 0.018), (0.0205, 0.021), (0.0195, 0.022), (0.0117, 0.022)],
                         c, X, poly, 48))
        for tag, dz in (("rear", -0.024), ("front", 0.024)):
            # through cap, saddle and the axle drop bracket; washer + nut on the bracket top face
            k.fasten(f"rear_arb_block_{tag}_{s}", (bx, cap_bot, ARB_Z + dz), (0, 1, 0), 0.008, ARB_BRACKET_Y + ARB_BRACKET_T - cap_bot)
        # lateral lock collar inboard of the bushing
        ring = k.lathe(f"_arb_collar_ring_{s}", [(0.0118, 0.0), (0.0180, 0.0), (0.0190, 0.001), (0.0190, 0.009), (0.0180, 0.010), (0.0118, 0.010)],
                       (bx - sx * 0.022, ARB_Y, ARB_Z), (-sx, 0, 0), steel, 40)
        screw = k.lathe(f"_arb_collar_screw_{s}", [(0, 0.0150), (0.0030, 0.0150), (0.0030, 0.0200), (0.0024, 0.0206), (0, 0.0206)],
                        (bx - sx * 0.027, ARB_Y, ARB_Z), (0, 0, -1), steel, 6)
        k.smooth(k.join(f"rear_arb_lock_collar_{s}", [ring, screw]))

        # ---- forked end link from the bar arm up to the frame tab
        lo, hi = mx(ARB_ARM_END, sx), mx(ARB_LINK_TOP, sx)
        LL = hi[1] - lo[1]

        def fork(name, P, ud):
            fk = k.box(f"{name}", (P[0], P[1] + ud * 0.0145, P[2]), (0.015, 0.025, 0.021), billet)
            k.boolean(fk, k.cyl(f"_{name}_eye", (P[0] - 0.0075, P[1], P[2]), (P[0] + 0.0075, P[1], P[2]), 0.0105, None, seg=40), "UNION")
            k.boolean(fk, k.box(f"_{name}_slot", (P[0], P[1] + ud * 0.0005, P[2]), (0.005, 0.041, 0.05), None))
            k.boolean(fk, k.cyl(f"_{name}_hole", (P[0] - 0.01, P[1], P[2]), (P[0] + 0.01, P[1], P[2]), 0.0041, None, seg=24))
            k.bevel(fk, 0.0007, 2)
            ax = (0, ud, 0)
            collar = k.lathe(f"_{name}_collar", [(0, 0.0265), (0.0078, 0.0265), (0.0078, 0.0320), (0.0068, 0.0330), (0, 0.0330)], P, ax, billet, 6)
            stud = k.lathe(f"_{name}_stud", [(0, 0.0320)] + thread(0.0050, 0.0043, 0.0320, 0.0570, 0.0014) + [(0, 0.0570)], P, ax, steel, 20)
            k.smooth(k.join(name, [fk, collar, stud]))
            k.lathe(f"{name}_jam_nut", [(0.0046, 0.0455), (0.0070, 0.0455), (0.0079, 0.0463), (0.0079, 0.0512), (0.0070, 0.0520), (0.0046, 0.0520)],
                    P, ax, steel, 6)
        fork(f"rear_arb_link_fork_lower_{s}", lo, 1)
        fork(f"rear_arb_link_fork_upper_{s}", hi, -1)
        Y = (0, 1, 0)
        rod = k.lathe(f"_arb_link_rod_{s}", [(0, 0.052), (0.0072, 0.052), (0.0082, 0.053), (0.0082, 0.066), (0.0065, 0.070), (0.0065, LL - 0.070),
                                             (0.0082, LL - 0.066), (0.0082, LL - 0.053), (0.0072, LL - 0.052), (0, LL - 0.052)], lo, Y, purple, 32)
        hexm = k.lathe(f"_arb_link_hex_{s}", [(0, LL / 2 - 0.011), (0.0080, LL / 2 - 0.011), (0.0090, LL / 2 - 0.010), (0.0090, LL / 2 + 0.010),
                                              (0.0080, LL / 2 + 0.011), (0, LL / 2 + 0.011)], lo, Y, purple, 6)
        k.smooth(k.join(f"rear_arb_link_body_{s}", [rod, hexm]))
        hd = (-sx, 0, 0)                                               # heads outboard
        k.fasten(f"rear_arb_link_lower_{s}", along(lo, hd, -0.0075), hd, 0.008, 0.015)
        k.fasten(f"rear_arb_link_upper_{s}", along(hi, hd, -0.0075), hd, 0.008, 0.015)

    # ------------------------------------------------------------------------- rear brake flex hose
    def brake_hose(sx):
        s = side(sx)
        bc = mx(BANJO, sx)
        ax = (sx, 0, 0)                                               # banjo bolt points outboard into the caliper
        t = CALIPER_FACE_X - BANJO[0]                                  # half thickness: outboard face on the caliper
        sdir = unit((-0.257 * sx, 0.411, 0.874))                       # hose leaves forward, up and inboard
        ring = k.lathe(f"_bh_ring_{s}", [(0.0041, -t), (0.0085, -t), (0.0092, -t + 0.0007), (0.0092, t - 0.0007), (0.0085, t), (0.0041, t)],
                       bc, ax, steel, 32)
        stem = k.lathe(f"_bh_stem_{s}", [(0, 0.0088), (0.0022, 0.0088), (0.0034, 0.0100), (0.0034, 0.0180), (0.0058, 0.0190), (0.0064, 0.0200),
                                         (0.0064, 0.0240), (0.0056, 0.0245), (0.0056, 0.0260), (0.0064, 0.0265), (0.0064, 0.0345),
                                         (0.0054, 0.0355), (0, 0.0355)], bc, sdir, steel, 24)
        k.smooth(k.join(f"rear_brake_hose_banjo_{s}", [ring, stem]))
        k.fasten(f"rear_brake_banjo_{s}", (bc[0] - sx * t, bc[1], bc[2]), ax, 0.008, 2 * t, nut=False, thread=0.012)
        tab = mx(BRAKE_TAB, sx)
        RZ = (0, 0, -1)
        hexf = k.lathe(f"_bh_bulk_hex_{s}", [(0, 0.0025), (0.0088, 0.0025), (0.0096, 0.0033), (0.0096, 0.0080), (0.0088, 0.0088), (0, 0.0088)],
                       tab, RZ, anod, 6)
        thr = k.lathe(f"_bh_bulk_thr_{s}", [(0, -0.0180), (0.0030, -0.0180), (0.0040, -0.0170)] + thread(0.0049, 0.0043, -0.0165, 0.0030, 0.0013)
                      + [(0, 0.0030)], tab, RZ, anod, 20)
        nip = k.lathe(f"_bh_bulk_nip_{s}", [(0, 0.0085), (0.0045, 0.0085), (0.0045, 0.0150), (0.0035, 0.0165), (0, 0.0165)], tab, RZ, anod, 20)
        k.smooth(k.join(f"rear_brake_bulkhead_fitting_{s}", [hexf, thr, nip]))
        k.lathe(f"rear_brake_bulkhead_locknut_{s}", [(0.0045, 0.0025), (0.0080, 0.0025), (0.0090, 0.0033), (0.0090, 0.0072), (0.0080, 0.0080),
                                                     (0.0045, 0.0080)], tab, (0, 0, 1), steel, 6)
        swv = k.lathe(f"_bh_end_hex_{s}", [(0.0040, 0.0088), (0.0070, 0.0088), (0.0078, 0.0095), (0.0078, 0.0165), (0.0070, 0.0172), (0.0040, 0.0172)],
                      tab, RZ, steel, 6)
        fer = k.lathe(f"_bh_end_fer_{s}", [(0, 0.0160), (0.0050, 0.0160), (0.0064, 0.0185), (0.0064, 0.0225), (0.0056, 0.0230), (0.0056, 0.0245),
                                           (0.0064, 0.0250), (0.0064, 0.0310), (0.0054, 0.0320), (0, 0.0320)], tab, RZ, steel, 24)
        k.smooth(k.join(f"rear_brake_hose_end_{s}", [swv, fer]))
        # route: forward from the banjo, under the rail IN FRONT of the frame's bump stop (stop: |x| 0.378..0.422,
        # y 0.478..0.527, z -1.222..-1.178), then a drip loop inboard of the rail up to the bulkhead fitting,
        # which the hose leaves straight for 35 mm before it turns down.
        mid = [(0.6050, 0.4400, -1.2420), (0.5350, 0.4520, -1.2050), (0.4650, 0.4580, -1.1750), (0.4000, 0.4590, -1.1560),
               (0.3620, 0.4700, -1.1740), (0.3530, 0.4890, -1.2000), (0.3500, 0.5150, -1.2150), (0.3500, 0.5410, -1.2050),
               (0.3500, 0.5500, -1.1850)]
        pts = [along(bc, sdir, 0.034), along(bc, sdir, 0.060)] + [mx(p, sx) for p in mid] + [(tab[0], tab[1], tab[2] - 0.0450), (tab[0], tab[1], tab[2] - 0.0305)]
        k.tube(f"rear_brake_hose_{s}", pts, BRAKE_HOSE_R, braid, seg=16)
        k.smooth(k.cyl(f"rear_brake_hose_sleeve_caliper_{s}", along(bc, sdir, 0.0350), along(bc, sdir, 0.0500), BRAKE_HOSE_R + 0.0010, rubber, seg=24))
        k.smooth(k.cyl(f"rear_brake_hose_sleeve_frame_{s}", (tab[0], tab[1], tab[2] - 0.0315), (tab[0], tab[1], tab[2] - 0.0440), BRAKE_HOSE_R + 0.0010, rubber, seg=24))

    # ------------------------------------------------------------------------- assemble
    for sx in (1, -1):
        s = "_" + side(sx)
        # lower link: nut outboard at the axle end (ARB arm passes inboard), head outboard at the frame
        link("rear_lower_link", mx(LFP, sx), mx(LA, sx), LOWER_TUBE_R, X, LINK_BALL_W, LINK_SPACER_W, LINK_PLATE_T,
             (-sx, 0, 0), (sx, 0, 0), "frame", "axle", s)
        # upper link: head outboard at the frame (short end towards the rail), head inboard at the axle
        link("rear_upper_link", mx(UFP, sx), mx(UA, sx), UPPER_TUBE_R, X, LINK_BALL_W, LINK_SPACER_W, LINK_PLATE_T,
             (-sx, 0, 0), (sx, 0, 0), "frame", "axle", s)
        coilover(sx)
        arb_side(sx)
        brake_hose(sx)
    arb_bar()
    # diagonal track bar (asymmetric): axle end on the left, frame end on the right; bolts along z, heads to the rear
    link("rear_track_bar", PA, PF, TRACK_R, (0.0, 0.0, 1.0), TRACK_BALL_W, TRACK_SPACER_W, TRACK_PLATE_T,
         (0, 0, 1), (0, 0, 1), "axle", "frame", "", zerk_up=False)
