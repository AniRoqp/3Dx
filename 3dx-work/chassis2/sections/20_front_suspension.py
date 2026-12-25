"""20_front_suspension — both front corners (double wishbone, coilover, billet knuckle, hub).

Everything is written for the RIGHT side (x > 0) and mirrored through `sx = ±1`.
Interface numbers come from PARTS.md ("Frame <-> front suspension", "Front suspension <-> front brakes & steering").
"""
import math
import os

import bpy
import bmesh

# ----------------------------------------------------------------------------- hard points (right side)
LF = (0.405, 0.270, 1.470)      # lower arm front pivot
LR = (0.405, 0.270, 1.130)      # lower arm rear pivot
UF = (0.455, 0.520, 1.510)      # upper arm front pivot
UR = (0.455, 0.520, 1.090)      # upper arm rear pivot
CT = (0.400, 0.750, 1.300)      # coilover top (frame tower) — PARTS v3: inboard, coilover leans ~16 deg
CL = (0.550, 0.224, 1.297)      # coilover lower (cross pin on the lower arm)
LBJ = (0.625, 0.200, 1.300)     # lower ball joint centre
UBJ = (0.625, 0.500, 1.300)     # upper ball joint centre
TRE = (0.625, 0.335, 1.440)     # tie rod end boss on the steering arm
HUB_Y, HUB_Z = 0.330, 1.300
AX_Z = 1.300                    # axle plane; LF/LR and UF/UR are symmetric about it

# pivots / bushings
PIV_HALF = 0.027                # clevis inner faces at +-0.027 -> inner sleeve width 0.054
PIV_PLATE = 0.006
SHELL_R, SHELL_BORE, SHELL_HALF = 0.020, 0.0150, 0.021
BUSH_R, BUSH_FLANGE_R, BUSH_HALF = 0.0155, 0.0195, 0.0262
SLEEVE_R, SLEEVE_BORE = 0.0090, 0.0059
ARM_R = 0.0125                  # 25 mm chromoly tube
# ball joints (s = distance from the ball centre along the stud)
BJ_RING_R, BJ_RING_BORE, BJ_RING_HALF = 0.030, 0.022, 0.015
BJ_BOSS_S0, BJ_BOSS_S1 = 0.032, 0.058
BJ_BOSS_R = 0.022
# knuckle / hub
EAR_X0, EAR_X1 = 0.6434, 0.6634
EAR_Y0, EAR_Y1, EAR_Z0, EAR_Z1 = 0.285, 0.375, 1.075, 1.245
EAR_WEB_STEP = 0.003            # the web between ear and upright sits this far behind the caliper face
BARREL_R, BARREL_X0, BARREL_X1 = 0.047, 0.634, 0.690
HUB_FACE_X, HUB_FLANGE_R, HUB_FLANGE_T = 0.780, 0.078, 0.012
PILOT_R, PILOT_X = 0.035, 0.795
STUD_PCD_R, STUD_TIP_X = 0.057, 0.820
# coilover (t = distance from CL along the damper axis)
CO_EYE_R, CO_EYE_BORE, CO_EYE_HALF = 0.019, 0.0128, 0.011
CO_GAP_HALF = 0.020             # eye width 0.040 with the spacers
CO_BODY_R = 0.025
CO_SEAT_LO, CO_SEAT_HI0 = 0.114, 0.445   # upper seat for the reference length CO_L0; it moves up with L
CO_L0 = 0.5313                  # eye-to-eye length the upper-end profile numbers were written for
SPRING_R, WIRE_R = 0.045, 0.0055
CL_TAB_T = 0.006
# piggyback reservoir (parallel to the damper, inboard-rear of it)
RES_R, RES_LEN = 0.018, 0.090
RES_OFF = 0.076                 # axis offset from the damper axis (lower perch r 0.054 + reservoir r + 4 mm)
RES_T0 = 0.0760                 # canister starts here (t along the damper axis), bridge cup below it
RES_DIR_X = 0.45                # inboard component of the offset direction (rear component = 1)


