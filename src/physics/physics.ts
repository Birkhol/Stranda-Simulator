import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { Heightfield } from '../world/heightfield'; import { Buildings } from '../world/buildings'; import { Vegetation } from '../world/vegetation';
const T = 64;
/** Rapier world with colliders streamed around the player: 1 m terrain, building shells, trunks and street furniture. */
export class Physics {
  world!: RAPIER.World; R = RAPIER; private ter = new Map<string, RAPIER.Collider>(); private bld = new Map<string, RAPIER.Collider>(); private trk = new Map<number, RAPIER.Collider>(); private stat = new Map<string, { x: number; z: number; make: () => RAPIER.ColliderDesc; c?: RAPIER.Collider }>(); private last = new THREE.Vector3(1e9, 0, 0); step = 1 / 120; private acc = 0; before: ((dt: number) => void)[] = [];
  async init() { await RAPIER.init(); this.world = new RAPIER.World({ x: 0, y: -9.81, z: 0 }); this.world.timestep = this.step; }
  constructor(private hf: Heightfield, private b: Buildings, private v: Vegetation) {}
  addStatic(key: string, x: number, z: number, make: () => RAPIER.ColliderDesc) { this.stat.set(key, { x, z, make }); }
  removeStatic(key: string) { const s = this.stat.get(key); if (s?.c) this.world.removeCollider(s.c, true); this.stat.delete(key); }
  stream(p: { x: number; y: number; z: number }, force = false) {
    if (!force && Math.hypot(p.x - this.last.x, p.z - this.last.z) < 6) return; this.last.set(p.x, p.y, p.z); const w = this.world, i0 = Math.floor(p.x / T), j0 = Math.floor(p.z / T);
    for (let i = i0 - 1; i <= i0 + 1; i++) for (let j = j0 - 1; j <= j0 + 1; j++) { const k = `${i}_${j}`; if (this.ter.has(k)) continue; const h = new Float32Array((T + 1) * (T + 1)); for (let c = 0; c <= T; c++) for (let r = 0; r <= T; r++) h[r + c * (T + 1)] = this.hf.at(i * T + c, j * T + r); this.ter.set(k, w.createCollider(this.pierced(i, j, h) ?? RAPIER.ColliderDesc.heightfield(T, T, h, { x: T, y: 1, z: T }).setTranslation((i + 0.5) * T, 0, (j + 0.5) * T).setFriction(1))); }
    for (const [k, c] of this.ter) { const [i, j] = k.split('_').map(Number); if (Math.abs(i - i0) > 2 || Math.abs(j - j0) > 2) { w.removeCollider(c, false); this.ter.delete(k); } }
    for (const c of this.b.colliders) { const k = c.id, d = Math.max(Math.abs(c.x - p.x), Math.abs(c.z - p.z)); if (d < 200 && !this.bld.has(k)) this.bld.set(k, w.createCollider(RAPIER.ColliderDesc.trimesh(c.pos, c.idx).setFriction(0.6))); else if (d > 300 && this.bld.has(k)) { w.removeCollider(this.bld.get(k)!, false); this.bld.delete(k); } }
    const near = this.v.trunks(new THREE.Vector3(p.x, p.y, p.z), 40), ids = new Set(near.map((t) => t.i)); for (const t of near) if (!this.trk.has(t.i)) this.trk.set(t.i, w.createCollider(RAPIER.ColliderDesc.cylinder(2, t.r).setTranslation(t.x, t.y + 2, t.z))); for (const [i, c] of this.trk) if (!ids.has(i)) { w.removeCollider(c, false); this.trk.delete(i); }
    for (const s of this.stat.values()) { const d = Math.hypot(s.x - p.x, s.z - p.z); if (d < 70 && !s.c) s.c = w.createCollider(s.make()); else if (d > 95 && s.c) { w.removeCollider(s.c, false); s.c = undefined; } }
  }
  /** Ground with a tunnel opening in it: a mesh without the triangles that would close the opening. */
  private pierced(i: number, j: number, h: Float32Array) {
    if (!this.hf.portals().some((p) => Math.abs(p.x - (i + 0.5) * T) < T / 2 + 14 && Math.abs(p.z - (j + 0.5) * T) < T / 2 + 14)) return null; const n = T + 1, v = new Float32Array(n * n * 3), ix: number[] = []; for (let c = 0; c < n; c++) for (let r = 0; r < n; r++) v.set([i * T + c, h[r + c * n], j * T + r], (r + c * n) * 3);
    const P = (k: number) => new THREE.Vector3(v[k * 3], v[k * 3 + 1], v[k * 3 + 2]), tri = (a: number, b: number, c: number) => { const A = P(a), B = P(b), C = P(c), q = new THREE.Vector3(); for (let s = 0; s <= 6; s++) for (let t = 0; t <= 6 - s; t++) { q.set(0, 0, 0).addScaledVector(A, s / 6).addScaledVector(B, t / 6).addScaledVector(C, 1 - (s + t) / 6); if (this.hf.hole(q.x, q.y, q.z)) return; } ix.push(a, b, c); };
    for (let c = 0; c < T; c++) for (let r = 0; r < T; r++) { const a = r + c * n, b = a + n; tri(a, a + 1, b); tri(a + 1, b + 1, b); } return RAPIER.ColliderDesc.trimesh(v, new Uint32Array(ix)).setFriction(1);
  }
  update(dt: number) { this.acc = Math.min(this.acc + dt, 0.1); while (this.acc >= this.step) { for (const f of this.before) f(this.step); this.world.step(); this.acc -= this.step; } }
  get alpha() { return this.acc / this.step; }
}
