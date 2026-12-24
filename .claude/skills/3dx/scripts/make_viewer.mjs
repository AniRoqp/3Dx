#!/usr/bin/env node
// Wrap a GLB into one self-contained HTML file with an orbit viewer for the human review.
//   node make_viewer.mjs <model.glb> <viewer.html> [--title "Chair v3"]
// The page loads three.js from a CDN (needs internet when opened); the model itself is embedded.
import { readFileSync, writeFileSync } from 'node:fs';
const args = process.argv.slice(2);
const ti = args.indexOf('--title');
const title = ti >= 0 ? args.splice(ti, 2)[1] : '3Dx model review';
const [glbPath, outPath] = args;
if (!glbPath || !outPath) { console.error('usage: node make_viewer.mjs <model.glb> <viewer.html> [--title T]'); process.exit(1); }
const b64 = readFileSync(glbPath).toString('base64');
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title>
<style>
  html,body{margin:0;height:100%;background:#1c1d21;color:#e8e8ea;font:13px/1.4 system-ui,sans-serif;overflow:hidden}
  #bar{position:fixed;top:10px;left:10px;display:flex;gap:6px;flex-wrap:wrap;max-width:calc(100% - 20px)}
  button{background:#2c2e35;color:inherit;border:1px solid #454852;border-radius:6px;padding:6px 10px;cursor:pointer}
  button:hover{background:#3a3d47} button.on{background:#4b6bdc;border-color:#4b6bdc}
  #info{position:fixed;bottom:10px;left:10px;background:#000a;padding:6px 10px;border-radius:6px;white-space:pre}
  #parts{position:fixed;top:10px;right:10px;max-height:80%;overflow:auto;background:#000a;padding:8px;border-radius:6px}
  #parts label{display:block;cursor:pointer}
</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.188.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.188.0/examples/jsm/"}}</script>
</head><body>
<div id="bar"></div><div id="parts"></div><div id="info">loading…</div>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(devicePixelRatio); renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x1c1d21);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 1000);
const controls = new OrbitControls(camera, renderer.domElement);
const sun = new THREE.DirectionalLight(0xffffff, 2.2); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); scene.add(sun);
const bytes = Uint8Array.from(atob('${b64}'), (c) => c.charCodeAt(0));
const gltf = await new GLTFLoader().parseAsync(bytes.buffer, '');
scene.add(gltf.scene);
const box = new THREE.Box3().setFromObject(gltf.scene);
const c = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
let r = 0; gltf.scene.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true;
  const p = o.geometry.getAttribute('position'), v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) r = Math.max(r, v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld).distanceTo(c)); } });
const ground = new THREE.Mesh(new THREE.CircleGeometry(r * 6, 64), new THREE.ShadowMaterial({ opacity: 0.35 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = box.min.y; ground.receiveShadow = true; scene.add(ground);
const grid = new THREE.GridHelper(r * 6, 30, 0x555a66, 0x33363e); grid.position.y = box.min.y; scene.add(grid);
sun.position.copy(c).add(new THREE.Vector3(-r * 2, r * 4, r * 3)); sun.target.position.copy(c); scene.add(sun.target);
Object.assign(sun.shadow.camera, { left: -r * 2, right: r * 2, top: r * 2, bottom: -r * 2, near: 0.01, far: r * 12 }); sun.shadow.camera.updateProjectionMatrix();
// same orbit convention as the tdx engine: az 0 = front (+Z), 90 = right (+X)
function view(az, el) {
  const a = az * Math.PI / 180, e = Math.min(89.9, Math.max(-89.9, el)) * Math.PI / 180;
  const d = r * 1.05 / Math.sin(camera.fov * Math.PI / 360 * Math.min(1, camera.aspect));
  camera.position.set(c.x + d * Math.sin(a) * Math.cos(e), c.y + d * Math.sin(e), c.z + d * Math.cos(a) * Math.cos(e));
  controls.target.copy(c); controls.update();
}
const bar = document.getElementById('bar');
for (const [n, az, el] of [['Front', 0, 0], ['Right', 90, 0], ['Back', 180, 0], ['Left', -90, 0], ['Top', 0, 90], ['Iso', 35, 25]]) {
  const b = document.createElement('button'); b.textContent = n; b.onclick = () => view(az, el); bar.appendChild(b);
}
const wf = document.createElement('button'); wf.textContent = 'Wireframe';
wf.onclick = () => { wf.classList.toggle('on'); gltf.scene.traverse((o) => { if (o.isMesh) [].concat(o.material).forEach((m) => m.wireframe = wf.classList.contains('on')); }); };
bar.appendChild(wf);
const parts = document.getElementById('parts');
gltf.scene.traverse((o) => { if (!o.isMesh) return; const l = document.createElement('label'); const cb = document.createElement('input');
  cb.type = 'checkbox'; cb.checked = true; cb.onchange = () => o.visible = cb.checked; l.append(cb, ' ' + o.name); parts.appendChild(l); });
document.getElementById('info').textContent = 'W × H × D = ' + size.toArray().map((v) => v.toFixed(3)).join(' × ') + ' m\\ndrag: orbit · wheel: zoom · right-drag: pan';
function resize() { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); }
addEventListener('resize', resize); resize(); view(35, 25);
renderer.setAnimationLoop(() => renderer.render(scene, camera));
</script></body></html>`;
writeFileSync(outPath, html);
console.log(JSON.stringify({ out: outPath, bytes: html.length }));
