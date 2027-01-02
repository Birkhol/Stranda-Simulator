import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { patch } from '../render/shared'; import { Heightfield } from './heightfield'; import { Physics } from '../physics/physics'; import { Mesher, mergeGeo } from './landmarks';
export type P2 = [number, number]; export type P3 = [number, number, number];
/** Building kit for places modelled by hand: boxes, bars, railings and panels in a local frame, merged to one mesh per material, with matching collision. */
export class Kit {
  group = new THREE.Group(); protected M = new Map<THREE.Material, Mesher>(); private n = 0; protected extra: [THREE.BufferGeometry, THREE.Material][] = [];
  constructor(protected hf: Heightfield, protected ph: Physics, private key: string) {}
  protected m(k: THREE.Material) { let q = this.M.get(k); if (!q) this.M.set(k, (q = new Mesher())); return q; }
  protected solid(P: P3[]) { const x = P.reduce((a, p) => a + p[0], 0) / P.length, n = P.reduce((a, p) => a + p[1], 0) / P.length, f = new Float32Array(P.flatMap((p) => [p[0], p[2], -p[1]])); this.ph.addStatic(`${this.key}${this.n++}`, x, -n, () => RAPIER.ColliderDesc.convexHull(f)!.setFriction(0.8)); }
  /** Local frame: u along `az` (unit east/north vector), v to its left, z height NN2000. */
  protected frame(o: P2, d: P2) {
    const l = Math.hypot(...d), e: P2 = [d[0] / l, d[1] / l], P = (u: number, v: number, z: number): P3 => [o[0] + e[0] * u - e[1] * v, o[1] + e[1] * u + e[0] * v, z], D = (u: number, v: number, z = 0) => new THREE.Vector3(e[0] * u - e[1] * v, z, -(e[1] * u + e[0] * v));
    const hex = (mt: THREE.Material, u0: number, u1: number, v0: number, v1: number, a0: number, a1: number, b0: number, b1: number, solid = false) => { // a = bottom/top at u0, b = bottom/top at u1
      const q = this.m(mt); q.poly([P(u0, v0, a1), P(u1, v0, b1), P(u1, v1, b1), P(u0, v1, a1)], new THREE.Vector3(0, 1, 0), D(1, 0)); q.poly([P(u0, v0, a0), P(u1, v0, b0), P(u1, v1, b0), P(u0, v1, a0)], new THREE.Vector3(0, -1, 0)); q.poly([P(u0, v0, a0), P(u0, v1, a0), P(u0, v1, a1), P(u0, v0, a1)], D(-1, 0)); q.poly([P(u1, v0, b0), P(u1, v1, b0), P(u1, v1, b1), P(u1, v0, b1)], D(1, 0)); q.poly([P(u0, v0, a0), P(u1, v0, b0), P(u1, v0, b1), P(u0, v0, a1)], D(0, -1)); q.poly([P(u0, v1, a0), P(u1, v1, b0), P(u1, v1, b1), P(u0, v1, a1)], D(0, 1));
      if (solid) this.solid([P(u0, v0, a0), P(u1, v0, b0), P(u1, v1, b0), P(u0, v1, a0), P(u0, v0, a1), P(u1, v0, b1), P(u1, v1, b1), P(u0, v1, a1)]);
    };
    const box = (mt: THREE.Material, u0: number, u1: number, v0: number, v1: number, z0: number, z1: number, solid = false) => hex(mt, u0, u1, v0, v1, z0, z1, z0, z1, solid);
    const bar = (mt: THREE.Material, a: P3, b: P3, w: number, h = w) => this.m(mt).beam(P(...a), P(...b), w, h);
    const rail = (mt: THREE.Material, a: P3, b: P3, h: number, bars: number, gap: number, r = 0.05, solid = true) => { const L = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(L / gap)), at = (t: number, k: number): P3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t + k]; for (let i = 0; i <= n; i++) bar(mt, at(i / n, 0), at(i / n, h), r * 1.3); for (let i = 1; i <= bars; i++) bar(mt, at(0, (h * i) / bars), at(1, (h * i) / bars), r); if (solid) { const s = 0.05, c: P3[] = []; for (const t of [0, 1]) for (const k of [0, h]) for (const q of [-s, s]) { const p = at(t, k); c.push(P(p[0] - ((b[1] - a[1]) / L) * q, p[1] + ((b[0] - a[0]) / L) * q, p[2])); } this.solid(c); } };
    const cyl = (mt: THREE.Material, u: number, v: number, z0: number, z1: number, r0: number, r1 = r0, seg = 20, solid = false) => { const p = P(u, v, 0); this.add(new THREE.CylinderGeometry(r1, r0, z1 - z0, seg).translate(p[0], (z0 + z1) / 2, -p[1]), mt); if (solid) this.ph.addStatic(`${this.key}${this.n++}`, p[0], -p[1], () => RAPIER.ColliderDesc.cylinder((z1 - z0) / 2, r0).setTranslation(p[0], (z0 + z1) / 2, -p[1])); };
    /** Textured panel facing (fu, fv). */
    const panel = (c: HTMLCanvasElement, u: number, v: number, z: number, w: number, h: number, fu: number, fv: number, glow = 0) => { const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; const f = D(fu, fv), g = new THREE.PlaneGeometry(w, h).applyMatrix4(new THREE.Matrix4().makeRotationY(Math.atan2(f.x, f.z))), p = P(u, v, z); g.translate(p[0] + f.x * 0.01, z, -p[1] + f.z * 0.01); const o = new THREE.Mesh(g, patch(new THREE.MeshStandardMaterial({ map: t, roughness: 0.6, ...(glow ? { emissive: 0xffffff, emissiveMap: t, emissiveIntensity: glow } : {}) }), 'qpanel' + (glow ? 1 : 0))); o.receiveShadow = true; this.group.add(o); };
    return { P, D, hex, box, bar, rail, cyl, panel };
  }
  protected add(g: THREE.BufferGeometry, mt: THREE.Material) { this.extra.push([g.index ? g.toNonIndexed() : g, mt]); }
  protected text(w: number, h: number, bg: string, draw: (x: CanvasRenderingContext2D) => void) { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d')!; x.fillStyle = bg; x.fillRect(0, 0, w, h); draw(x); return c; }
  private rank = 0;
  /** Where faces of two materials share a plane they flicker. So every material is swollen by a hair more than the one used before it (0.2 mm, or as little as coordinates this far from the origin can hold): later details lie in front. Corners move as one, so nothing opens up. */
  private swell(g: THREE.BufferGeometry, k: number) {
    const P = g.attributes.position as THREE.BufferAttribute, N = g.attributes.normal as THREE.BufferAttribute, at = new Map<string, number[][]>(), key = (i: number) => P.getX(i) + ',' + P.getY(i) + ',' + P.getZ(i); if (!P.count) return g;
    const e = k * Math.max(2e-4, 1.2 * 2 ** (Math.floor(Math.log2(Math.max(Math.abs(P.getX(0)), Math.abs(P.getY(0)), Math.abs(P.getZ(0)), 1))) - 23)), K: string[] = [];
    for (let i = 0; i < P.count; i++) { const n = [N.getX(i), N.getY(i), N.getZ(i)], q = key(i), l = at.get(q); K.push(q); if (!l) at.set(q, [n]); else if (!l.some((m) => m[0] * n[0] + m[1] * n[1] + m[2] * n[2] > 0.9)) l.push(n); }
    for (let i = 0; i < P.count; i++) { const d = at.get(K[i])!.reduce((a, n) => [a[0] + n[0], a[1] + n[1], a[2] + n[2]], [0, 0, 0]); P.setXYZ(i, P.getX(i) + d[0] * e, P.getY(i) + d[1] * e, P.getZ(i) + d[2] * e); } return g;
  }
  /** Merge everything made so far into one mesh per material. */
  protected flush(name: string) {
    const by = new Map<THREE.Material, THREE.BufferGeometry[]>(); for (const [k, q] of this.M) by.set(k, [this.swell(q.geo(), this.rank++)]); for (const [g, k] of this.extra) { const l = by.get(k); if (l) l.push(g); else by.set(k, [g]); } for (const [k, l] of by) { const o = new THREE.Mesh(l.length > 1 ? mergeGeo(l) : l[0], k); o.castShadow = o.receiveShadow = true; o.name = name; this.group.add(o); }
    this.M.clear(); this.extra = [];
  }
}
