"""Section 10_castings — block, head, head gasket, finned sump + pan bolts + drain plug, engine mounts,
oil filter, dipstick tube.  Engine coordinates (x right, y up, z front), metres.  See PARTS.md."""
import math

# ----------------------------------------------------------------------------- datums (PARTS.md)
CYL_Z = (0.20, 0.07, -0.06, -0.19)
BULK_Z = (0.135, 0.005, -0.125)             # main-bearing bulkheads between the cylinders
BX, BY0, BY1, BZ0, BZ1 = 0.170, 0.150, 0.500, -0.258, 0.250     # block (rear ring goes on to z -0.270)
WALL = 0.148                                 # block side wall between the features
SKIRT = 0.158                                # crankcase skirt
HX, HY1, HZ0 = 0.160, 0.620, -0.270          # head
CRANK_Y = 0.25
RING_R0, RING_R1, RING_Z = 0.135, 0.215, -0.270
PAN_FLANGE_T = 0.008
PAN_Y = BY0 - PAN_FLANGE_T                   # underside of the pan flange (bolt seats)
PAN_COL_Y = 0.124                            # bottom of the bolt columns (side + front bolts seat here)
PAN_BOLT_X = 0.1525
PAN_BOLT_Z = tuple(-0.222 + i * 0.0725 for i in range(7))
MOUNT_Z0, MOUNT_Z1, MOUNT_Y0, MOUNT_Y1, MOUNT_X = -0.010, 0.090, 0.220, 0.310, 0.245
FILTER_Y, FILTER_Z = 0.230, -0.200
DIP_Z = 0.113

_n = [0]


def _u(prefix="_tmp"):
    _n[0] += 1
    return f"{prefix}_{_n[0]}"


