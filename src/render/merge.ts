import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
/** Join meshes that never move and share a material into one mesh per block, so the processor has fewer draw commands to send. Returns the joined meshes; the originals are released. */
export function mergeStatic(roots: THREE.Object3D[], cell = 256): THREE.Mesh[] {
  const M = new Map<string, { m: THREE.Material; c: boolean; r: boolean; g: THREE.BufferGeometry[] }>(), v = new THREE.Vector3(), old = new Set<THREE.BufferGeometry>();
  for (const root of roots) { root.updateMatrixWorld(true); root.traverse((o) => { const q = o as THREE.Mesh; if (!q.isMesh) return; const m = q.material as THREE.Material; v.setFromMatrixPosition(q.matrixWorld); const k = [m.uuid, q.castShadow, q.receiveShadow, Math.floor(v.x / cell), Math.floor(v.z / cell)].join(); let e = M.get(k); if (!e) M.set(k, (e = { m, c: q.castShadow, r: q.receiveShadow, g: [] })); const g = q.geometry.index ? q.geometry.toNonIndexed() : q.geometry.clone(); for (const a of Object.keys(g.attributes)) if (a !== 'position' && a !== 'normal' && a !== 'uv') g.deleteAttribute(a); g.applyMatrix4(q.matrixWorld); e.g.push(g); old.add(q.geometry); }); root.removeFromParent(); }
  old.forEach((g) => g.dispose()); return [...M.values()].map((e) => { const o = new THREE.Mesh(mergeGeometries(e.g)!, e.m); e.g.forEach((g) => g.dispose()); o.castShadow = e.c; o.receiveShadow = e.r; o.matrixAutoUpdate = false; return o; });
}
