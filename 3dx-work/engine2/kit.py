"""3Dx Blender kit — native Blender modelling helpers for section builders.

Everything takes **engine coordinates**: x = right (+x is the intake side), y = up, z = front (pulleys at +z).
Metres. Ground (bottom of the sump) is y = 0. The kit converts to Blender (x, -z, y) for you: never build in
raw Blender coordinates, never move/rotate/scale an object after creating it (geometry is baked in place).

Every function that makes an object takes `name` first and returns the bpy object. Names must be unique,
lower_snake_case and say what the part is (`alternator_rear_housing`, not `cylinder_12`).

One object = one real part (see RULES.md). Use join() to make a casting or weldment out of several pieces,
boolean() to cut real holes/pockets, bevel()/subsurf()/smooth() for finish, fasten() for every bolt.
"""
import math

import bpy  # must be imported before bmesh/mathutils
import bmesh
from mathutils import Matrix, Vector

SECTION = "unset"          # set by build.py before a section runs
_objs = []                 # (section, object)


# ----------------------------------------------------------------------------- basics
def V(x, y, z):
    """Engine coordinates -> Blender vector."""
    return Vector((x, -z, y))


def _v(p):
    return V(*p) if not isinstance(p, Vector) else p


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    _objs.clear()


_FINISH = ("cast", "brushed", "rubber", "carbon", "braid")


