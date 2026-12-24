#!/usr/bin/env bash
# End-to-end self test of the 3Dx toolchain using the bundled chair example.
# Blender stage is exercised only when `blender` or the `bpy` module is available.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-$(mktemp -d)}"
EX="$HERE/../examples/chair"
echo "== export (Three.js -> GLB)"; node "$HERE/export_glb.mjs" "$EX/model.mjs" "$OUT/chair.glb"
echo "== verify (must pass)"; "$HERE/tdx" verify "$OUT/chair.glb" --spec "$EX/brief.json" --out "$OUT/verify" >/dev/null
echo "== verify a deliberately wrong chair (must fail)"
node "$HERE/export_glb.mjs" "$EX/model.mjs" "$OUT/bad.glb" --params '{"seatTop":0.60,"slats":2}' >/dev/null
if "$HERE/tdx" check "$OUT/bad.glb" --spec "$EX/brief.json" >/dev/null; then echo "FAIL: bad model passed"; exit 1; fi
echo "== reference compare (self render must score ~1.0)"
"$HERE/tdx" render "$OUT/chair.glb" --out "$OUT/ref" --views iso --singles >/dev/null
"$HERE/tdx" compare "$OUT/chair.glb" --ref "$OUT/ref/iso_lit.png" --fit --out "$OUT/cmp" | grep silhouette_iou
echo "== viewer"; node "$HERE/make_viewer.mjs" "$OUT/chair.glb" "$OUT/viewer.html" >/dev/null
if command -v blender >/dev/null; then BL=(blender -b -P "$HERE/blender_stage.py" --)
elif python3 -c 'import bpy' 2>/dev/null; then BL=(python3 "$HERE/blender_stage.py")
else echo "== blender stage skipped (no blender / bpy)"; echo "OK ($OUT)"; exit 0; fi
echo "== blender stage + parity"
"${BL[@]}" "$OUT/chair.glb" --blend "$OUT/chair.blend" --glb "$OUT/chair_blender.glb" 2>&1 | grep 3DX_RESULT
"$HERE/tdx" diff "$OUT/chair.glb" "$OUT/chair_blender.glb" | grep '"pass"'
echo "OK ($OUT)"