def build(k):
    M = {
        "arm": k.mat("brushed_arm_purple", 0x5A4FC0, 0.35, 0.8),
        "billet": k.mat("brushed_billet", 0xC5C9CF, 0.3, 0.9),
        "steel": k.mat("brushed_steel", 0x8D9096, 0.45, 0.9),
        "chrome": k.mat("brushed_chrome", 0xE6E8EA, 0.12, 1.0),
        "rubber": k.mat("rubber_black", 0x141414, 0.85, 0.0),
        "poly": k.mat("poly_bushing_yellow", 0xD4A017, 0.6, 0.0),
        "shock": k.mat("anodized_shock_blue", 0x1F6FD0, 0.3, 0.7),
        "spring": k.mat("brushed_spring_dark", 0x23252B, 0.5, 0.5),
        "ano": k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6),
        "frame": k.mat("cast_frame_black", 0x2B2E33, 0.55, 0.6),
    }
    cnt = [0]

    def tmp(tag="p"):
        cnt[0] += 1
        return f"_fs_{tag}_{cnt[0]}"

    # ------------------------------------------------------------------ generic helpers
    def hull2d(pts):
        pts = sorted(set((round(a, 7), round(b, 7)) for a, b in pts))

        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lo, hi = [], []
        for p in pts:
            while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
                lo.pop()
            lo.append(p)
        for p in reversed(pts):
            while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
                hi.pop()
            hi.append(p)
        return lo[:-1] + hi[:-1]

    def arc(cx, cy, r, a0=0.0, a1=360.0, n=24):
        return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                 cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + (0 if a1 - a0 >= 360 else 1))]

    def rrect(u0, u1, v0, v1, r, n=6):
        return (arc(u1 - r, v1 - r, r, 0, 90, n) + arc(u0 + r, v1 - r, r, 90, 180, n) +
                arc(u0 + r, v0 + r, r, 180, 270, n) + arc(u1 - r, v0 + r, r, 270, 360, n))

    def prism(name, poly, lo, hi, mk, material):
        """Extruded polygon. poly = [(u, v)], mk(u, v, w) -> engine point, w runs lo..hi."""
        n = len(poly)
        vs = [k.V(*mk(u, v, lo)) for u, v in poly] + [k.V(*mk(u, v, hi)) for u, v in poly]
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        fs.append(tuple(range(n)))
        fs.append(tuple(range(n, 2 * n)))
        return k._new(name, vs, fs, material)

    def lat(name, profile, origin, axis, material, seg=48, bev=0.0005):
        ob = k.lathe(name, profile, origin, axis, material, seg)
        if bev:
            k.bevel(ob, bev, 2, 30)
        return k.smooth(ob)

    def ring_pts(r, n=8, R=0.0):
        return [(R + r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def bead(origin, axis, R, material, r=0.0026):
        """Weld bead: a small torus of radius R around `axis` at `origin`."""
        return k.smooth(k.lathe(tmp("bead"), ring_pts(r, 8, R), origin, axis, material, 32))

    def thread_profile(t0, t1, root, crest, pitch):
        pts, t = [], t0
        while t + pitch <= t1 + 1e-9:
            pts += [(root, t), (crest, t + 0.35 * pitch), (crest, t + 0.65 * pitch)]
            t += pitch
        pts.append((root, t))
        return pts

    def vadd(a, b, s=1.0):
        return (a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s)

    def vnorm(a):
        n = math.sqrt(sum(c * c for c in a))
        return (a[0] / n, a[1] / n, a[2] / n)

    def vcross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    def weld(ob, dist=2e-6):
        """Merge coincident vertices and drop zero-area faces left behind by booleans (before bevelling)."""
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        return ob

    def mirror_part(name, src):
        """New part = `src` mirrored through the plane x = 0 (winding and custom normals flipped)."""
        me0 = src.data
        vs = [(-v.co.x, v.co.y, v.co.z) for v in me0.vertices]
        fs, nrm, smooth_f = [], [], []
        cn = [c.vector.copy() for c in me0.corner_normals]
        for p in me0.polygons:
            li = list(p.loop_indices)[::-1]
            fs.append([me0.loops[i].vertex_index for i in li])
            nrm += [(-cn[i].x, cn[i].y, cn[i].z) for i in li]
            smooth_f.append(p.use_smooth)
        me = bpy.data.meshes.new(name)
        me.from_pydata(vs, [], fs)
        me.polygons.foreach_set("use_smooth", smooth_f)
        me.polygons.foreach_set("material_index", [p.material_index for p in me0.polygons])
        for m_ in me0.materials:
            me.materials.append(m_)
        me.update()
        me.normals_split_custom_set(nrm)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob["section"] = k.SECTION
        k._objs.append((k.SECTION, ob))
        return ob

    # ================================================================== one corner
    def corner(sx):
        side = "right" if sx > 0 else "left"

        def P(p):
            return (sx * p[0], p[1], p[2])

        def D(d):
            return (sx * d[0], d[1], d[2])

        def XY(u, v, w):      # polygon in (x, y), extruded along z
            return (sx * u, v, w)

        def ZY(u, v, w):      # polygon in (z, y), extruded along x
            return (sx * w, v, u)

        def XZ(u, v, w):      # polygon in (x, z), extruded along y
            return (sx * u, w, v)

        # -------------------------------------------------------------- pivot: bushing + sleeve + bolt
        def shell(pv):
            return lat(tmp("shell"), [(SHELL_BORE, -SHELL_HALF), (SHELL_R, -SHELL_HALF), (SHELL_R, SHELL_HALF),
                                      (SHELL_BORE, SHELL_HALF)], P(pv), (0, 0, 1), M["arm"], 48, 0.0008)

        def pivot_hardware(tag, pv, head_dir):
            """Two flanged poly half-bushings, steel inner sleeve (0.054 wide), M12 bolt along z."""
            for nm, dz in (("front", 1), ("rear", -1)):
                lat(f"{tag}_bushing_{nm}_half_{side}",
                    [(SLEEVE_R - 0.0004, 0.0), (BUSH_R, 0.0), (BUSH_R, SHELL_HALF + 0.0002),
                     (BUSH_FLANGE_R, SHELL_HALF + 0.0002), (BUSH_FLANGE_R, BUSH_HALF - 0.0008),
                     (BUSH_FLANGE_R - 0.0012, BUSH_HALF), (SLEEVE_R - 0.0004, BUSH_HALF)],
                    P(pv), (0, 0, dz), M["poly"], 48, 0.0004)
            lat(f"{tag}_inner_sleeve_{side}",
                [(SLEEVE_BORE, -PIV_HALF), (SLEEVE_R, -PIV_HALF), (SLEEVE_R, PIV_HALF), (SLEEVE_BORE, PIV_HALF)],
                P(pv), (0, 0, 1), M["steel"], 32, 0.0003)
            g = PIV_HALF + PIV_PLATE
            k.fasten(f"{tag}_pivot_{side}", (sx * pv[0], pv[1], pv[2] - head_dir * g), (0, 0, head_dir), 0.012, 2 * g)

        def zerk(name, base, direction):
            """Grease nipple pressed 0.6 mm into its seat."""
            return lat(name, [(0, -0.0006), (0.0040, -0.0006), (0.0040, 0.0030), (0.0022, 0.0036), (0.0022, 0.0058),
                              (0.0031, 0.0066), (0.0031, 0.0076), (0.0018, 0.0090), (0, 0.0090)],
                       base, direction, M["steel"], 6, 0)

        # -------------------------------------------------------------- ball joint (dy = +1 stud up, -1 stud down)
        def ball_joint(tag, c, dy):
            C = P(c)
            ax = (0, dy, 0)

            def sy(s):
                return c[1] + dy * s
            # housing pressed through the arm cup, flange seated on the cup face
            lat(f"{tag}_ball_joint_housing_{side}",
                [(0, -0.0235), (0.0140, -0.0235), (0.0195, -0.0195), (0.0225, -0.0190), (0.0225, BJ_RING_HALF),
                 (0.0268, BJ_RING_HALF), (0.0268, 0.0190), (0.0200, 0.0190), (0.0170, 0.0220), (0, 0.0220)],
                C, ax, M["steel"], 48, 0.0005)
            lat(f"{tag}_ball_joint_snap_ring_{side}",
                [(0.0220, -BJ_RING_HALF - 0.0020), (0.0258, -BJ_RING_HALF - 0.0020), (0.0258, -BJ_RING_HALF),
                 (0.0220, -BJ_RING_HALF)], C, ax, M["steel"], 40, 0)
            zerk(f"{tag}_ball_joint_grease_nipple_{side}", (C[0], sy(-0.0235), C[2]), (0, -dy, 0))
            # stud: shank, taper through the knuckle boss, thread
            lat(f"{tag}_ball_joint_stud_{side}",
                [(0, 0.010), (0.0105, 0.010), (0.0105, 0.026), (0.0095, BJ_BOSS_S0), (0.0080, BJ_BOSS_S1),
                 (0.0060, BJ_BOSS_S1 + 0.0008), (0.0060, 0.0745), (0.0048, 0.0760), (0, 0.0760)],
                C, ax, M["chrome"], 32, 0)
            lat(f"{tag}_ball_joint_boot_{side}",
                [(0.0098, 0.0215), (0.0190, 0.0185), (0.0222, 0.0215), (0.0232, 0.0250), (0.0215, 0.0285),
                 (0.0165, 0.0312), (0.0125, BJ_BOSS_S0 + 0.0004), (0.0092, BJ_BOSS_S0 + 0.0004)],
                C, ax, M["rubber"], 40, 0)
            # castle nut on the flat boss face
            s0 = BJ_BOSS_S1
            nut = k.lathe(tmp("cn"), [(0.0057, 0), (0.0100, 0), (0.0105, 0.0008), (0.0105, 0.0075), (0.0092, 0.0080),
                                      (0.0092, 0.0122), (0.0057, 0.0122)], (C[0], sy(s0), C[2]), ax, M["steel"], 6)
            ya, yb = sorted((sy(s0 + 0.0086), sy(s0 + 0.0135)))
            for ang in (30, 90, 150):
                ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))   # direction (x, z) = (sa, ca)
                dx, dz, nx, nz = sa, ca, ca, -sa
                rect = [(c[0] + dx * a + nx * b, c[2] + dz * a + nz * b) for a, b in
                        ((-0.013, -0.0014), (0.013, -0.0014), (0.013, 0.0014), (-0.013, 0.0014))]
                k.boolean(nut, prism(tmp("slot"), rect, ya, yb, XZ, M["steel"]))
            nut.name = f"castle_nut_{tag}_ball_joint_{side}"
            nut.data.name = nut.name
            k.smooth(nut)
            yp = sy(s0 + 0.0102)
            k.tube(f"{tag}_ball_joint_cotter_pin_{side}",
                   [P((c[0] - 0.0135, yp, c[2])), P((c[0] - 0.004, yp, c[2])), P((c[0] + 0.0105, yp, c[2])),
                    P((c[0] + 0.0128, yp - dy * 0.0012, c[2] + 0.0022)), P((c[0] + 0.0112, yp - dy * 0.0045, c[2] + 0.0050))],
                   0.0011, M["steel"], seg=8)

        def bj_ring(c):
            return lat(tmp("cup"), [(BJ_RING_BORE, -BJ_RING_HALF), (BJ_RING_R, -BJ_RING_HALF), (BJ_RING_R, BJ_RING_HALF),
                                    (BJ_RING_BORE, BJ_RING_HALF)], P(c), (0, 1, 0), M["arm"], 48, 0.001)

        # ============================================================== LOWER ARM (one weldment)
        lo = [shell(LF), shell(LR), bj_ring(LBJ)]
        a = math.radians(50)
        for fz in (1, -1):
            def Z(z):
                return AX_Z + fz * (z - AX_Z)
            piv = LF if fz > 0 else LR
            end = (LBJ[0] - 0.0265 * math.cos(a), LBJ[1], Z(AX_Z + 0.0265 * math.sin(a)))
            pts = [(piv[0] + 0.0162, piv[1], piv[2]), (0.440, 0.270, Z(1.470)), (0.466, 0.2480, Z(1.447)),
                   (0.500, 0.2398, Z(1.3966)), (0.578, 0.2025, Z(1.352)), end]
            lo.append(k.tube(tmp("leg"), [P(p) for p in pts], ARM_R, M["arm"], seg=24))
            lo.append(bead(P((piv[0] + 0.0195, piv[1], piv[2])), (sx, 0, 0), ARM_R + 0.0008, M["steel"]))
            dn = vnorm((pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1], pts[-1][2] - pts[-2][2]))
            lo.append(bead(P(vadd(end, dn, -0.0045)), D(dn), ARM_R + 0.0008, M["steel"]))
            lo.append(bead(P((0.505, 0.2385, Z(1.3806))), (0, 0, 1), 0.0108, M["steel"], 0.0022))
        # cross tube that carries the coilover tabs
        lo.append(k.cyl(tmp("xt"), P((0.505, 0.2385, 1.395)), P((0.505, 0.2385, 1.205)), 0.010, M["arm"], seg=24))
        # coilover clevis tabs (the "cross pin" is the M12 bolt through them)
        tab_poly = hull2d(arc(CL[0], CL[1], 0.0165, 0, 360, 28) + [(0.497, 0.232), (0.497, 0.2455), (0.507, 0.2495)])
        for dz in (1, -1):
            z0, z1 = sorted((CL[2] + dz * CO_GAP_HALF, CL[2] + dz * (CO_GAP_HALF + CL_TAB_T)))
            t = prism(tmp("cltab"), tab_poly, z0, z1, XY, M["arm"])
            k.boolean(t, k.cyl(tmp("h"), P((CL[0], CL[1], z0 - 0.002)), P((CL[0], CL[1], z1 + 0.002)), 0.0061, M["arm"], seg=24))
            k.bevel(t, 0.0008, 2, 30)
            lo.append(t)
            lo.append(bead(P((0.505, 0.2385, (z0 + z1) / 2)), (0, 0, 1), 0.0105, M["steel"], 0.0020))
        # sway-bar link tab: plate normal to x, 5 mm, centred x = 0.500, hole (0.500, 0.262, 1.397)
        sw_poly = hull2d(arc(1.397, 0.262, 0.0105, 0, 360, 28) + [(1.3835, 0.240), (1.4105, 0.240)])
        sw = prism(tmp("sway"), sw_poly, 0.4975, 0.5025, ZY, M["arm"])
        k.boolean(sw, k.cyl(tmp("h"), P((0.494, 0.262, 1.397)), P((0.506, 0.262, 1.397)), 0.0042, M["arm"], seg=24))
        k.bevel(sw, 0.0007, 2, 30)
        lo.append(sw)
        # gusset plate in the V at the ball joint cup, with a lightening hole
        gs = prism(tmp("gus"), [(0.602, 1.281), (0.602, 1.319), (0.566, 1.352), (0.566, 1.248)], 0.198, 0.202, XZ, M["arm"])
        k.boolean(gs, k.cyl(tmp("h"), P((0.582, 0.195, AX_Z)), P((0.582, 0.205, AX_Z)), 0.0085, M["arm"], seg=24))
        lo.append(gs)
        k.smooth(k.join(f"lower_control_arm_{side}", lo))
        pivot_hardware("lower_arm_front", LF, -1)      # head at the front
        pivot_hardware("lower_arm_rear", LR, 1)        # head at the rear
        zerk(f"lower_arm_front_grease_nipple_{side}", P((LF[0], LF[1] + SHELL_R, LF[2])), (0, 1, 0))
        zerk(f"lower_arm_rear_grease_nipple_{side}", P((LR[0], LR[1] + SHELL_R, LR[2])), (0, 1, 0))
        ball_joint("lower", LBJ, 1)

        # ============================================================== UPPER ARM (U-shaped weldment + adjusters)
        up = [bj_ring(UBJ)]
        for fz, nm in ((1, "front"), (-1, "rear")):
            def Z(z):
                return AX_Z + fz * (z - AX_Z)
            piv = UF if fz > 0 else UR
            O = P(piv)
            axx = (sx, 0, 0)
            # adjustable bushing housing: shell + threaded shank (one steel part)
            sh = lat(tmp("ush"), [(SHELL_BORE, -SHELL_HALF), (SHELL_R, -SHELL_HALF), (SHELL_R, SHELL_HALF),
                                  (SHELL_BORE, SHELL_HALF)], O, (0, 0, 1), M["steel"], 48, 0.0008)
            shank = lat(tmp("usk"), [(0, 0.0165), (0.0105, 0.0165), (0.0105, 0.0235), (0.0074, 0.0250)] +
                        thread_profile(0.0250, 0.0570, 0.0074, 0.0084, 0.002) + [(0, 0.0570)], O, axx, M["steel"], 24, 0)
            k.join(f"upper_arm_bushing_housing_{nm}_{side}", [sh, shank])
            lat(f"upper_arm_jam_nut_{nm}_{side}",
                [(0.0079, 0.0355), (0.0128, 0.0355), (0.0135, 0.0362), (0.0135, 0.0443), (0.0128, 0.0450), (0.0079, 0.0450)],
                O, axx, M["steel"], 6, 0)
            # weld bung with wrench flats, then the bent tube into the ball joint cup
            up.append(lat(tmp("bung"), [(0, 0.0450), (0.0112, 0.0450), (0.0112, 0.0530), (0.0125, 0.0565),
                                        (0.0125, 0.0640), (0, 0.0640)], O, axx, M["arm"], 6, 0))
            pts = [(piv[0] + 0.058, 0.520, Z(1.510)), (0.540, 0.520, Z(1.510)), (0.585, 0.5150, Z(1.487)),
                   (0.612, 0.5060, Z(1.425)), (0.6235, 0.5005, Z(1.362)), (0.625, 0.500, Z(1.3265))]
            up.append(k.tube(tmp("uleg"), [P(p) for p in pts], ARM_R, M["arm"], seg=24))
            up.append(bead(P((piv[0] + 0.0640, 0.520, Z(1.510))), axx, ARM_R + 0.0004, M["steel"], 0.0020))
            up.append(bead(P((0.625, 0.500, Z(1.3310))), (0, 0, 1), ARM_R + 0.0008, M["steel"]))
            pivot_hardware(f"upper_arm_{nm}", piv, -fz)
            s45 = math.sqrt(0.5)
            zerk(f"upper_arm_{nm}_grease_nipple_{side}", P((piv[0] + SHELL_R * s45, piv[1] + SHELL_R * s45, piv[2])),
                 D((s45, s45, 0)))
        k.smooth(k.join(f"upper_control_arm_{side}", up))
        ball_joint("upper", UBJ, -1)

        # ============================================================== KNUCKLE (one billet part)
        # The right knuckle is modelled (booleans + bevel); the left one is an exact mirror image of the
        # finished right mesh (same triangles, winding and normals flipped) so both sides are identical.
        def PR(p):
            return p

        def XYR(u, v, w):
            return (u, v, w)

        def ZYR(u, v, w):
            return (w, v, u)

        def XZR(u, v, w):
            return (u, w, v)

        def knuckle_right():
            yl0, yl1 = LBJ[1] + BJ_BOSS_S0, LBJ[1] + BJ_BOSS_S1          # lower boss 0.232 .. 0.258
            yu0, yu1 = UBJ[1] - BJ_BOSS_S1, UBJ[1] - BJ_BOSS_S0          # upper boss 0.442 .. 0.468
            kn = prism(tmp("kn"), [(0.625, yl0), (0.668, yl0), (0.690, 0.262), (0.690, 0.405), (0.672, yu1), (0.625, yu1),
                                   (0.625, yu0), (0.646, yu0), (0.655, 0.405), (0.655, 0.268), (0.646, yl1), (0.625, yl1)],
                       AX_Z - 0.022, AX_Z + 0.022, XYR, M["billet"])

            def U(ob):
                k.boolean(kn, ob, "UNION")

            def C(ob):
                k.boolean(kn, ob, "DIFFERENCE")
            U(k.cyl(tmp("b"), PR((0.625, yl0, AX_Z)), PR((0.625, yl1, AX_Z)), BJ_BOSS_R, M["billet"], seg=48))
            U(k.cyl(tmp("b"), PR((0.625, yu0, AX_Z)), PR((0.625, yu1, AX_Z)), BJ_BOSS_R, M["billet"], seg=48))
            U(k.cyl(tmp("b"), PR((BARREL_X0, HUB_Y, HUB_Z)), PR((BARREL_X1, HUB_Y, HUB_Z)), BARREL_R, M["billet"], seg=64))
            U(prism(tmp("web"), [(AX_Z - 0.024, 0.262), (AX_Z + 0.024, 0.262), (AX_Z + 0.054, 0.303), (AX_Z + 0.054, 0.357),
                                 (AX_Z + 0.024, 0.420), (AX_Z - 0.024, 0.420), (AX_Z - 0.054, 0.357), (AX_Z - 0.054, 0.303)],
                    0.655, 0.686, ZYR, M["billet"]))
            # caliper ear: outboard face on the plane |x| = 0.6634, 20 mm thick
            U(prism(tmp("ear"), rrect(EAR_Z0, EAR_Z1, EAR_Y0, EAR_Y1, 0.010), EAR_X0, EAR_X1, ZYR, M["billet"]))
            U(prism(tmp("earweb"), [(1.225, 0.290), (1.278, 0.290), (1.278, 0.370), (1.225, 0.370)], EAR_X0, EAR_X1 - EAR_WEB_STEP, ZYR, M["billet"]))
            U(prism(tmp("earrib"), [(0.6436, 1.172), (0.6436, 1.264), (0.6345, 1.264), (0.6345, 1.246)], 0.322, 0.338, XZR, M["billet"]))
            # steering arm to the tie-rod boss
            arm_poly = hull2d([(0.650, 1.330), (0.684, 1.330), (0.684, 1.352)] + arc(TRE[0], TRE[2], 0.0135, 0, 360, 28))
            U(prism(tmp("sarm"), arm_poly, 0.325, 0.345, XZR, M["billet"]))
            U(k.cyl(tmp("b"), PR((TRE[0], 0.323, TRE[2])), PR((TRE[0], 0.347, TRE[2])), 0.016, M["billet"], seg=48))
            # machined pockets on both faces of the upper neck
            pk = [(0.661, 0.387), (0.685, 0.387), (0.672, 0.438), (0.653, 0.438)]
            C(prism(tmp("pk"), pk, AX_Z + 0.017, AX_Z + 0.030, XYR, M["billet"]))
            C(prism(tmp("pk"), pk, AX_Z - 0.030, AX_Z - 0.017, XYR, M["billet"]))
            # machined pocket on the ear's inboard face, clear of the caliper bolt seats
            C(prism(tmp("pk"), rrect(1.086, 1.130, 0.297, 0.363, 0.007), EAR_X0 - 0.002, EAR_X0 + 0.006, ZYR, M["billet"]))
            # holes: ball joint tapers, tie-rod bore, caliper bolt holes
            for c, dy in ((LBJ, 1), (UBJ, -1)):
                def tr(s):
                    return 0.0095 - (s - BJ_BOSS_S0) * (0.0015 / (BJ_BOSS_S1 - BJ_BOSS_S0)) - 0.0003
                C(k.cyl(tmp("h"), PR((c[0], c[1] + dy * (BJ_BOSS_S0 - 0.004), c[2])), PR((c[0], c[1] + dy * (BJ_BOSS_S1 + 0.004), c[2])),
                        tr(BJ_BOSS_S0 - 0.004), M["billet"], r2=tr(BJ_BOSS_S1 + 0.004), seg=32))
            C(k.cyl(tmp("h"), PR((TRE[0], 0.318, TRE[2])), PR((TRE[0], 0.352, TRE[2])), 0.008, M["billet"], seg=32))
            C(k.cyl(tmp("h"), PR((0.651, 0.320, 1.386)), PR((0.651, 0.350, 1.386)), 0.0055, M["billet"], seg=24))
            for y in (0.300, 0.360):
                C(k.cyl(tmp("h"), PR((EAR_X0 - 0.004, y, 1.150)), PR((EAR_X1 + 0.004, y, 1.150)), 0.0055, M["billet"], seg=24))
            weld(kn)
            k.bevel(kn, 0.0012, 2, 30)
            kn.name = "steering_knuckle_right"
            kn.data.name = kn.name
            k.smooth(kn)
            return kn

        if sx > 0:
            knuckle_right()
        else:
            mirror_part("steering_knuckle_left", bpy.data.objects["steering_knuckle_right"])

        # inner bearing cover bolted to the flat inboard face of the bearing barrel
        cov = lat(tmp("cov"), [(0, 0), (0.0435, 0), (0.0435, 0.005), (0.0300, 0.005), (0.0262, 0.0085),
                               (0.0130, 0.0105), (0, 0.0105)], P((BARREL_X0, HUB_Y, HUB_Z)), (-sx, 0, 0), M["billet"], 64, 0)
        cov_b = []
        for i in range(4):
            an = math.radians(45 + 90 * i)
            cov_b.append((HUB_Y + 0.0365 * math.sin(an), HUB_Z + 0.0365 * math.cos(an)))
        for y, z in cov_b:
            k.boolean(cov, k.cyl(tmp("h"), P((BARREL_X0 + 0.002, y, z)), P((BARREL_X0 - 0.0085, y, z)), 0.0031, M["billet"], seg=20))
        k.bevel(cov, 0.0006, 2, 30)
        cov.name = f"knuckle_bearing_cover_{side}"
        cov.data.name = cov.name
        k.smooth(cov)
        for i, (y, z) in enumerate(cov_b):
            k.fasten(f"knuckle_bearing_cover_{i + 1}_{side}", (sx * (BARREL_X0 - 0.005), y, z), (sx, 0, 0), 0.006, 0.005, nut=False)

        # ============================================================== HUB, studs, dust cap
        x0 = BARREL_X1 - 0.0005                       # 0.5 mm into the knuckle barrel (bearing seat)
        fb = HUB_FACE_X - HUB_FLANGE_T - x0           # flange back face
        ff = HUB_FACE_X - x0
        hub = k.lathe(tmp("hub"), [(0, 0), (0.0420, 0), (0.0420, 0.0040), (0.0395, 0.0055), (0.0395, 0.0120), (0.0360, 0.0140),
                                   (0.0360, 0.0300), (0.0385, 0.0315), (0.0385, 0.0350), (0.0360, 0.0365), (0.0340, 0.0520),
                                   (0.0340, fb - 0.0090), (0.0430, fb), (0.0755, fb), (HUB_FLANGE_R, fb + 0.0025), (HUB_FLANGE_R, ff),
                                   (PILOT_R, ff), (PILOT_R, PILOT_X - x0 - 0.001), (PILOT_R - 0.001, PILOT_X - x0),
                                   (0.0245, PILOT_X - x0), (0.0245, PILOT_X - x0 - 0.0045), (0, PILOT_X - x0 - 0.0045)],
                      P((x0, HUB_Y, HUB_Z)), (sx, 0, 0), M["steel"], 72)
        # bevel before drilling: the short edges the stud holes leave on the flange would clamp the bevel to nothing
        k.bevel(hub, 0.0006, 2, 30)
        studs = []
        for i in range(5):
            an = math.radians(90 + 72 * i)
            studs.append((HUB_Y + STUD_PCD_R * math.sin(an), HUB_Z + STUD_PCD_R * math.cos(an)))
        for y, z in studs:
            k.boolean(hub, k.cyl(tmp("h"), P((HUB_FACE_X - HUB_FLANGE_T - 0.004, y, z)), P((HUB_FACE_X + 0.004, y, z)),
                                 0.0058, M["steel"], seg=24))
        hub.name = f"wheel_hub_{side}"
        hub.data.name = hub.name
        k.smooth(hub)
        xs = HUB_FACE_X - HUB_FLANGE_T                # stud head seats on the flange back face
        for i, (y, z) in enumerate(studs):
            lat(f"wheel_stud_{i + 1}_{side}",
                [(0, -0.0045), (0.0085, -0.0045), (0.0095, -0.0035), (0.0095, 0.0), (0.0061, 0.0), (0.0061, 0.0125)] +
                thread_profile(0.0125, STUD_TIP_X - xs - 0.0015, 0.0052, 0.0060, 0.00175) +
                [(0.0044, STUD_TIP_X - xs), (0, STUD_TIP_X - xs)], (sx * xs, y, z), (sx, 0, 0), M["steel"], 20, 0)
        lat(f"hub_dust_cap_{side}",
            [(0, 0), (0.0248, 0), (0.0248, 0.0045), (0.0272, 0.0045), (0.0272, 0.0065), (0.0238, 0.0070), (0.0225, 0.0150),
             (0.0190, 0.0185), (0.0080, 0.0195), (0.0080, 0.0180), (0, 0.0180)],
            P((PILOT_X - 0.0045, HUB_Y, HUB_Z)), (sx, 0, 0), M["ano"], 48, 0.0004)

        # ============================================================== COILOVER  CL -> CT
        A, B = P(CL), P(CT)
        L = math.sqrt(sum((B[i] - A[i]) ** 2 for i in range(3)))
        u = vnorm((B[0] - A[0], B[1] - A[1], B[2] - A[2]))
        nout = vnorm((sx * u[1], -sx * u[0], 0.0))                 # perpendicular to the damper, pointing outboard
        e1 = vnorm(vcross(u, (0, 0, 1)))
        e2 = vcross(u, e1)

        S = L - CO_L0                                               # everything above the seal head shifts by S
        CO_SEAT_HI = CO_SEAT_HI0 + S

        def at(t):
            return vadd(A, u, t)
        eye_prof = [(CO_EYE_BORE, -CO_EYE_HALF), (CO_EYE_R, -CO_EYE_HALF), (CO_EYE_R, CO_EYE_HALF), (CO_EYE_BORE, CO_EYE_HALF)]
        # body: lower eye, base cap, threaded tube
        body = lat(tmp("cob"), [(0, 0.0140), (0.0110, 0.0140), (0.0110, 0.0300), (0.0265, 0.0360), (0.0265, 0.0460),
                                (CO_BODY_R, 0.0480), (CO_BODY_R, 0.0600)] +
                   thread_profile(0.0600, 0.3040, CO_BODY_R, 0.0264, 0.0035) + [(CO_BODY_R, 0.3250), (0, 0.3250)],
                   A, u, M["shock"], 40, 0)
        eye = lat(tmp("coe"), eye_prof, A, (0, 0, 1), M["shock"], 40, 0.0008)
        # piggyback reservoir on the inboard-rear side: bridge (collar + web + cup) is part of the body casting
        draw = (-sx * RES_DIR_X, 0.0, -1.0)
        dd = sum(draw[i] * u[i] for i in range(3))
        dres = vnorm((draw[0] - dd * u[0], draw[1] - dd * u[1], draw[2] - dd * u[2]))
        wres = vcross(u, dres)
        RA = vadd(A, dres, RES_OFF)                                 # reservoir axis passes through RA along u

        def RW(a, b, t):                                            # (along dres, along wres, along u)
            return vadd(vadd(at(t), dres, a), wres, b)
        collar = lat(tmp("rcol"), [(0, 0.0465), (0.0300, 0.0465), (0.0310, 0.0475), (0.0310, RES_T0 + 0.0050), (0.0300, RES_T0 + 0.0060),
                                   (0, RES_T0 + 0.0060)], A, u, M["shock"], 40, 0.0006)
        cup = lat(tmp("rcup"), [(0, RES_T0 - 0.0235), (RES_R + 0.0025, RES_T0 - 0.0235), (RES_R + 0.0025, RES_T0 + 0.0005),
                                (0, RES_T0 + 0.0005)], RA, u, M["shock"], 40, 0.0008)
        web = prism(tmp("rweb"), [(0.020, -0.0125), (RES_OFF - 0.010, -0.0105), (RES_OFF - 0.010, 0.0105), (0.020, 0.0125)],
                    0.0495, RES_T0, RW, M["shock"])
        k.bevel(web, 0.0010, 2, 30)
        rib = prism(tmp("rrib"), [(0.024, -0.0030), (RES_OFF - RES_R - 0.0010, -0.0030), (RES_OFF - RES_R - 0.0010, 0.0030), (0.024, 0.0030)],
                    RES_T0 - 0.0020, RES_T0 + 0.0065, RW, M["shock"])
        k.join(f"coilover_body_{side}", [body, eye, collar, web, rib, cup])
        t1 = RES_T0 + RES_LEN
        lat(f"coilover_reservoir_{side}",
            [(0, RES_T0), (RES_R, RES_T0), (RES_R, RES_T0 + 0.0100), (RES_R - 0.0008, RES_T0 + 0.0108),
             (RES_R - 0.0008, RES_T0 + 0.0128), (RES_R, RES_T0 + 0.0136), (RES_R, t1 - 0.0136), (RES_R - 0.0008, t1 - 0.0128),
             (RES_R - 0.0008, t1 - 0.0108), (RES_R, t1 - 0.0100), (RES_R, t1), (0, t1)], RA, u, M["shock"], 40, 0.0005)
        lat(f"coilover_reservoir_cap_{side}",
            [(0, t1 - 0.0005), (RES_R + 0.0010, t1 - 0.0005), (RES_R + 0.0010, t1 + 0.0050), (RES_R - 0.0015, t1 + 0.0075),
             (0.0050, t1 + 0.0075), (0.0050, t1 + 0.0095), (0.0030, t1 + 0.0100), (0.0030, t1 + 0.0150),
             (0.0024, t1 + 0.0156), (0, t1 + 0.0156)], RA, u, M["billet"], 40, 0.0004)
        lat(f"coilover_compression_knob_{side}",
            [(0, -0.0006), (0.0050, -0.0006), (0.0050, 0.0020), (0.0090, 0.0020), (0.0090, 0.0060), (0.0078, 0.0072),
             (0, 0.0072)], vadd(RA, u, RES_T0 - 0.0235), (-u[0], -u[1], -u[2]), M["ano"], 14, 0)

        def notched(name, prof, material, r_notch, n=8, rn=0.0045):
            ob = k.lathe(tmp("nr"), prof, A, u, material, 48)
            k.bevel(ob, 0.0005, 2, 30)
            t0 = min(p[1] for p in prof) - 0.002
            t1 = max(p[1] for p in prof) + 0.002
            for i in range(n):
                an = 2 * math.pi * (i + 0.5) / n
                d = (e1[0] * math.cos(an) + e2[0] * math.sin(an), e1[1] * math.cos(an) + e2[1] * math.sin(an),
                     e1[2] * math.cos(an) + e2[2] * math.sin(an))
                k.boolean(ob, k.cyl(tmp("n"), vadd(at(t0), d, r_notch), vadd(at(t1), d, r_notch), rn, material, seg=12))
            ob.name = name
            ob.data.name = name
            return k.smooth(ob)
        notched(f"coilover_lock_ring_{side}", [(0.0255, 0.0940), (0.0360, 0.0940), (0.0360, 0.1020), (0.0255, 0.1020)],
                M["ano"], 0.0375)
        notched(f"coilover_lower_spring_perch_{side}",
                [(0.0255, 0.1020), (0.0440, 0.1020), (0.0540, 0.1080), (0.0540, CO_SEAT_LO), (0.0385, CO_SEAT_LO),
                 (0.0385, 0.1220), (0.0255, 0.1220)], M["billet"], 0.0560, 10, 0.0040)
        # spring: closed and ground ends, sitting flat on both perches
        pts = []
        per = 8
        closed, n_act = 0.75, 7.0
        h_tot = (CO_SEAT_HI - 0.0025) - (CO_SEAT_LO + 0.0025)
        p_closed = 2 * WIRE_R + 0.0003
        p_act = (h_tot - 2 * closed * p_closed) / n_act
        turns = 2 * closed + n_act
        for i in range(int(turns * per) + 1):
            tn = i / per
            if tn <= closed:
                h = tn * p_closed
            elif tn <= closed + n_act:
                h = closed * p_closed + (tn - closed) * p_act
            else:
                h = closed * p_closed + n_act * p_act + (tn - closed - n_act) * p_closed
            an = 2 * math.pi * tn
            c = at(CO_SEAT_LO + 0.0025 + h)
            pts.append((c[0] + SPRING_R * (e1[0] * math.cos(an) + e2[0] * math.sin(an)),
                        c[1] + SPRING_R * (e1[1] * math.cos(an) + e2[1] * math.sin(an)),
                        c[2] + SPRING_R * (e1[2] * math.cos(an) + e2[2] * math.sin(an))))
        spr = k.tube(f"coilover_spring_{side}", pts, WIRE_R, M["spring"], seg=16)
        k.boolean(spr, k.cyl(tmp("g"), at(CO_SEAT_LO - 0.02), at(CO_SEAT_LO), 0.07, M["spring"], seg=32))
        k.boolean(spr, k.cyl(tmp("g"), at(CO_SEAT_HI), at(CO_SEAT_HI + 0.02), 0.07, M["spring"], seg=32))
        k.smooth(spr)
        # seal head, rod, bump stop
        lat(f"coilover_seal_head_{side}",
            [(0.0077, 0.3245), (0.0262, 0.3245), (0.0262, 0.3320), (0.0225, 0.3360), (0.0140, 0.3360), (0.0120, 0.3400),
             (0.0077, 0.3400)], A, u, M["billet"], 12, 0)
        k.smooth(k.cyl(f"coilover_piston_rod_{side}", at(0.3180), at(0.4700 + S), 0.0080, M["chrome"], seg=24))
        lat(f"coilover_bump_stop_{side}",
            [(0.0077, 0.4000 + S), (0.0150, 0.4000 + S), (0.0185, 0.4070 + S), (0.0150, 0.4140 + S), (0.0195, 0.4220 + S), (0.0160, 0.4300 + S),
             (0.0200, 0.4373 + S), (0.0077, 0.4373 + S)], A, u, M["poly"], 32, 0)
        # upper perch (spigot inside the spring) and upper eye housing
        lat(f"coilover_upper_spring_perch_{side}",
            [(0.0077, 0.4370 + S), (0.0385, 0.4370 + S), (0.0385, CO_SEAT_HI), (0.0530, CO_SEAT_HI), (0.0530, 0.4510 + S), (0.0430, 0.4560 + S),
             (0.0180, 0.4560 + S), (0.0180, 0.4620 + S), (0.0077, 0.4620 + S)], A, u, M["billet"], 48, 0.0006)
        top = lat(tmp("cot"), [(0, 0.4700 + S), (0.0150, 0.4700 + S), (0.0150, 0.4800 + S), (0.0130, 0.4830 + S), (0.0130, 0.4990 + S),
                               (0.0118, 0.5000 + S), (0.0118, 0.5030 + S), (0.0130, 0.5040 + S), (0.0130, L - 0.0140),
                               (0, L - 0.0140)], A, u, M["shock"], 40, 0.0006)
        thex = lat(tmp("coth"), [(0, 0.4620 + S), (0.0180, 0.4620 + S), (0.0190, 0.4630 + S), (0.0190, 0.4735 + S), (0.0175, 0.4750 + S),
                                 (0, 0.4750 + S)], A, u, M["shock"], 6, 0)
        teye = lat(tmp("cote"), eye_prof, B, (0, 0, 1), M["shock"], 40, 0.0008)
        k.join(f"coilover_upper_eye_{side}", [top, thex, teye])
        lat(f"coilover_rebound_knob_{side}",
            [(0, 0.0125), (0.0045, 0.0125), (0.0045, 0.0160), (0.0080, 0.0160), (0.0080, 0.0255), (0.0065, 0.0270),
             (0, 0.0270)], at(0.4920 + S), nout, M["ano"], 14, 0)
        # spherical bearings + misalignment spacers (ball 20 + 2 x 10 = 40 wide), bolts
        for nm, c in (("lower", A), ("upper", B)):
            lat(f"coilover_{nm}_bearing_{side}",
                [(0.0059, -0.010), (0.0105, -0.010), (0.0133, -0.004), (0.0133, 0.004), (0.0105, 0.010), (0.0059, 0.010)],
                c, (0, 0, 1), M["chrome"], 32, 0)
            for sn, dz in (("front", 1), ("rear", -1)):
                lat(f"coilover_{nm}_spacer_{sn}_{side}",
                    [(0.0059, 0.010), (0.0085, 0.010), (0.0105, 0.0165), (0.0105, CO_GAP_HALF), (0.0059, CO_GAP_HALF)],
                    c, (0, 0, dz), M["steel"], 32, 0)
        g = CO_GAP_HALF + CL_TAB_T
        k.fasten(f"coilover_lower_{side}", (A[0], A[1], A[2] - g), (0, 0, 1), 0.012, 2 * g)
        g = CO_GAP_HALF + 0.007
        k.fasten(f"coilover_upper_{side}", (B[0], B[1], B[2] - g), (0, 0, 1), 0.012, 2 * g)

        # -------------------------------------------------------------- optional stand-ins for the frame tabs
        # (debug only: lets the hardware audit run on this section alone; never built in the team build)
        if os.environ.get("FS20_STANDIN"):
            for nm, pv in (("lf", LF), ("lr", LR), ("uf", UF), ("ur", UR)):
                for dz in (1, -1):
                    z0, z1 = sorted((pv[2] + dz * PIV_HALF, pv[2] + dz * (PIV_HALF + PIV_PLATE)))
                    t = prism(tmp("st"), arc(pv[0], pv[1], 0.022, 0, 360, 24), z0, z1, XY, M["frame"])
                    k.boolean(t, k.cyl(tmp("h"), P((pv[0], pv[1], z0 - 0.002)), P((pv[0], pv[1], z1 + 0.002)), 0.0061, M["frame"], seg=16))
                    t.name = f"standin_tab_{nm}_{'f' if dz > 0 else 'r'}_{side}"
            for dz in (1, -1):
                z0, z1 = sorted((CT[2] + dz * CO_GAP_HALF, CT[2] + dz * (CO_GAP_HALF + 0.007)))
                t = prism(tmp("st"), arc(CT[0], CT[1], 0.022, 0, 360, 24), z0, z1, XY, M["frame"])
                k.boolean(t, k.cyl(tmp("h"), P((CT[0], CT[1], z0 - 0.002)), P((CT[0], CT[1], z1 + 0.002)), 0.0061, M["frame"], seg=16))
                t.name = f"standin_tab_ct_{'f' if dz > 0 else 'r'}_{side}"

    corner(1)
    corner(-1)
