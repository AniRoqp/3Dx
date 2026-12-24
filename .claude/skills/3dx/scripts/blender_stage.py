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
    return p.parse_args(argv)


def y_up_to_blender(v):
    """glTF/Three.js (x, y, z) -> Blender (x, -z, y)."""
    return Vector((v[0], -v[2], v[1]))


def finish_object(ob):
    made = []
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


def add_camera(name, az, el, fov, center, radius):
    a, e = math.radians(az), math.radians(el)
    d_gl = (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
    up_gl = (0, 1, 0)
    if abs(el) > 89.9:
        s = 1 if el > 0 else -1
        up_gl = (-math.sin(a) * s, 0, -math.cos(a) * s)
    direction = y_up_to_blender(d_gl)
    up = y_up_to_blender(up_gl)
    half = math.radians(fov) / 2
    dist = radius * 1.05 / math.sin(half)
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
    finishing = {o.name: finish_object(o) for o in meshes}
    bpy.context.view_layer.update()

    center, radius, lo, hi = world_bounds(meshes)
    cams = {}
    for name, az, el in VIEWS:
        cams[name] = add_camera(f"cam_{name}", az, el, args.fov, center, radius)
    scene.camera = cams["iso"]

    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(8)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.9, 0.9, 0.92, 1)
        bg.inputs[1].default_value = 0.8
    scene.world = world

    out = {"objects": len(meshes), "finishing": {k: v for k, v in finishing.items() if v},
           "size_xyz_blender": [round(v, 5) for v in (hi - lo)]}
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
        out["blend"] = args.blend
    if args.out_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.out_glb), export_format="GLB",
                                  export_apply=True, export_yup=True, export_cameras=False, export_lights=False)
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
        out["renders"] = []
        for name in args.views.split(","):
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
