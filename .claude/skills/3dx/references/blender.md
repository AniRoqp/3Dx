# Blender stage

Run only on a GLB that has **passed** `tdx verify`. Blender is for finishing and delivery, not for fixing
shape — shape fixes go back to `model.mjs` so the source of truth stays single.

```bash
# with Blender installed (developed and tested against Blender 5.3)
blender -b -P scripts/blender_stage.py -- out/model.glb \
    --blend final/model.blend --glb final/model_blender.glb --render final/renders --size 1024 --samples 64

# or with the Python module (pip install bpy)
python3 scripts/blender_stage.py out/model.glb --blend final/model.blend --glb final/model_blender.glb --render final/renders
```

The script prints one line `3DX_RESULT {json}` listing objects, applied finishing, and written files.

What it does:
1. Empty metric scene, imports the GLB (object names = mesh names; +Y up becomes Blender +Z up).
2. Applies finishing from `mesh.userData` hints as **live modifiers**: `bevel`, `subdivision`, `smooth`,
   `solidify` (see `authoring.md`).
3. Adds `cam_front`, `cam_right`, `cam_back`, `cam_left`, `cam_top`, `cam_iso` — identical framing to the
   `tdx` views (verified: Cycles render vs `tdx` silhouette IoU 1.00), a sun and a soft world light.
4. Saves the `.blend`, re-exports a GLB with modifiers applied, renders with Cycles on CPU (works headless).

## Realism mode (`--realism`)

Delivery renders should use it. Chamfers cut edges inward and never move a face, so `tdx diff` parity and the brief's contacts still hold —
re-run `tdx verify` on the delivery GLB to prove it:

- **real chamfers**: every part is welded (glTF import splits vertices) and gets a 2-segment Bevel
  modifier sized to the part (2 % of its smallest dimension, 0.2–1.5 mm). Parts whose shells share faces
  (lettering blocks, CSG results) are left exactly as verified. Expect 2–3× the triangles in the delivery GLB.
- **procedural wear** on paint and metal, from the flat material colour (no UVs needed): bright chipped
  edges (edge mask = bevel normal vs face normal, broken up by noise), dirt in cavities (ambient occlusion),
  slow grunge drift in value and roughness, heat tint on materials whose name contains `titan`/`exhaust`
- a Cycles *Bevel* node (1.2 mm) on every material as well, for edges too small to chamfer
- surface finish chosen by the **material name prefix** set in `model.mjs` (`material.name = 'cast_block'`):
  `cast_` sand-cast grain + uneven sheen, `brushed_` fine machining grain, `rubber_` matte grain,
  `carbon_` twill weave, `braid_` woven stainless
- a dark studio floor at the model's lowest point (contact shadows), key / fill / rim area lights scaled to
  the model, denoising, a contrastier view transform
- the floor is not exported: the re-exported GLB contains only the model's meshes

Not done by the script (say so if asked for photorealism): image textures and UVs, decals, dirt/wear maps,
HDRI environments, depth of field.

## Parity gate

```bash
scripts/tdx diff out/model.glb final/model_blender.glb          # every part present, same bounds
scripts/tdx verify final/model_blender.glb --spec brief.json --out out/blender   # same contract as before
scripts/tdx compare out/model.glb --ref final/renders/blender_iso.png --view iso --out out/blender_cmp
```

- `diff` fails → a part was lost/renamed, or a modifier changed its bounds (subdivision shrinks boxes:
  lower the level, or model the rounding in Three.js). `--tol` loosens it only when the brief allows.
- Blender renames duplicates to `name.001`; `diff` strips that suffix.
- Read at least `blender_iso.png` and `blender_front.png` and compare with the reference images yourself:
  this is the first time real lighting, bevel highlights and material response are visible.

## After the gate (optional, on request)

Things better done in Blender once shape is locked — do them by extending the script or with a second
`-P` script, and re-run `tdx verify` on the re-exported GLB afterwards:
UV unwrap + image textures, procedural shaders, HDRI lighting, hair/cloth, rigging, final Cycles settings,
FBX/USD/STL export (`bpy.ops.wm.usd_export`, `bpy.ops.wm.stl_export`).

If neither `blender` nor `bpy` is available: deliver the verified GLB (Blender: File → Import → glTF 2.0)
plus the exact command above, and state that the Blender stage has not been run.
