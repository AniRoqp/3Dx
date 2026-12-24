"""3Dx Blender stage: bring the verified GLB into Blender, finish it, save and re-export.

Run with Blender itself:
    blender -b -P blender_stage.py -- model.glb --blend out.blend --glb out_blender.glb --render renders/
or with the `bpy` Python module (pip install bpy):
    python blender_stage.py model.glb --blend out.blend --glb out_blender.glb --render renders/

What it does
  1. empty scene, metric units, import the GLB (glTF +Y up -> Blender +Z up is handled by the importer)
  2. per-object finishing driven by custom properties authored in Three.js `mesh.userData`:
       bevel: <width in metres>   -> Bevel modifier (angle-limited, 3 segments) + Weighted Normal
       subdivision: <levels>      -> Subdivision Surface modifier
       smooth: true               -> smooth shading
       solidify: <thickness in m> -> Solidify modifier (gives open surfaces real thickness)
  3. cameras named cam_front / cam_right / cam_back / cam_left / cam_top / cam_iso that reproduce the
     tdx engine's orbit cameras exactly (same bounding sphere, same fov), a sun + fill world light
  4. saves the .blend, re-exports a GLB with modifiers applied (for `tdx diff` / `tdx verify` parity),
     optionally renders every camera with Cycles (CPU-safe, works headless)
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

VIEWS = [("front", 0, 0), ("right", 90, 0), ("back", 180, 0), ("left", -90, 0), ("top", 0, 90), ("iso", 35, 25)]


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("glb")
    p.add_argument("--blend", help="save a .blend here")
    p.add_argument("--glb", dest="out_glb", help="re-export a GLB here (modifiers applied)")
    p.add_argument("--render", help="directory for per-camera PNG renders")
    p.add_argument("--size", type=int, default=768)
    p.add_argument("--samples", type=int, default=24)
    p.add_argument("--fov", type=float, default=35.0)
    p.add_argument("--views", default="front,right,back,left,top,iso")
    p.add_argument("--zoom", type=float, default=1.0, help="move the cameras closer by this factor (1.25 fills the frame; tdx-matched framing is 1.0)")
    p.add_argument("--no-chamfer", action="store_true",
                   help="with --realism: shading, floor and lights only; leave the geometry untouched "
                        "(for models that already carry their own bevels, e.g. native Blender section builds)")
    p.add_argument("--realism", action="store_true",
                   help="delivery look: real chamfers on every hard edge, procedural wear (worn edges, cavity dirt, grunge, "
                        "heat tint), finish by material name (cast_*, rubber_*, carbon_*, braid_*, brushed_*), floor, 3 area lights, denoise")
    return p.parse_args(argv)


def y_up_to_blender(v):
    """glTF/Three.js (x, y, z) -> Blender (x, -z, y)."""
    return Vector((v[0], -v[2], v[1]))


def weld(ob):
    """glTF import splits vertices per face corner. Weld them (and drop zero-area faces at lathe poles)
    so bevels run along real edges and shading is continuous; sharp edges are re-derived by angle."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    if any(not e.is_manifold for e in bm.edges):
        # merged shells that share faces/edges (lettering blocks, CSG results) would fuse into a
        # non-manifold mesh: leave such parts exactly as verified and do not chamfer them
        bm.free()
        return False
    bm.to_mesh(ob.data)
    bm.free()
    for poly in ob.data.polygons:
        poly.use_smooth = True
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(35))
    except Exception:
        pass
    ob.data.update()
    return True