def mat(name, color, rough=0.5, metal=0.0):
    """Get/create a material. `color` is 0xRRGGBB (sRGB). Prefix the name with cast_ / brushed_ / rubber_ /
    carbon_ / braid_ to get that surface finish in the delivery render (e.g. 'cast_block_teal')."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    b.inputs["Base Color"].default_value = (lin((color >> 16) & 255), lin((color >> 8) & 255), lin(color & 255), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def _new(name, verts, faces, material, recalc=True, weld=True):
    if bpy.data.objects.get(name):
        raise ValueError(f"object name '{name}' is already used")
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    if weld:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if material is not None:
        me.materials.append(material)
    ob["section"] = SECTION
    _objs.append((SECTION, ob))
    return ob


def _basis(axis):
    """Two unit vectors perpendicular to `axis` (Blender space)."""
    a = axis.normalized()
    h = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    e1 = a.cross(h).normalized()
    return e1, a.cross(e1).normalized()


# ----------------------------------------------------------------------------- primitives
def box(name, center, size, material, r=0.0):
    """Axis-aligned box. center=(x,y,z), size=(sx,sy,sz) in engine axes. r>0 rounds all edges (real bevel)."""
    cx, cy, cz = center
    sx, sy, sz = (s / 2 for s in size)
    vs = [V(cx + i * sx, cy + j * sy, cz + k * sz) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = _new(name, vs, fs, material)
    if r > 0:
        bevel(ob, r, 3, angle=30)
    return ob


def cyl(name, p, q, r, material, r2=None, seg=48):
    """Solid cylinder (or cone frustum if r2 given) from point p to point q."""
    p, q = _v(p), _v(q)
    e1, e2 = _basis(q - p)
    r2 = r if r2 is None else r2
    vs, fs = [], []
    for c, rr in ((p, r), (q, r2)):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            vs.append(c + (e1 * math.cos(a) + e2 * math.sin(a)) * rr)
    for i in range(seg):
        j = (i + 1) % seg
        fs.append((i, j, seg + j, seg + i))
    fs.append(tuple(range(seg)))
    fs.append(tuple(range(seg, 2 * seg)))
    return _new(name, vs, fs, material)


def sphere(name, c, r, material, seg=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    c = _v(c)
    vs = [v.co + c for v in bm.verts]
    idx = {v: i for i, v in enumerate(bm.verts)}
    fs = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    return _new(name, vs, fs, material)


def lathe(name, profile, origin, axis, material, seg=64):
    """Solid of revolution. profile = [(radius, axial), ...] as a CLOSED loop (or starting and ending at
    radius 0), revolved about the line through `origin` along `axis` (engine vector, e.g. (0,0,1)).
    seg=6 gives a hexagon prism (nuts, hex fittings)."""
    o, ax = _v(origin), _v(axis).normalized()
    e1, e2 = _basis(ax)
    pr = list(profile)
    if pr[0] != pr[-1]:
        pr.append(pr[0])
    n = len(pr) - 1
    vs, fs = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        d = e1 * math.cos(a) + e2 * math.sin(a)
        for k in range(n):
            vs.append(o + ax * pr[k][1] + d * pr[k][0])
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n):
            k2 = (k + 1) % n
            if pr[k][0] == 0 and pr[k2][0] == 0:
                continue
            fs.append((i * n + k, i * n + k2, j * n + k2, j * n + k))
    return _new(name, vs, fs, material)


def tube(name, points, r, material, seg=24, caps=True, smooth_path=True):
    """Pipe/hose/cable through `points` (engine coords). r = radius, or a list of radii (one per point) for a
    tapering section such as a turbo volute. Ends are capped (closed solid). smooth_path=False keeps
    straight segments with sharp mitres."""
    pts = [_v(p) for p in points]
    radii = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    base = max(radii)
    cu = bpy.data.curves.new(name + "_curve", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 16
    cu.bevel_depth = base
    cu.bevel_resolution = max(2, seg // 4 - 1)
    cu.use_fill_caps = caps
    sp = cu.splines.new("BEZIER" if smooth_path else "POLY")
    if smooth_path:
        sp.bezier_points.add(len(pts) - 1)
        for bp, p, rr in zip(sp.bezier_points, pts, radii):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
            bp.radius = rr / base
    else:
        sp.points.add(len(pts) - 1)
        for sp_p, p, rr in zip(sp.points, pts, radii):
            sp_p.co = (p.x, p.y, p.z, 1)
            sp_p.radius = rr / base
    tmp = bpy.data.objects.new(name + "_curve", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    vs = [v.co.copy() for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    ob = _new(name, vs, fs, material)
    smooth(ob)
    return ob


def text(name, string, origin, right, up, height, depth, material):
    """Raised lettering (real font). origin = left end of the baseline (engine coords); right/up = engine
    direction vectors of the reading direction and of the letters' tops; height = cap height;
    depth = how far the letters stand out along right x up."""
    o, rv, uv = _v(origin), _v(right).normalized(), _v(up).normalized()
    nv = rv.cross(uv).normalized()
    cu = bpy.data.curves.new(name + "_font", "FONT")
    cu.body = string
    cu.size = height / 0.7           # Blender's size is the em height; caps are ~0.7 of it
    cu.extrude = depth / 2
    tmp = bpy.data.objects.new(name + "_font", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    m = Matrix((rv, uv, nv)).transposed().to_4x4()
    m.translation = o + nv * (depth / 2)
    vs = [m @ v.co for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    return _new(name, vs, fs, material, weld=True)


# ----------------------------------------------------------------------------- operations
def _apply(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    bpy.data.meshes.remove(old)
    return ob


def join(name, objs):
    """Fuse several pieces into ONE part (a casting with its ribs and bosses, a welded assembly).
    Overlapping pieces are fine. The pieces are consumed. Keeps each piece's material."""
    mats, bm = [], bmesh.new()
    for o in objs:
        start = len(bm.faces)
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        local = [s.material for s in o.material_slots] or [None]
        for f in bm.faces[start:]:
            m = local[min(f.material_index, len(local) - 1)]
            if m not in mats:
                mats.append(m)
            f.material_index = mats.index(m)
    for o in objs:
        _objs[:] = [(s, x) for s, x in _objs if x is not o]
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        if m is not None:
            me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["section"] = SECTION
    _objs.append((SECTION, ob))
    return ob


def boolean(a, b, op="DIFFERENCE"):
    """Cut b out of a (DIFFERENCE), merge them into one clean solid (UNION) or keep the overlap (INTERSECT).
    b is consumed. Both must be closed solids. Returns a."""
    md = a.modifiers.new("bool", "BOOLEAN")
    md.operation = op
    md.object = b
    md.solver = "EXACT"
    _apply(a)
    _objs[:] = [(s, x) for s, x in _objs if x is not b]
    me = b.data
    bpy.data.objects.remove(b)
    bpy.data.meshes.remove(me)
    return a


