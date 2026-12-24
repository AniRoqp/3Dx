#!/usr/bin/env node
// Three.js stage: run a model module headlessly (no browser, no GPU) and export it to GLB.
//   node export_glb.mjs <model.mjs> <out.glb> [--params '{"seatHeight":0.45}']
// The model module must `export default function build({ THREE, addons, params })` and return an
// Object3D. Metres, +Y up, +Z front. Every Mesh needs a unique semantic name.
import { pathToFileURL } from 'node:url';
import { writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { execSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
if (!existsSync(resolve(here, 'node_modules/three'))) {
  console.error('3dx: installing three.js (first run only)...');
  execSync('npm install --no-audit --no-fund --silent', { cwd: here, stdio: ['ignore', 'ignore', 'inherit'] });
}

const THREE = await import('three');
const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
const addons = {
  ...(await import('three/addons/geometries/RoundedBoxGeometry.js')),
  ...(await import('three/addons/geometries/ConvexGeometry.js')),
  ...(await import('three/addons/geometries/ParametricGeometry.js')),
  BufferGeometryUtils: await import('three/addons/utils/BufferGeometryUtils.js'),
  CSG: await import('three-bvh-csg/src/index.js'), // Brush, Evaluator, ADDITION, SUBTRACTION, INTERSECTION
};

// ---- hardware library: every fastener is its own named mesh (bolt_*, washer_*, nut_*, stud_*) ----
// fasten(add, name, seat, dir, d, grip, opts): `seat` = point on the clamped surface under the head,
// `dir` = unit vector from the head into the joint, d = thread diameter, grip = clamped thickness.
// opts: { nut: true|false, washer: true|false, mat, headMat }. Faces are placed exactly (flat-on-flat).
addons.hardware = (() => {
  const Y = new THREE.Vector3(0, 1, 0);
  const along = (g, p, dir) => { g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(Y, dir.clone().normalize())); return g.translate(p.x, p.y, p.z); };
  // geometry built along +Y from y0 to y1
  const prism = (r, y0, y1, seg) => new THREE.CylinderGeometry(r, r, y1 - y0, seg).translate(0, (y0 + y1) / 2, 0);
  const ringGeo = (rIn, rOut, y0, y1, seg) => new THREE.LatheGeometry([[rIn, y0], [rOut, y0], [rOut, y1], [rIn, y1], [rIn, y0]].map(([r, y]) => new THREE.Vector2(r, y)), seg);
  const merge = (arr) => addons.BufferGeometryUtils.mergeGeometries(arr.map((g) => (g.index ? g.toNonIndexed() : g)));
  const steel = new THREE.MeshStandardMaterial({ color: 0xb9bcc2, roughness: 0.35, metalness: 1 }); steel.name = 'zinc_hardware';
  const fasten = (add, name, seat, dir, d, grip, opts = {}) => {
    const u = dir.clone().normalize(), back = u.clone().negate(), m = opts.mat || steel;
    const wT = opts.washer === false ? 0 : 0.16 * d, headH = 0.65 * d, nutH = 0.8 * d, af = 0.92 * d; // af = hex circumradius
    const P = (t) => seat.clone().addScaledVector(u, t);
    if (wT) add(`washer_${name}`, along(ringGeo(d * 0.52, d * 1.05, 0, wT, 24), seat, back), m);
    const stick = opts.nut === false ? grip + (opts.thread ?? 1.2 * d) : grip + (opts.washer === false ? 0 : wT) + nutH + 0.35 * d; // blind: thread engagement
    add(`bolt_${name}`, along(merge([prism(af, 0, headH, 6), prism(d * 0.5, -(stick + wT), 0.0001, 12)]), P(-wT), back), opts.headMat || m);
    if (opts.nut !== false) {
      if (wT) add(`washer_${name}_nut`, along(ringGeo(d * 0.52, d * 1.05, 0, wT, 24), P(grip), u), m);
      add(`nut_${name}`, along(ringGeo(d * 0.47, af, 0, nutH, 6), P(grip + wT), u), m);
    }
  };
  // stud: plain pin from p0 to p1 (threaded stud, dowel)
  const stud = (add, name, p0, p1, d, m = steel) => {
    const dir = p1.clone().sub(p0), len = dir.length();
    add(`stud_${name}`, along(prism(d * 0.5, 0, len, 12), p0, dir), m);
  };
  return { fasten, stud, steel };
})();

// GLTFExporter needs FileReader, which Node lacks.
globalThis.FileReader ??= class {
  readAsArrayBuffer(blob) {
    blob.arrayBuffer().then((b) => { this.result = b; this.onloadend?.(); });
  }
  readAsDataURL(blob) {
    blob.arrayBuffer().then((b) => {
      this.result = `data:${blob.type};base64,${Buffer.from(b).toString('base64')}`;
      this.onloadend?.();
    });
  }
};

const args = process.argv.slice(2);
const pi = args.indexOf('--params');
const params = pi >= 0 ? JSON.parse(args[pi + 1]) : {};
if (pi >= 0) args.splice(pi, 2);
const [modelPath, outPath] = args;
if (!modelPath || !outPath) {
  console.error("usage: node export_glb.mjs <model.mjs> <out.glb> [--params '{...}']");
  process.exit(1);
}

const mod = await import(pathToFileURL(resolve(modelPath)).href + `?t=${Date.now()}`);
const build = mod.default ?? mod.build;
if (typeof build !== 'function') {
  console.error('3dx: model module must `export default function build({ THREE, addons, params })`');
  process.exit(1);
}
const root = await build({ THREE, addons, params });
if (!root?.isObject3D) {
  console.error('3dx: build() must return a THREE.Object3D');
  process.exit(1);
}
root.updateMatrixWorld(true);

// Validation: catch authoring mistakes before they reach the engine.
const problems = [];
const names = new Map();
let meshes = 0, tris = 0;
root.traverse((o) => {
  if (!o.isMesh) return;
  meshes++;
  if (!o.name) problems.push(`a mesh has no name (geometry ${o.geometry?.type}); set mesh.name = 'semantic_part_name'`);
  names.set(o.name, (names.get(o.name) ?? 0) + 1);
  const pos = o.geometry?.getAttribute('position');
  if (!pos || pos.count === 0) { problems.push(`mesh '${o.name}' has no vertices`); return; }
  for (let i = 0; i < pos.array.length; i++) {
    if (!Number.isFinite(pos.array[i])) { problems.push(`mesh '${o.name}' has NaN/Infinity vertex data`); break; }
  }
  if (!o.matrixWorld.elements.every(Number.isFinite)) problems.push(`mesh '${o.name}' has a non-finite transform`);
  if (Math.abs(o.matrixWorld.determinant()) < 1e-12) problems.push(`mesh '${o.name}' has zero scale on some axis`);
  tris += (o.geometry.index ? o.geometry.index.count : pos.count) / 3;
  const mats = Array.isArray(o.material) ? o.material : [o.material];
  for (const m of mats) {
    if (!m?.isMeshStandardMaterial) problems.push(`mesh '${o.name}' must use MeshStandardMaterial/MeshPhysicalMaterial (got ${m?.type}) so colour, roughness and metalness survive into Blender`);
  }
});
for (const [n, c] of names) if (n && c > 1) problems.push(`${c} meshes share the name '${n}'; names must be unique`);
if (meshes === 0) problems.push('build() returned no meshes');
if (problems.length) {
  console.error('3dx: export refused:\n - ' + [...new Set(problems)].join('\n - '));
  process.exit(2);
}

const glb = await new Promise((ok, fail) =>
  new GLTFExporter().parse(root, ok, fail, { binary: true, onlyVisible: true }));
mkdirSync(dirname(resolve(outPath)), { recursive: true });
writeFileSync(outPath, Buffer.from(glb));
const box = new THREE.Box3().setFromObject(root);
const size = box.getSize(new THREE.Vector3());
console.log(JSON.stringify({
  out: outPath, meshes, triangles: Math.round(tris), bytes: glb.byteLength,
  size_whd: size.toArray().map((v) => +v.toFixed(5)), min_y: +box.min.y.toFixed(5),
}));
