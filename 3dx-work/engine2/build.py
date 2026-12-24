#!/usr/bin/env python3
"""Build sections and export one GLB.
  python3 build.py                      # all sections -> out/engine.glb
  python3 build.py --only 40_front_drive --out out/sec40/sec.glb
  python3 build.py --only 40_front_drive --with 10_castings     # add neighbours for context
Prints a JSON summary: per-section part count, triangles, bounds, and envelope violations."""
import argparse, importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--only")
ap.add_argument("--with", dest="extra", default="")
ap.add_argument("--out", default=os.path.join(HERE, "out", "engine.glb"))
a = ap.parse_args()
names = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "sections")) if f.endswith(".py") and f[0].isdigit())
if a.only:
    names = [n for n in names if n == a.only or n in a.extra.split(",")]
    if a.only not in names:
        sys.exit(f"no section named {a.only}")
env = json.load(open(os.path.join(HERE, "envelopes.json")))
kit.reset()
summary = {}
for n in names:
    kit.SECTION = n
    spec = importlib.util.spec_from_file_location(n, os.path.join(HERE, "sections", n + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.build(kit)
    obs = kit.objects(n)
    lo, hi = kit.bounds(obs) if obs else ([0] * 3, [0] * 3)
    out = []
    for box in env.get(n, []):   # a section may have several boxes; a part must fit in at least one
        pass
    for o in obs:
        plo, phi = kit.bounds([o])
        boxes = env.get(n, [])
        if boxes and not any(all(plo[k] >= b["min"][k] - 1e-4 and phi[k] <= b["max"][k] + 1e-4 for k in range(3)) for b in boxes):
            out.append({"part": o.name, "min": [round(v, 4) for v in plo], "max": [round(v, 4) for v in phi]})
    summary[n] = {"parts": len(obs), "triangles": sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in obs),
                  "min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi], "outside_envelope": out}
json.dump({o.name: sec for sec, o in kit._objs}, open(os.path.join(os.path.dirname(os.path.abspath(a.out)), "manifest.json"), "w"))
kit.export_glb(a.out)
print("3DX_BUILD " + json.dumps({"out": a.out, "sections": summary}))