def bevel(ob, width, segments=2, angle=35):
    """Real chamfer/fillet on every edge sharper than `angle` degrees."""
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width = width
    md.segments = segments
    md.limit_method = "ANGLE"
    md.angle_limit = math.radians(angle)
    md.harden_normals = True
    return _apply(ob)


def subsurf(ob, levels=1):
    """Subdivision surface (rounds and densifies; shrinks boxy shapes — model the cage accordingly)."""
    md = ob.modifiers.new("subsurf", "SUBSURF")
    md.levels = md.render_levels = levels
    _apply(ob)
    return smooth(ob)


def solidify(ob, thickness):
    """Give an open sheet real thickness (inward)."""
    md = ob.modifiers.new("solid", "SOLIDIFY")
    md.thickness = thickness
    md.offset = -1
    return _apply(ob)


def smooth(ob, angle=35):
    """Smooth shading with edges sharper than `angle` kept crisp."""
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        pass
    return ob


def displace_noise(ob, strength=0.0006, scale=0.01, seed=0):
    """Fine random surface relief (sand-cast skin). Needs a dense mesh: subsurf() or bevel() first."""
    from mathutils import noise
    for v in ob.data.vertices:
        n = noise.noise(Vector((v.co.x, v.co.y, v.co.z + seed)) / scale)
        v.co += v.normal * n * strength
    ob.data.update()
    return ob


# ----------------------------------------------------------------------------- hardware
_HW = None


def fasten(name, seat, direction, d, grip, nut=True, washer=True, thread=None, material=None):
    """One bolt as separate real parts: bolt_<name>, washer_<name>, and with nut=True washer_<name>_nut +
    nut_<name>.  seat = point ON the clamped surface under the head; direction = engine vector from the head
    into the joint; d = thread diameter (0.006 = M6 ... 0.012 = M12); grip = clamped thickness.
    nut=False: blind hole, the shank continues `thread` (default 1.2 d) into the second part.
    The head/washer face lands exactly on `seat`: the clamped surface there must be flat."""
    global _HW
    m = material or _HW or mat("brushed_zinc_hardware", 0xB9BCC2, 0.35, 1.0)
    _HW = _HW or m
    s = Vector(seat)
    u = Vector(direction).normalized()
    back = (-u.x, -u.y, -u.z)
    fwd = (u.x, u.y, u.z)
    wt = 0.16 * d if washer else 0.0
    hh, nh, af = 0.65 * d, 0.8 * d, 0.92 * d

    def at(t):
        p = s + u * t
        return (p.x, p.y, p.z)
    made = []
    if washer:
        made.append(lathe(f"washer_{name}", [(0.52 * d, 0), (1.05 * d, 0), (1.05 * d, wt), (0.52 * d, wt)], at(0), back, m, 32))
    stick = grip + (thread if thread is not None else 1.2 * d) if not nut else grip + wt + nh + 0.35 * d
    head = lathe(f"_bh_{name}", [(0, 0), (af, 0), (af, 0.78 * hh), (0.82 * af, hh), (0, hh)], at(-wt), back, m, 6)
    shank = cyl(f"_bs_{name}", at(-wt - 0.0001), at(stick), 0.5 * d, m, seg=16)
    made.append(join(f"bolt_{name}", [head, shank]))
    if nut:
        if washer:
            made.append(lathe(f"washer_{name}_nut", [(0.52 * d, 0), (1.05 * d, 0), (1.05 * d, wt), (0.52 * d, wt)], at(grip), fwd, m, 32))
        made.append(lathe(f"nut_{name}", [(0.47 * d, 0), (af, 0), (af, 0.8 * nh), (0.85 * af, nh), (0.47 * d, nh)], at(grip + wt), fwd, m, 6))
    return made


# ----------------------------------------------------------------------------- output
def objects(section=None):
    return [o for s, o in _objs if section is None or s == section]


def bounds(obs):
    """(min, max) in ENGINE coordinates."""
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for o in obs:
        for v in o.data.vertices:
            e = (v.co.x, v.co.z, -v.co.y)
            for k in range(3):
                lo[k] = min(lo[k], e[k])
                hi[k] = max(hi[k], e[k])
    return lo, hi


def export_glb(path):
    import os
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for _, o in _objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(path), export_format="GLB", export_apply=True, export_yup=True,
                              use_selection=True, export_cameras=False, export_lights=False)
