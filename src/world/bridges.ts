import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Heightfield } from './heightfield'; import { Objects } from './objects'; import { Physics } from '../physics/physics'; import { Mesher, surf } from './landmarks';
type P3 = [number, number, number];
/** Bridge decks. Line from OSM; height and width measured from the surface model. Railing and girder design is generic (estimated). */
export class Bridges {
  group = new THREE.Group();
  constructor(private hf: Heightfield, private ph: Physics, private obj: Objects) {}
  build() {
    const asph = surf('basph', 0x646562, 0.9, 'diffuseColor.rgb*=.72+.4*fbm(vM*3.)*(.75+.5*fbm(vM*.4)); gB=(h21(floor(vM*60.))-.5)*.12;'), conc = surf('bconc', 0x8f8c84, 0.9, 'diffuseColor.rgb*=.62+.55*fbm(vM*.9)*(.75+.5*fbm(vM*7.));'), steel = surf('bsteel', 0x8c9193, 0.45, ''), M = new Map<THREE.Material, Mesher>(), m = (k: THREE.Material) => { let q = M.get(k); if (!q) M.set(k, (q = new Mesher())); return q; }, UP = new THREE.Vector3(0, 1, 0); let id = 0;
    for (const b of this.hf.decks) {
      const road = !['footway', 'path', 'cycleway'].includes(b.hw), h = b.w / 2, N = b.z.length, P = (i: number, v: number, z: number): P3 => { const u = (i / (N - 1)) * b.L; return [b.a[0] + b.d[0] * u + b.n[0] * v, b.a[1] + b.d[1] * u + b.n[1] * v, b.z[i] + z]; }, D = (v: number) => new THREE.Vector3(b.n[0] * v, 0, -b.n[1] * v), T = road ? 0.55 : 0.28;
      // where the road authority has surveyed the railing itself, that one is drawn (objects.ts) and the generic one left out
      const own = [-1, 1].map((s) => { if (!road) return false; let hit = 0, all = 0; for (let u = b.ex[0]; u <= b.ex[1]; u += 1) { all++; const f = (l: number[][]) => l.some((q, i) => { if (!i) return false; const c = [l[i - 1], q].map((p) => { const e = p[0] - b.a[0], g = p[1] - b.a[1]; return [e * b.d[0] + g * b.d[1], e * b.n[0] + g * b.n[1]]; }), [r, t] = c; if ((r[0] - u) * (t[0] - u) > 0 || Math.abs(r[0] - t[0]) < 0.01) return false; const v = (r[1] + ((t[1] - r[1]) * (u - r[0])) / (t[0] - r[0])) * s; return v > h * 0.3 && v < h + 1.5 && !this.obj.across(l[i - 1], q); }); if (this.obj.data.rails.some((r: any) => /bru/i.test(r.t ?? '') && f(r.l))) hit++; } return hit > all * 0.7; });
      for (let i = 1; i < N; i++) {
        const j = i - 1, um = ((i - 0.5) / (N - 1)) * b.L, open = um < b.ex[0] || um > b.ex[1]; /* approach: road surface only, no railing */ const inRoad = (s: number) => { if (own[(s + 1) / 2]) return true; if (!road || open || b.w < 6.5) return false; const c = P(i, s * (h - 0.13), 0), q = this.obj.nearestRoad(c[0], c[1], 12); return !!q && q.d < q.r.w / 2 + 0.55; }, no = [inRoad(-1), inRoad(1)]; /* the straight deck model of a bend must not put a railing in the lane; surveyed rails stand there */ m(asph).poly([P(j, -h, 0), P(i, -h, 0), P(i, h, 0), P(j, h, 0)], UP); m(conc).poly([P(j, -h, -T), P(i, -h, -T), P(i, h, -T), P(j, h, -T)], new THREE.Vector3(0, -1, 0));
        for (const s of [-1, 1]) { if (open) { m(conc).poly([P(j, s * h, -T), P(i, s * h, -T), P(i, s * h, 0), P(j, s * h, 0)], D(s)); continue; } m(conc).poly([P(j, s * h, -T), P(i, s * h, -T), P(i, s * h, 0.1), P(j, s * h, 0.1)], D(s)); m(conc).poly([P(j, s * h, 0.1), P(i, s * h, 0.1), P(i, s * (h - 0.28), 0.1), P(j, s * (h - 0.28), 0.1)], UP); m(conc).poly([P(j, s * (h - 0.28), 0), P(i, s * (h - 0.28), 0), P(i, s * (h - 0.28), 0.1), P(j, s * (h - 0.28), 0.1)], D(-s)); if (road && !open) for (const v of [0.35, 0.75]) m(conc).beam(P(j, s * h * v, -T - 0.35), P(i, s * h * v, -T - 0.35), 0.5, 0.75); }
        for (const [v0, v1, z0, z1] of [[-h, h, -T, 0], [-h, -h + 0.12, 0, 1.05], [h - 0.12, h, 0, 1.05]].filter((_, k) => k === 0 || (!open && !no[k - 1]))) { const F = new Float32Array([P(j, v0, z0), P(i, v0, z0), P(j, v1, z0), P(i, v1, z0), P(j, v0, z1), P(i, v0, z1), P(j, v1, z1), P(i, v1, z1)].flatMap((p) => [p[0], p[2], -p[1]])), c = P(i, 0, 0); this.ph.addStatic(`br${id++}`, c[0], -c[1], () => RAPIER.ColliderDesc.convexHull(F)!.setFriction(1)); }
        if (!open) for (const s of [-1, 1]) { if (no[(s + 1) / 2]) continue; const v = s * (h - 0.13); for (const z of road ? [0.42, 0.72, 1.08] : [0.35, 0.6, 0.85, 1.1]) m(steel).beam(P(j, v, z), P(i, v, z), 0.055, z > 1 ? 0.09 : 0.05); if (i % 4 === 1) m(steel).beam(P(j, v, 0), P(j, v, 1.08), 0.07, 0.07); }
      }
      // carriageway edge against the walkways where the measured deck is much wider than the road
      if (road && b.w > 9.5) for (const s of [-1, 1]) for (let i = 1; i < N; i++) { const um = ((i - 0.5) / (N - 1)) * b.L; if (um < b.ex[0] || um > b.ex[1]) continue; const v = b.c + s * 2.9, a = P(i - 1, v, 0.06), c = P(i, v, 0.06); m(conc).beam(a, c, 0.16, 0.14); }
      const span = b.ex[1] - b.ex[0]; if (span > 24 && !b.est) for (let k = 1; k < Math.round(span / 16); k++) { const i = Math.round(((b.ex[0] + (k * span) / Math.round(span / 16)) / b.L) * (N - 1)), a = P(i, 0, -T - 0.7); m(conc).beam([a[0], a[1], this.hf.at(a[0], -a[1]) - 3], a, b.w * 0.7, 0.8); }
    }
    for (const [k, q] of M) { const o = new THREE.Mesh(q.geo(), k); o.castShadow = o.receiveShadow = true; o.name = 'bridges'; this.group.add(o); }
  }
}