def build(k):
    teal = k.mat("cast_block_teal", 0x18708A, 0.5, 0.35)
    silver = k.mat("cast_alu_silver", 0xC9CCD1, 0.4, 0.85)
    steel = k.mat("brushed_steel", 0x8D9096, 0.4, 0.9)
    rubber = k.mat("rubber_black", 0x151515, 0.8, 0.0)
    blue = k.mat("anodized_blue", 0x1B5FD0, 0.35, 0.6)
    gold = k.mat("anodized_gold", 0xC9A227, 0.35, 0.8)
    copper = k.mat("brushed_copper", 0xB87333, 0.35, 1.0)
    gasket_m = k.mat("brushed_gasket_steel", 0x6E7278, 0.45, 0.9)

    # ------------------------------------------------------------------------- helpers
    def prism(name, poly, plane, w0, w1, m):
        """Closed extrusion of a 2D polygon. plane 'xy' -> extruded along z, 'zy' -> along x, 'xz' -> along y."""
        def P(u, v, w):
            return {"xy": (u, v, w), "zy": (w, v, u), "xz": (u, w, v)}[plane]
        n = len(poly)
        vs = [k.V(*P(u, v, w0)) for u, v in poly] + [k.V(*P(u, v, w1)) for u, v in poly]
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        fs += [tuple(range(n)), tuple(range(n, 2 * n))]
        return k._new(name, vs, fs, m)

    def taper(name, axis, a0, r0, a1, r1, m):
        """Drafted block: rectangle r0=(u0,u1,v0,v1) at a0 lofted to r1 at a1 along `axis`.
        axis 'x': (u,v)=(y,z); 'y': (u,v)=(x,z); 'z': (u,v)=(x,y)."""
        def P(a, u, v):
            return {"x": (a, u, v), "y": (u, a, v), "z": (u, v, a)}[axis]
        vs = []
        for a, r in ((a0, r0), (a1, r1)):
            vs += [k.V(*P(a, r[0], r[2])), k.V(*P(a, r[1], r[2])), k.V(*P(a, r[1], r[3])), k.V(*P(a, r[0], r[3]))]
        fs = [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(0, 1, 2, 3), (4, 5, 6, 7)]
        return k._new(name, vs, fs, m)

    def bx(x0, x1, y0, y1, z0, z1, m, name=None):
        return k.box(name or _u(), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                     (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), m)

    def cut(a, b, op="UNION"):
        """kit.boolean with the MANIFOLD solver: EXACT left cracks (open edges) on tangent / filleted input."""
        try:
            md = a.modifiers.new("bool", "BOOLEAN")
            md.operation = op
            md.object = b
            md.solver = "MANIFOLD"
        except Exception:
            a.modifiers.clear()
            return k.boolean(a, b, op)
        k._apply(a)
        k._objs[:] = [(s_, x) for s_, x in k._objs if x is not b]
        me = b.data
        k.bpy.data.objects.remove(b)
        k.bpy.data.meshes.remove(me)
        return a

    def finish(ob, angle=18):
        """Smooth shading with crisp edges. Drops the bevel modifier's hardened custom normals first: on
        boolean output they come out tilted on the flat faces and streak the machined surfaces."""
        at = ob.data.attributes.get("custom_normal")
        if at is not None:
            ob.data.attributes.remove(at)
        return k.smooth(ob, angle)

    def fuse(base, pieces, op="UNION"):
        """Boolean pieces into base, one at a time."""
        for p_ in pieces:
            if p_ is not None:
                cut(base, p_, op)
        return base

    def hex_plug(name, seat, d, r, m, flange=True):
        """Threaded hex plug seated flat on a boss face at `seat`, standing out along d."""
        parts = []
        t = 0.0
        if flange:
            parts.append(k.lathe(_u(), [(0, 0), (1.3 * r, 0), (1.3 * r, 0.0018), (0, 0.0018)], seat, d, m, 32))
            t = 0.0016
        parts.append(k.lathe(_u(), [(0, t), (r, t), (r, t + 0.7 * r), (0.8 * r, t + 0.85 * r), (0, t + 0.85 * r)],
                             seat, d, m, 6))
        return k.join(name, parts)

    def cup_plug(name, floor, d, m):
        """Pressed steel cup (core) plug, r 21.8 mm, in a 21.5 mm pocket whose floor centre is `floor`."""
        ob = k.lathe(name, [(0, 0.0016), (0.0155, 0.0016), (0.0180, 0.0045), (0.0218, 0.0045),
                            (0.0218, -0.0003), (0, -0.0003)], floor, d, m, 48)
        return k.smooth(ob)

    # ========================================================================= BLOCK
    def block():
        b = bx(-WALL, WALL, BY0, BY1, BZ0, BZ1, teal, name="engine_block")
        # crankcase skirt with pan rail, and the deck rail with its drafted underside
        skirt = prism(_u(), [(-0.165, 0.150), (0.165, 0.150), (0.165, 0.165), (SKIRT, 0.177), (SKIRT, 0.294),
                             (WALL - 0.002, 0.314), (-WALL + 0.002, 0.314), (-SKIRT, 0.294), (-SKIRT, 0.177),
                             (-0.165, 0.165)], "xy", BZ0, BZ1, teal)
        deck = prism(_u(), [(-BX, 0.500), (-BX, 0.477), (-WALL + 0.002, 0.457), (WALL - 0.002, 0.457),
                            (BX, 0.477), (BX, 0.500)], "xy", BZ0, BZ1, teal)
        fuse(b, [skirt, deck])
        # water-jacket barrels round each bore
        L = []
        for s in (-1, 1):
            for z in CYL_Z:
                br = k.lathe(_u(), [(0, 0.292), (0.044, 0.292), (0.060, 0.322), (0.060, 0.472), (0, 0.472)],
                             (s * 0.100, 0, z), (0, 1, 0), teal, 64)
                if z + 0.060 > 0.245:                      # cylinder 1 barrel runs into the front flange
                    cut(br, bx(-0.2, 0.2, 0.25, 0.50, 0.0, 0.245, teal), "INTERSECT")
                L.append(br)
        fuse(b, L)
        # bulkhead ribs through the block, front (timing) flange and rear flange
        fuse(b, [bx(-0.164, 0.164, 0.160, 0.480, z - 0.007, z + 0.007, teal) for z in BULK_Z]
             + [bx(-BX, BX, BY0, BY1, 0.232, BZ1, teal), bx(-BX, BX, BY0, BY1, BZ0, -0.243, teal)])
        # head-bolt columns, main-cap bosses, pan-bolt bosses
        L = []
        for s in (-1, 1):
            for z in BULK_Z:
                L.append(k.lathe(_u(), [(0, 0.385), (0.007, 0.385), (0.017, 0.408), (0.017, 0.485), (0, 0.485)],
                                 (s * 0.152, 0, z), (0, 1, 0), teal, 40))
                L.append(k.cyl(_u(), (s * 0.130, 0.214, z), (s * BX, 0.214, z), 0.016, teal, seg=40))
                L.append(k.lathe(_u(), [(0, 0), (0.037, 0), (0.037, 0.022), (0.031, 0.030), (0.019, 0.034), (0, 0.034)],
                                 (s * 0.132, 0.214, z), (s, 0, 0), teal, 48))                      # bearing-cap bulge
                for dz in (-1, 1):                                                                # webs down to the pan rail
                    L.append(prism(_u(), [(z + dz * 0.012, 0.200), (z + dz * 0.050, 0.166), (z + dz * 0.012, 0.166)],
                                   "zy", s * 0.150, s * 0.1625, teal))
            for z in PAN_BOLT_Z:
                L.append(k.lathe(_u(), [(0, 0.156), (0.0095, 0.156), (0.0095, 0.181), (0.0045, 0.192), (0, 0.192)],
                                 (s * PAN_BOLT_X, 0, z), (0, 1, 0), teal, 24))
        fuse(b, L)
        # cast-in pads and bosses
        L = []
        for s in (-1, 1):
            L.append(taper(_u(), "x", s * 0.140, (0.209, 0.321, MOUNT_Z0 - 0.011, MOUNT_Z1 + 0.011),
                           s * BX, (0.217, 0.313, MOUNT_Z0 - 0.003, MOUNT_Z1 + 0.003), teal))        # mount pad
            L.append(taper(_u(), "x", s * 0.140, (0.236, 0.455, 0.144, 0.241),
                           s * BX, (0.243, 0.452, 0.150, 0.241), teal))                              # accessory pad
            for z in CYL_Z[1:]:
                L.append(k.cyl(_u(), (s * 0.120, 0.405, z), (s * 0.167, 0.405, z), 0.028, teal, seg=56))  # core plug boss
        L.append(k.cyl(_u(), (0.130, FILTER_Y, FILTER_Z), (BX, FILTER_Y, FILTER_Z), 0.041, teal, seg=64))   # filter boss
        L.append(k.cyl(_u(), (-0.130, 0.262, DIP_Z), (-BX, 0.262, DIP_Z), 0.011, teal, seg=32))             # dipstick boss
        L.append(k.cyl(_u(), (-0.120, 0.360, 0.097), (-0.168, 0.360, 0.097), 0.010, teal, seg=32))          # dipstick tab boss
        L.append(k.cyl(_u(), (-0.120, 0.348, -0.060), (-0.168, 0.348, -0.060), 0.012, teal, seg=32))        # coolant drain boss
        L.append(k.cyl(_u(), (-0.120, 0.345, -0.125), (-0.168, 0.345, -0.125), 0.013, teal, seg=32))        # knock sensor boss
        # cast datum targets (small round pads)
        for s in (-1, 1):
            for y, z in ((0.236, -0.068), (0.190, 0.118), (0.440, -0.125), (0.440, 0.005), (0.275, -0.150 if s < 0 else 0.118)):
                L.append(k.cyl(_u(), (s * 0.140, y, z), (s * (0.1605 if y < 0.3 else 0.1665), y, z), 0.0055, teal, seg=24))
        fuse(b, L)
        # main oil gallery (+x) / stiffening rail (-x)
        fuse(b, [k.cyl(_u(), (0.151, 0.303, -0.250), (0.151, 0.303, 0.240), 0.013, teal, seg=40),
                 bx(-0.164, -0.140, 0.297, 0.309, -0.250, 0.240, teal)])
        # gallery bosses and diagonal webs
        L = [k.cyl(_u(), (0.140, 0.303, z), (0.169, 0.303, z), 0.0115, teal, seg=32) for z in (-0.060, -0.150, 0.114)]
        L.append(k.tube(_u(), [(-0.1575, 0.287, -0.236), (-0.1575, 0.190, -0.186), (-0.1575, 0.287, -0.137)],
                        0.006, teal, seg=24, smooth_path=False))
        L.append(k.cyl(_u(), (0.1575, 0.180, -0.118), (0.1575, 0.180, -0.004), 0.005, teal, seg=24))
        fuse(b, L)
        # rear (bellhousing) flange ring and its webs
        fuse(b, [k.lathe(_u(), [(RING_R0, 0), (RING_R1, 0), (RING_R1, BZ0 - RING_Z), (RING_R0, BZ0 - RING_Z)],
                         (0, CRANK_Y, RING_Z), (0, 0, 1), teal, 96)])
        L = []
        for s in (-1, 1):
            for y in (0.290, 0.355) + ((0.168,) if s > 0 else ()):
                xr = math.sqrt(RING_R1 ** 2 - (y - CRANK_Y) ** 2) - 0.004
                L.append(prism(_u(), [(s * 0.140, -0.185), (s * 0.140, -0.262), (s * xr, -0.262), (s * xr, -0.250)],
                               "xz", y - 0.004, y + 0.004, teal))
        fuse(b, L)
        # pockets: core plugs
        fuse(b, [k.cyl(_u(), (s * 0.1615, 0.405, z), (s * 0.180, 0.405, z), 0.0215, teal, seg=48)
                 for s in (-1, 1) for z in CYL_Z[1:]], "DIFFERENCE")
        k.bevel(b, 0.002, 2)
        finish(b, 18)
        # raised lettering and parting flash (added after the fillets)
        extra = [k.text(_u(), "4JJ1", (0.1570, 0.224, -0.016), (0, 0, -1), (0, 1, 0), 0.030, 0.0040, teal),
                 k.text(_u(), "ISUZU", (-0.1570, 0.226, -0.110), (0, 0, 1), (0, 1, 0), 0.024, 0.0040, teal)]
        extra.append(k.text(_u(), "8-97355-970-1", (-0.1638, 0.2997, -0.112), (0, 0, 1), (0, 1, 0), 0.0065, 0.0012, teal))
        for s in (-1, 1):
            z0 = -0.182 if s > 0 else -0.130
            extra.append(bx(s * 0.157, s * 0.1592, 0.2673, 0.2687, z0, -0.024, teal))
            extra.append(bx(s * 0.157, s * 0.1592, 0.2073, 0.2087, 0.103, 0.143, teal))
        return k.join("engine_block", [b] + extra)

    blk = block()

    # block-side plugs
    for s, sd in ((-1, "left"), (1, "right")):
        for i, z in zip((2, 3, 4), CYL_Z[1:]):
            cup_plug(f"core_plug_block_{i}_{sd}", (s * 0.1615, 0.405, z), (s, 0, 0), steel)
        for i, z in enumerate(BULK_Z):
            if s < 0 and z < -0.10:
                continue                                   # starter sits here
            hex_plug(f"main_cap_side_plug_{i + 1}_{sd}", (s * BX, 0.214, z), (s, 0, 0), 0.008, steel)
    hex_plug("oil_gallery_plug_rear", (0.169, 0.303, -0.150), (1, 0, 0), 0.0065, steel)
    hex_plug("oil_gallery_plug_front", (0.169, 0.303, 0.114), (1, 0, 0), 0.0065, steel)
    hex_plug("coolant_drain_plug", (-0.168, 0.348, -0.060), (-1, 0, 0), 0.0075, gold)
    k.smooth(k.lathe("knock_sensor", [(0.0042, 0), (0.0125, 0), (0.0135, 0.0015), (0.0135, 0.0105), (0.0120, 0.012), (0.0042, 0.012)],
                     (-0.168, 0.345, -0.125), (-1, 0, 0), rubber, 40), 18)
    k.fasten("knock_sensor", (-0.180, 0.345, -0.125), (1, 0, 0), 0.008, 0.012, nut=False)
    sw = [k.lathe(_u(), [(0, 0), (0.0085, 0), (0.0085, 0.006), (0, 0.006)], (0.169, 0.303, -0.060), (1, 0, 0), steel, 6),
          k.lathe(_u(), [(0, 0.005), (0.0072, 0.005), (0.0072, 0.011), (0.005, 0.0125), (0, 0.0125)],
                  (0.169, 0.303, -0.060), (1, 0, 0), rubber, 32),
          k.cyl(_u(), (0.181, 0.303, -0.060), (0.1845, 0.303, -0.060), 0.0018, steel, seg=12)]
    k.join("oil_pressure_switch", sw)

    # ========================================================================= HEAD
    def head():
        h = bx(-0.150, 0.150, BY1, HY1, HZ0, BZ1, teal, name="cylinder_head")
        fuse(h, [bx(-HX, HX, BY1, 0.512, HZ0, BZ1, teal), bx(-HX, HX, 0.606, HY1, HZ0, BZ1, teal)])
        fuse(h, [bx(0.140, HX, 0.505, 0.612, -0.240, 0.244, teal),           # +x port face (headers + intake)
                 bx(-HX, -0.140, 0.519, 0.591, -0.232, 0.242, teal)])        # -x exhaust port face
        fuse(h, [bx(-0.158, -0.140, 0.505, 0.612, z - 0.004, z + 0.004, teal)
                 for z in (-0.253, -0.19, -0.125, -0.06, 0.005, 0.07, 0.135, 0.20)]
             + [bx(0.140, 0.158, 0.505, 0.612, -0.257, -0.249, teal)])
        cuts = []
        for z in CYL_Z:
            cuts.append(k.cyl(_u(), (-0.170, 0.555, z), (-0.125, 0.555, z), 0.0175, teal, seg=40))   # exhaust A
            cuts.append(k.cyl(_u(), (0.170, 0.545, z), (0.125, 0.545, z), 0.0170, teal, seg=40))     # header B
            cuts.append(k.cyl(_u(), (0.170, 0.598, z), (0.125, 0.598, z), 0.0140, teal, seg=40))     # intake
        for s in (-1, 1):
            cuts.append(k.cyl(_u(), (s * 0.075, 0.572, -0.2645), (s * 0.075, 0.572, -0.285), 0.0215, teal, seg=48))
            cuts.append(bx(s * 0.056, s * 0.136, 0.519, 0.545, -0.2665, -0.285, teal))
        cuts.append(bx(-0.040, 0.040, 0.520, 0.552, -0.263, -0.285, teal))
        cuts.append(bx(-0.045, 0.045, 0.566, 0.600, -0.2665, -0.285, teal))
        fuse(h, cuts, "DIFFERENCE")
        k.bevel(h, 0.0015, 2)
        return finish(h, 18)

    head()
    for s, sd in ((-1, "left"), (1, "right")):
        cup_plug(f"cam_bore_plug_{sd}", (s * 0.075, 0.572, -0.2645), (0, 0, -1), steel)
    plate = bx(-0.035, 0.035, 0.524, 0.548, -0.267, -0.263, silver, name="head_rear_coolant_cover")
    k.bevel(plate, 0.0008, 2)
    for s, sd in ((-1, "left"), (1, "right")):
        k.fasten(f"head_rear_cover_{sd}", (s * 0.025, 0.536, -0.267), (0, 0, 1), 0.006, 0.004, nut=False)

    # ========================================================================= HEAD GASKET
    k.box("head_gasket", (0, 0.500, (-0.273 + 0.2499) / 2), (0.346, 0.003, 0.5229), gasket_m)

    # ========================================================================= SUMP
    def sump():
        p = taper("oil_sump", "y", 0.084, (-0.133, 0.133, -0.231, 0.206), 0.150, (-0.1405, 0.1405, -0.2405, 0.2155), silver)
        fuse(p, [taper(_u(), "y", 0.0, (-0.118, 0.118, -0.150, 0.112), 0.100, (-0.136, 0.136, -0.200, 0.135), silver)])
        k.bevel(p, 0.006, 5)
        L = [bx(-0.165, 0.165, PAN_Y, BY0, BZ0, BZ1, silver)]
        # cooling fins up the deep side walls
        for s in (-1, 1):
            for i in range(9):
                z = -0.131 + i * 0.0275
                if (s > 0 and i == 1) or (s < 0 and i in (4, 5)):
                    continue
                L.append(prism(_u(), [(s * 0.110, 0.010), (s * 0.1290, 0.010), (s * 0.1425, 0.084), (s * 0.1455, 0.118),
                                      (s * 0.137, 0.132), (s * 0.110, 0.132)], "xy", z - 0.0025, z + 0.0025, silver))
        # fins up the front wall, sweeping forward under the shallow tray; fins up the rear slope
        for i in range(7):
            x = -0.09 + i * 0.03
            L.append(prism(_u(), [(0.105, 0.010), (0.1235, 0.010), (0.1360, 0.058), (0.198, 0.077), (0.198, 0.087),
                                  (0.105, 0.087)], "zy", x - 0.0025, x + 0.0025, silver))
        for i in range(5):
            x = -0.09 + i * 0.045
            L.append(prism(_u(), [(-0.140, 0.012), (-0.162, 0.012), (-0.198, 0.084), (-0.198, 0.087), (-0.140, 0.087)],
                           "zy", x - 0.0025, x + 0.0025, silver))
        # stiffening ribs on the shallow tray walls
        for s in (-1, 1):
            for z in (0.165, 0.188):
                L.append(prism(_u(), [(s * 0.125, 0.088), (s * 0.1375, 0.088), (s * 0.1445, 0.138), (s * 0.125, 0.138)],
                               "xy", z - 0.0025, z + 0.0025, silver))
        # bolt columns under the flange
        for s in (-1, 1):
            for z in PAN_BOLT_Z:
                L.append(k.cyl(_u(), (s * PAN_BOLT_X, PAN_COL_Y, z), (s * PAN_BOLT_X, PAN_Y + 0.002, z), 0.0095, silver, seg=32))
        for x in (-0.07, 0.07):
            L.append(k.cyl(_u(), (x, PAN_COL_Y, 0.2265), (x, PAN_Y + 0.002, 0.2265), 0.0095, silver, seg=32))
        # drain boss (+x) and level-sensor boss (-x)
        L.append(k.cyl(_u(), (0.100, 0.024, -0.1035), (0.134, 0.024, -0.1035), 0.014, silver, seg=40))
        L.append(k.cyl(_u(), (-0.100, 0.050, -0.00725), (-0.142, 0.050, -0.00725), 0.021, silver, seg=48))
        fuse(p, L)
        k.bevel(p, 0.0012, 2)
        return finish(p, 15)

    sump()
    k.lathe("sump_drain_seal", [(0.0062, 0), (0.0115, 0), (0.0115, 0.0015), (0.0062, 0.0015)],
            (0.134, 0.024, -0.1035), (1, 0, 0), copper, 32)
    k.join("sump_drain_plug", [
        k.lathe(_u(), [(0, 0), (0.0108, 0), (0.0108, 0.0025), (0, 0.0025)], (0.1355, 0.024, -0.1035), (1, 0, 0), blue, 32),
        k.lathe(_u(), [(0, 0.002), (0.0085, 0.002), (0.0085, 0.009), (0.007, 0.0105), (0, 0.0105)],
                (0.1355, 0.024, -0.1035), (1, 0, 0), blue, 6)])
    # oil level sensor on the -x wall
    sc = (-0.142, 0.050, -0.00725)
    k.join("oil_level_sensor", [
        k.lathe(_u(), [(0, 0), (0.019, 0), (0.019, 0.004), (0, 0.004)], sc, (-1, 0, 0), rubber, 40),
        k.lathe(_u(), [(0, 0.003), (0.0068, 0.003), (0.0068, 0.014), (0.0055, 0.016), (0, 0.016)], sc, (-1, 0, 0), rubber, 32),
        k.box(_u(), (-0.1545, 0.058, -0.00725), (0.009, 0.014, 0.011), rubber, r=0.001)])
    for j, dz in enumerate((-0.0125, 0.0125)):
        k.fasten(f"oil_level_sensor_{j + 1}", (-0.146, 0.050, sc[2] + dz), (1, 0, 0), 0.005, 0.004, nut=False)
    # 18 pan bolts
    n = 0
    for s in (-1, 1):
        for z in PAN_BOLT_Z:
            n += 1
            k.fasten(f"pan_{n:02d}", (s * PAN_BOLT_X, PAN_COL_Y, z), (0, 1, 0), 0.006, BY0 - PAN_COL_Y, nut=False)
    for x in (-0.07, 0.07):
        n += 1
        k.fasten(f"pan_{n:02d}", (x, PAN_COL_Y, 0.2265), (0, 1, 0), 0.006, BY0 - PAN_COL_Y, nut=False)
        n += 1
        k.fasten(f"pan_{n:02d}", (x, PAN_Y, -0.249), (0, 1, 0), 0.006, PAN_FLANGE_T, nut=False)

    # ========================================================================= ENGINE MOUNTS
    for s, sd in ((-1, "left"), (1, "right")):
        ix, iz = s * 0.215, 0.040
        br = bx(s * BX, s * 0.182, MOUNT_Y0, MOUNT_Y1, MOUNT_Z0, MOUNT_Z1, silver, name=f"engine_mount_bracket_{sd}")
        fuse(br, [bx(s * 0.180, s * 0.216, 0.262, 0.274, 0.011, 0.069, silver)])
        fuse(br, [k.cyl(_u(), (ix, 0.262, iz), (ix, 0.274, iz), 0.029, silver, seg=48)])
        fuse(br, [prism(_u(), [(s * 0.181, 0.274), (s * 0.213, 0.274), (s * 0.181, 0.308)], "xy", z0, z0 + 0.006, silver)
                  for z0 in (0.011, 0.063)]
             + [prism(_u(), [(s * 0.181, 0.262), (s * 0.188, 0.262), (s * 0.181, 0.224)], "xy", 0.036, 0.044, silver)])
        holes = [k.cyl(_u(), (s * 0.160, y, z), (s * 0.200, y, z), 0.0045, silver, seg=20)
                 for y in (0.232, 0.298) for z in (0.000, 0.080)]
        fuse(br, holes, "DIFFERENCE")
        k.bevel(br, 0.0015, 2)
        finish(br, 18)
        k.smooth(k.lathe(f"engine_mount_isolator_{sd}",
                         [(0, 0.2325), (0.0235, 0.2325), (0.0268, 0.2365), (0.0268, 0.2435), (0.0225, 0.2472),
                          (0.0268, 0.2510), (0.0268, 0.2580), (0.0235, 0.2620), (0, 0.2620)],
                         (ix, 0, iz), (0, 1, 0), rubber, 56))
        k.lathe(f"engine_mount_base_plate_{sd}", [(0, 0.2285), (0.0262, 0.2285), (0.0262, 0.2325), (0, 0.2325)],
                (ix, 0, iz), (0, 1, 0), steel, 56)
        k.fasten(f"engine_mount_stud_{sd}", (ix, 0.2285, iz), (0, 1, 0), 0.010, 0.274 - 0.2285, nut=True)
        j = 0
        for y in (0.232, 0.298):
            for z in (0.000, 0.080):
                j += 1
                k.fasten(f"engine_mount_{j}_{sd}", (s * 0.182, y, z), (-s, 0, 0), 0.008, 0.012, nut=False)

    # ========================================================================= OIL FILTER
    fo = (BX, FILTER_Y, FILTER_Z)
    can = k.lathe(_u(), [(0, 0.004), (0.0372, 0.004), (0.0385, 0.007), (0.0385, 0.060), (0.0345, 0.070), (0.025, 0.075),
                         (0, 0.075)], fo, (1, 0, 0), blue, 72)
    fuse(can, [k.cyl(_u(), (0.224, FILTER_Y + 0.0395 * math.cos(a), FILTER_Z + 0.0395 * math.sin(a)),
                     (0.250, FILTER_Y + 0.0395 * math.cos(a), FILTER_Z + 0.0395 * math.sin(a)), 0.0042, blue, seg=16)
               for a in [2 * math.pi * i / 14 for i in range(14)]], "DIFFERENCE")
    k.bevel(can, 0.0008, 2)
    finish(can, 18)
    base = k.lathe(_u(), [(0, 0), (0.036, 0), (0.0372, 0.0015), (0.0372, 0.005), (0, 0.005)], fo, (1, 0, 0), steel, 72)
    k.join("oil_filter", [can, base])

    # ========================================================================= DIPSTICK
    tube = k.tube(_u(), [(-0.1692, 0.262, DIP_Z), (-0.178, 0.264, DIP_Z), (-0.185, 0.280, DIP_Z), (-0.186, 0.320, DIP_Z),
                         (-0.186, 0.360, DIP_Z), (-0.1855, 0.420, DIP_Z), (-0.185, 0.470, DIP_Z)], 0.0045, steel, seg=20)
    collar = k.lathe(_u(), [(0, 0), (0.0085, 0), (0.0085, 0.0035), (0.006, 0.006), (0, 0.006)],
                     (-BX, 0.262, DIP_Z), (-1, 0, 0), steel, 28)
    tab = bx(-0.1705, -0.168, 0.351, 0.369, 0.087, 0.1155, steel)
    arm = bx(-0.1835, -0.170, 0.354, 0.366, 0.1105, 0.1155, steel)
    k.join("dipstick_tube", [tube, collar, tab, arm])
    k.fasten("dipstick_bracket", (-0.1705, 0.360, 0.097), (1, 0, 0), 0.006, 0.0025, nut=False)
    cap = k.lathe(_u(), [(0, 0.4695), (0.0068, 0.4695), (0.0068, 0.4780), (0.004, 0.4810), (0, 0.4810)],
                  (-0.185, 0, DIP_Z), (0, 1, 0), gold, 28)
    loop = k.tube(_u(), [(-0.185, 0.4885 + 0.0075 * math.cos(a), DIP_Z + 0.0075 * math.sin(a))
                         for a in [math.pi + 0.25 + (2 * math.pi - 0.5) * i / 12 for i in range(13)]], 0.0015, gold, seg=12)
    k.join("dipstick_handle", [cap, loop])
