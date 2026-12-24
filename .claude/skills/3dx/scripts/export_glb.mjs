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