def finish_object(ob, auto_bevel=False):
    made = []
    if auto_bevel and "chamfer" in ob and not ob["chamfer"]:
        auto_bevel = False                      # mesh.userData = { chamfer: false }: keep this part as verified
        made.append("kept_as_verified")
    elif auto_bevel:
        auto_bevel = weld(ob)
        made.append("weld" if auto_bevel else "kept_as_verified")
    if auto_bevel and "bevel" not in ob and "subdivision" not in ob:
        # real chamfers on every hard edge, sized to the part (2% of its smallest dimension, 0.2-1.5 mm)
        d = min(x for x in ob.dimensions if x > 1e-6) if any(x > 1e-6 for x in ob.dimensions) else 0
        if d >= 0.003:
            m = ob.modifiers.new("3dx_auto_bevel", "BEVEL")
            m.width = max(0.0002, min(0.0015, 0.02 * d))
            m.segments = 2
            m.limit_method = "ANGLE"
            m.angle_limit = math.radians(40)
            m.harden_normals = True
            made.append("auto_bevel")
    if "solidify" in ob:
        m = ob.modifiers.new("3dx_solidify", "SOLIDIFY")
        m.thickness = float(ob["solidify"])
        m.offset = -1.0
        made.append("solidify")
    if "bevel" in ob:
        m = ob.modifiers.new("3dx_bevel", "BEVEL")
        m.width = float(ob["bevel"])
        m.segments = 3
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(40)
        wn = ob.modifiers.new("3dx_weighted_normal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        made.append("bevel")
    if "subdivision" in ob:
        m = ob.modifiers.new("3dx_subsurf", "SUBSURF")
        m.levels = m.render_levels = int(ob["subdivision"])
        made.append("subdivision")
    if ob.get("smooth") or "subdivision" in ob:
        for poly in ob.data.polygons:
            poly.use_smooth = True
        made.append("smooth")
    return made


def worn_surface(nt, bsdf, bevel, name):
    """Procedural wear for paint and metal: bright worn edges, dirt in cavities, large-scale grunge,
    heat tint on titanium. Built from the material's flat colour; no UVs or image textures needed."""
    N = nt.nodes.new
    L = nt.links.new
    base = tuple(bsdf.inputs["Base Color"].default_value)
    rough0 = bsdf.inputs["Roughness"].default_value
    metal0 = bsdf.inputs["Metallic"].default_value
    coord = N("ShaderNodeTexCoord")

    def mix(fac, a, b):                      # colour mix helper (ShaderNodeMix, RGBA)
        m = N("ShaderNodeMix")
        m.data_type = "RGBA"
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (tuple, list, float, int)):
                sock.default_value = v
            else:
                L(v, sock)
        return m.outputs[2]

    def math_(op, a, b=None, clamp=False):
        m = N("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for sock, v in ((m.inputs[0], a), (m.inputs[1], b)):
            if v is None:
                continue
            if isinstance(v, (float, int)):
                sock.default_value = v
            else:
                L(v, sock)
        return m.outputs[0]

    def noise(scale, detail):
        t = N("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        L(coord.outputs["Object"], t.inputs["Vector"])
        return t.outputs["Fac"]

    # edge mask: where the rounded-edge normal departs from the true face normal
    wide = N("ShaderNodeBevel")
    wide.samples = 6
    wide.inputs["Radius"].default_value = 0.003
    geo = N("ShaderNodeNewGeometry")
    dot = N("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L(wide.outputs["Normal"], dot.inputs[0])
    L(geo.outputs["Normal"], dot.inputs[1])
    edge = N("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value = 0.86
    edge.inputs["From Max"].default_value = 0.995
    edge.inputs["To Min"].default_value = 1.0
    edge.inputs["To Max"].default_value = 0.0
    L(dot.outputs["Value"], edge.inputs["Value"])
    chips = N("ShaderNodeMapRange")          # break the edge line up into chips
    chips.inputs["From Min"].default_value = 0.42
    chips.inputs["From Max"].default_value = 0.62
    L(noise(180, 5), chips.inputs["Value"])
    edge_mask = math_("MULTIPLY", edge.outputs["Result"], chips.outputs["Result"], clamp=True)

    # cavity dirt from ambient occlusion
    ao = N("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.04
    cav = math_("SUBTRACT", 1.0, ao.outputs["AO"], clamp=True)
    dirt = math_("MULTIPLY", math_("MULTIPLY", cav, 2.6, clamp=True), 0.92)

    # large-scale grunge: slow value drift over the part
    grunge = noise(9, 8)
    drift = N("ShaderNodeMapRange")
    drift.inputs["To Min"].default_value = 0.55
    drift.inputs["To Max"].default_value = 1.12
    L(grunge, drift.inputs["Value"])
    val = N("ShaderNodeMix")
    val.data_type = "RGBA"
    val.blend_type = "MULTIPLY"
    val.inputs[0].default_value = 1.0
    val.inputs[6].default_value = base
    L(drift.outputs["Result"], val.inputs[7])
    col = val.outputs[2]
    if "heat_tint" in name:                   # welded-titanium colours: graded straw -> magenta -> blue, never a flat band
        ramp = N("ShaderNodeValToRGB")
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0.25, (0.55, 0.50, 0.42, 1)
        e[1].position, e[1].color = 0.85, (0.10, 0.25, 0.75, 1)
        for pos, c in ((0.42, (0.72, 0.50, 0.16, 1)), (0.60, (0.50, 0.14, 0.50, 1))):
            m_ = e.new(pos)
            m_.color = c
        L(noise(38, 2), ramp.inputs["Fac"])
        col = mix(0.9, col, ramp.outputs["Color"])
    elif "titan" in name or "exhaust" in name:  # heat tint: straw -> purple -> blue patches
        ramp = N("ShaderNodeValToRGB")
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0.35, (0.72, 0.52, 0.22, 1)
        e[1].position, e[1].color = 0.75, (0.18, 0.32, 0.75, 1)
        mid = e.new(0.55)
        mid.color = (0.42, 0.20, 0.55, 1)
        L(noise(5, 3), ramp.inputs["Fac"])
        col = mix(0.22, col, ramp.outputs["Color"])
    col = mix(dirt, col, (0.035, 0.028, 0.022, 1))
    painted = metal0 < 0.5
    if painted:
        hsv = N("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.78
        hsv.inputs["Value"].default_value = 0.95
        L(col, hsv.inputs["Color"])
        col = hsv.outputs["Color"]
    worn = (0.62, 0.63, 0.65, 1) if painted else tuple(min(1.0, c * 1.35 + 0.05) for c in base[:3]) + (1,)
    col = mix(math_("MULTIPLY", edge_mask, 0.85 if painted else 0.6), col, worn)
    L(col, bsdf.inputs["Base Color"])
    # roughness: grunge drift, rougher in dirt, polished on worn edges
    r = math_("ADD", rough0 - 0.14, math_("MULTIPLY", grunge, 0.30))
    r = math_("ADD", r, math_("MULTIPLY", dirt, 0.35))
    r = math_("SUBTRACT", r, math_("MULTIPLY", edge_mask, 0.18), clamp=True)
    L(r, bsdf.inputs["Roughness"])
    if painted:                               # paint chips to bare metal
        L(math_("ADD", metal0, math_("MULTIPLY", edge_mask, 0.9), clamp=True), bsdf.inputs["Metallic"])


def add_realism(scene, meshes, center, radius, lo):
    """Shading-only realism: nothing here moves a vertex, so parity with the verified GLB is kept."""
    done = set()
    for ob in meshes:
        for slot in ob.material_slots:
            m = slot.material
            if m is None or m.name in done or not m.use_nodes:
                continue
            done.add(m.name)
            nt = m.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            # 1. no real edge is razor sharp: Cycles bevel shader rounds every edge at render time
            bevel = nt.nodes.new("ShaderNodeBevel")
            bevel.samples = 6
            bevel.inputs["Radius"].default_value = 0.0012
            normal_out = bevel.outputs["Normal"]
            name = m.name.lower()
            kind = next((k for k in ("cast", "rubber", "carbon", "braid", "brushed") if name.startswith(k)), None)
            if kind:
                coord = nt.nodes.new("ShaderNodeTexCoord")
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Distance"].default_value = 0.001
                nt.links.new(bevel.outputs["Normal"], bump.inputs["Normal"])
                if kind == "carbon":       # 2x2 twill weave
                    tex = nt.nodes.new("ShaderNodeTexChecker")
                    tex.inputs["Scale"].default_value = 260
                    bump.inputs["Strength"].default_value = 0.25
                    nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
                    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
                elif kind == "braid":      # woven stainless
                    tex = nt.nodes.new("ShaderNodeTexWave")
                    tex.inputs["Scale"].default_value = 900
                    bump.inputs["Strength"].default_value = 0.5
                    nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
                    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
                else:                      # sand-cast / rubber / brushed grain
                    tex = nt.nodes.new("ShaderNodeTexNoise")
                    tex.inputs["Scale"].default_value = {"cast": 260, "rubber": 500, "brushed": 1500}[kind]
                    tex.inputs["Detail"].default_value = 6
                    bump.inputs["Strength"].default_value = {"cast": 0.6, "rubber": 0.2, "brushed": 0.12}[kind]
                    nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
                    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
                normal_out = bump.outputs["Normal"]
            nt.links.new(normal_out, bsdf.inputs["Normal"])
            if kind in (None, "cast", "brushed"):
                worn_surface(nt, bsdf, bevel, name)
    # 2. floor for contact shadows and reflections
    bpy.ops.mesh.primitive_plane_add(size=radius * 40, location=(center.x, center.y, lo.z - 0.0005))
    floor = bpy.context.active_object
    floor.name = "studio_floor"
    fm = bpy.data.materials.new("studio_floor")
    fm.use_nodes = True
    fb = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    fb.inputs["Base Color"].default_value = (0.045, 0.048, 0.052, 1)
    fb.inputs["Roughness"].default_value = 0.6
    floor.data.materials.append(fm)
    # 3. key / fill / rim area lights sized to the model
    def area(name, offset, power, size):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = power * radius * radius
        d.size = size * radius
        o = bpy.data.objects.new(name, d)
        o.location = center + Vector(offset) * radius
        o.rotation_euler = (center - o.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)
    area("key", (-2.2, -2.6, 2.6), 300, 1.6)
    area("fill", (2.8, -1.6, 1.2), 85, 3.5)
    area("rim", (0.5, 3.0, 2.2), 260, 1.6)
    return {"materials": len(done)}


def world_bounds(objs):
    """Same framing rule as tdx: bbox centre + farthest vertex distance (evaluated geometry)."""
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objs:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        pts.extend(mw @ v.co for v in me.vertices)
        ev.to_mesh_clear()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    return c, max((p - c).length for p in pts), lo, hi


def add_camera(name, az, el, fov, center, radius, zoom=1.0):
    a, e = math.radians(az), math.radians(el)
    d_gl = (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
    up_gl = (0, 1, 0)
    if abs(el) > 89.9:
        s = 1 if el > 0 else -1
        up_gl = (-math.sin(a) * s, 0, -math.cos(a) * s)
    direction = y_up_to_blender(d_gl)
    up = y_up_to_blender(up_gl)
    half = math.radians(fov) / 2
    dist = radius * 1.05 / math.sin(half) / zoom
    cam_data = bpy.data.cameras.new(name)
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(fov)
    cam_data.clip_start = max(dist - radius * 1.01, dist * 1e-3)
    cam_data.clip_end = dist + radius * 1.5
    cam = bpy.data.objects.new(name, cam_data)
    z = direction.normalized()            # camera looks along -Z, so +Z points back at the eye
    x = up.cross(z).normalized()
    y = z.cross(x)
    rot = Matrix((x, y, z)).transposed().to_4x4()
    cam.matrix_world = Matrix.Translation(center + direction * dist) @ rot
    bpy.context.scene.collection.objects.link(cam)
    return cam


def main():
    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(args.glb))
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        sys.exit("3dx: no meshes were imported")
    finishing = {o.name: finish_object(o, auto_bevel=args.realism and not args.no_chamfer) for o in meshes}
    bpy.context.view_layer.update()

    center, radius, lo, hi = world_bounds(meshes)
    cams = {}
    views = list(VIEWS)
    for v in args.views.split(","):          # custom view: name:az:el  (e.g. hero:45:25)
        if v.count(":") == 2:
            n, az, el = v.split(":")
            views.append((n, float(az), float(el)))
    for name, az, el in views:
        cams[name] = add_camera(f"cam_{name}", az, el, args.fov, center, radius, args.zoom)
    scene.camera = cams["iso"]
    if args.realism:  # the studio floor runs far in front of and behind the model: do not clip it
        for cam in cams.values():
            cam.data.clip_start = 0.02 * radius
            cam.data.clip_end = 200 * radius

    realism = add_realism(scene, meshes, center, radius, lo) if args.realism else None

    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 0.0 if args.realism else 3.0
    sun_data.angle = math.radians(8)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.9, 0.9, 0.92, 1)
        bg.inputs[1].default_value = 0.22 if args.realism else 0.8
    if args.realism and bg:
        # metal needs something to reflect: a sky dome lights and reflects, the camera sees studio grey
        nt = world.node_tree
        try:
            sky = nt.nodes.new("ShaderNodeTexSky")
            for attr, val in (("sun_disc", False), ("sun_elevation", math.radians(55))):
                if hasattr(sky, attr):          # reflections only: no hard sun shadow in a studio shot
                    setattr(sky, attr, val)
            lp = nt.nodes.new("ShaderNodeLightPath")
            env = nt.nodes.new("ShaderNodeBackground")
            env.inputs[1].default_value = 0.05
            nt.links.new(sky.outputs[0], env.inputs[0])
            mixs = nt.nodes.new("ShaderNodeMixShader")
            out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
            bg.inputs[0].default_value = (0.035, 0.04, 0.045, 1)
            bg.inputs[1].default_value = 1.0
            nt.links.new(lp.outputs["Is Camera Ray"], mixs.inputs[0])
            nt.links.new(env.outputs[0], mixs.inputs[1])
            nt.links.new(bg.outputs[0], mixs.inputs[2])
            nt.links.new(mixs.outputs[0], out.inputs[0])
        except Exception as e:  # keep the plain world if this Blender has no sky texture
            print("3dx: sky environment skipped:", e)
    scene.world = world

    out = {"objects": len(meshes), "finishing": {k: v for k, v in finishing.items() if v},
           "size_xyz_blender": [round(v, 5) for v in (hi - lo)]}
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
        out["blend"] = args.blend
    if args.out_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_glb)), exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.out_glb), export_format="GLB",
                                  export_apply=True, export_yup=True, export_cameras=False, export_lights=False, use_selection=True)
        out["glb"] = args.out_glb
    if args.render:
        os.makedirs(args.render, exist_ok=True)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = args.samples
        scene.render.resolution_x = scene.render.resolution_y = args.size
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.film_transparent = False
        if args.realism:
            scene.cycles.use_denoising = True
            try:
                scene.view_settings.look = "AgX - High Contrast"
            except Exception:
                pass
        out["renders"] = []
        for name in args.views.split(","):
            name = name.split(":")[0]
            if name not in cams:
                sys.exit(f"3dx: unknown view '{name}'")
            scene.camera = cams[name]
            scene.render.filepath = os.path.join(os.path.abspath(args.render), f"blender_{name}.png")
            bpy.ops.render.render(write_still=True)
            out["renders"].append(scene.render.filepath)
    import json
    print("3DX_RESULT " + json.dumps(out))


if __name__ == "__main__":
    main()
