import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three'; import { mergeStatic } from '../render/merge';
import { json } from '../core/assets'; import { Heightfield } from './heightfield'; import { Physics } from '../physics/physics'; import { Objects } from './objects'; import { Buildings } from './buildings'; import { Terrain } from './terrain'; import { ParkedCars, Parked, CAR, SPECS } from '../vehicle/carModel'; import { patch, SNOW } from '../render/shared';
type P2 = [number, number];
/** Far away the ground mesh gets coarser than these thin things: raise them a little with distance and pull them towards the eye along the line of sight, so they never dip in and out of the ground. */
const LIFT = '\n{ vec3 wv=transformed-cameraPosition; float ld=length(wv); transformed.y+=smoothstep(90.,420.,ld)*.16; transformed-=wv*(.0012+.004/max(ld,1.)); }';
const Y1 = new THREE.Vector3(0, 1, 0);
/** Road paint, kerbs, crossings, bus shelters, post boxes, pontoons and parked cars. */
export class Props {
  lines: { l: P2[]; on: number; gap: number; ph: number; c?: string; z?: P2[][] }[] = []; group = new THREE.Group(); cars = new ParkedCars(); data: any; private grid = new Map<string, P2[][]>();
  constructor(private hf: Heightfield, private ph: Physics, private obj: Objects, private b: Buildings, private t: Terrain) {}
  private carNo = 0; private carKey = new Map<Parked, string>();
  solidCar(e: Parked) { const s = SPECS[e.k], q = new THREE.Quaternion().setFromRotationMatrix(e.m), m = new THREE.Vector3(0, 0.76, (s.lr - s.lf) / 2).applyQuaternion(q).add(e.p), key = `car${this.carNo++}`; this.carKey.set(e, key); this.ph.addStatic(key, m.x, m.z, () => RAPIER.ColliderDesc.cuboid((CAR.W * s.w) / 2, s.van ? 0.95 : 0.62, (s.lf + s.lr) / 2).setTranslation(m.x, m.y + (s.van ? 0.33 : 0), m.z).setRotation(q)); }
  /** Take a parked car away, because somebody drives it, or leave one behind. */
  takeCar(e: Parked) { this.cars.remove(e); const k = this.carKey.get(e); if (k) this.ph.removeStatic(k); this.carKey.delete(e); }
  leaveCar(p: THREE.Vector3, q: THREE.Quaternion, color: number, k: number, no: number) { const n = new THREE.Vector3(0, 1, 0).applyQuaternion(q), f = new THREE.Vector3(0, 0, -1).applyQuaternion(q), e = this.cars.put(p, Math.atan2(-f.x, -f.z), n, color, k, no, q); this.solidCar(e); return e; }
  async load() { [this.data, this.lines] = await Promise.all([json('props.json'), json('lines.json')]); this.paint(); this.kerbs(); this.small(); this.parked(); this.group.add(this.cars.group); }
  private solid(x: number, z: number, y: number, h: [number, number, number], yaw = 0, k = '') { this.ph.addStatic(`p${k}${x.toFixed(1)}_${z.toFixed(1)}_${y.toFixed(1)}`, x, z, () => RAPIER.ColliderDesc.cuboid(...h).setTranslation(x, y, z).setRotation(new THREE.Quaternion().setFromAxisAngle(Y1, yaw)).setFriction(0.6)); }
  private paint() {
    const V: number[] = [], C: number[] = [], H = (p: P2) => this.hf.top(p[0], -p[1]) + 0.018, W = [0.62, 0.62, 0.6], Y = [0.62, 0.4, 0.05], D = this.obj.data;
    const quad = (a: P2, b: P2, c: P2, d: P2, col: number[]) => { if (this.hf.mouth(a[0], -a[1]) || this.hf.mouth(c[0], -c[1])) return; const up = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0; for (const p of up ? [a, b, c, a, c, d] : [a, c, b, a, d, c]) { V.push(p[0], H(p), -p[1]); C.push(...col); } };
    const ribbon = (l: P2[], off: number, w: number, on: number, gap: number, col: number[], ph0 = 0) => {
      let s = gap ? on + gap - ph0 : 0; for (let i = 1; i < l.length; i++) {
        const a = l[i - 1], b = l[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 0.01) continue; const t = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], n = [t[1], -t[0]], at = (u: number, o: number): P2 => [a[0] + t[0] * u + n[0] * o, a[1] + t[1] * u + n[1] * o];
        for (let u = 0; u < L - 1e-3; ) { const cyc = on + gap, ph = gap ? s % cyc : 0, ink = !gap || ph < on, e = Math.max(0.01, Math.min(L - u, gap ? (ink ? on - ph : cyc - ph) : 2, 2)); if (ink) quad(at(u, off - w / 2), at(u + e, off - w / 2), at(u + e, off + w / 2), at(u, off + w / 2), col); u += e; s += e; }
      }
    };
    const mid = this.lines.filter((l) => !l.z && l.c !== 'w').flatMap((l) => l.l), cell = new Set(mid.flatMap((p, i) => { const q = mid[i + 1] ?? p, L = Math.hypot(q[0] - p[0], q[1] - p[1]), n = L > 60 ? 0 : Math.ceil(L / 2); return Array.from({ length: n + 1 }, (_, k) => `${Math.round((p[0] + ((q[0] - p[0]) * k) / (n || 1)) / 3)}_${Math.round((p[1] + ((q[1] - p[1]) * k) / (n || 1)) / 3)}`); })), twice = (l: P2[]) => { const c = l[l.length >> 1], i = Math.round(c[0] / 3), j = Math.round(c[1] / 3); for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) if (cell.has(`${i + a}_${j + b}`)) return true; return false; };
    for (const l of D.lines) { if (/Kantlinje/.test(l.t) || (l.c === 'Gul' && twice(l.l))) continue; /* edge lines come from lines.json */ const c = l.c === 'Gul' ? Y : W; if (/Dobbel/.test(l.t)) { ribbon(l.l, 0.11, 0.1, 1, 0, c); ribbon(l.l, -0.11, 0.1, 1, 0, c); } else if (/Varsel/.test(l.t)) ribbon(l.l, 0, 0.1, 9, 3, c); else ribbon(l.l, 0, 0.1, 1, /stiplet/.test(l.t) ? 1 : 0, c); }
    // one smooth line per road for the yellow centre line and the white edge lines, plus straightened zebra crossings (tools/geo/build_lines.py)
    for (const l of this.lines) if (l.z) for (const q of l.z) quad(q[0], q[1], q[2], q[3], W); else ribbon(l.l, 0, 0.1, l.on, l.gap, l.c === 'w' ? W : Y, l.ph);
    const drawn = this.lines.filter((l) => l.z).map((l) => l.z![0][0]);
    for (const c of D.crossings as P2[][]) {
      if (c.length < 4 || drawn.some((p) => Math.hypot(p[0] - c[0][0], p[1] - c[0][1]) < 14)) continue; const r = this.obj.nearestRoad(c.reduce((a, p) => a + p[0], 0) / c.length, c.reduce((a, p) => a + p[1], 0) / c.length); if (!r) continue; let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9;
      for (const p of c) { const u = (p[0] - r.x) * r.tx + (p[1] - r.n) * r.tn, v = (p[0] - r.x) * r.tn - (p[1] - r.n) * r.tx; a0 = Math.min(a0, u); a1 = Math.max(a1, u); b0 = Math.min(b0, v); b1 = Math.max(b1, v); }
      const at = (u: number, v: number): P2 => [r.x + r.tx * u + r.tn * v, r.n + r.tn * u - r.tx * v], h = (a1 - a0) / 2; for (let v = b0 + 0.25; v < b1 - 0.4; v += 1) for (const u of [a0, a0 + h]) quad(at(u, v), at(u + h, v), at(u + h, v + 0.5), at(u, v + 0.5), W);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(V, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(new Float32Array(V.length).map((_, i) => (i % 3 === 1 ? 1 : 0)), 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3));
    // drawn everywhere: the road surface itself carries no photographed paint
    const m = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.75, transparent: true, depthWrite: false, side: THREE.DoubleSide }), 'paint', (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvP=position.xz;' + LIFT);
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + SNOW + 'varying vec2 vP; uniform float uWet; float q21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); } float qn(vec2 p){ vec2 i=floor(p),f=fract(p); return mix(mix(q21(i),q21(i+vec2(1,0)),f.x),mix(q21(i+vec2(0,1)),q21(i+vec2(1,1)),f.x),f.y); }').replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.a=(.55+.45*smoothstep(.25,.55,qn(vP*9.)*.6+qn(vP*1.3)*.5)); if(vFogRay.y+cameraPosition.y>uSnow.x-uSnow.y) diffuseColor.a*=1.-.75*snowAt(vFogRay+cameraPosition)*smoothstep(.3,.6,qn(vP*.8)*.6+qn(vP*3.)*.4); if(diffuseColor.a<.02) discard; diffuseColor.rgb*=mix(1.,.8,uWet);'); });
    const o = new THREE.Mesh(g, m); o.receiveShadow = true; o.renderOrder = 1; this.group.add(o);
  }
  private kerbs() {
    const V: number[] = [], N: number[] = [], C: number[] = [], w = 0.06;
    for (const k of this.obj.data.kerbs) { const l = k.l as P2[], h = Math.min((k.h ?? 12) / 100, 0.18) * 0.7, c = /Granitt/.test(k.m ?? '') ? [0.165, 0.163, 0.158] : [0.2, 0.198, 0.19];
      for (let i = 1; i < l.length; i++) { const a = l[i - 1], b = l[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 0.05) continue; const n = [(b[1] - a[1]) / L, -(b[0] - a[0]) / L], S = Math.max(1, Math.round(L)), P = (u: number, o: number, y: number) => { const x = a[0] + (b[0] - a[0]) * u + n[0] * o, q = a[1] + (b[1] - a[1]) * u + n[1] * o; return [x, this.hf.top(x, -q) + y, -q]; };
        for (let j = 0; j < S; j++) { const u0 = j / S + 0.004 / L, u1 = (j + 1) / S - 0.004 / L, e = 0.92 + 0.16 * Math.abs(Math.sin((i * 7 + j) * 12.9)), F = (p: number[][], nn: number[]) => { const a = p[0], b = p[1], c2 = p[2], ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c2[0] - a[0], vy = c2[1] - a[1], vz = c2[2] - a[2], f = (uy * vz - uz * vy) * nn[0] + (uz * vx - ux * vz) * nn[1] + (ux * vy - uy * vx) * nn[2] > 0; for (const q of f ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]) { V.push(...p[q]); N.push(...nn); C.push(c[0] * e, c[1] * e, c[2] * e); } }; F([P(u0, -w, h), P(u1, -w, h), P(u1, w, h), P(u0, w, h)], [0, 1, 0]); for (const s of [1, -1]) F([P(u0, s * w, -0.1), P(u1, s * w, -0.1), P(u1, s * w, h), P(u0, s * w, h)], [n[0] * s, 0, -n[1] * s]); } } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(V, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); const m = new THREE.Mesh(g, patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, side: THREE.DoubleSide }), 'kerb', (s) => { s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>' + LIFT); })); m.castShadow = m.receiveShadow = true; this.group.add(m);
  }
  private small() {
    const was = new Set(this.group.children);
    const std = (c: number, r: number, m = 0, o = 1) => patch(new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: m, side: THREE.DoubleSide, transparent: o < 1, opacity: o }), 'props'), box = (p: THREE.Object3D, s: [number, number, number], at: [number, number, number], m: THREE.Material) => { const o = new THREE.Mesh(new THREE.BoxGeometry(...s), m); o.position.set(...at); o.castShadow = o.receiveShadow = true; p.add(o); return o; };
    const face = (p: P2) => { const r = this.obj.nearestRoad(p[0], p[1], 40); return r ? Math.atan2(r.x - p[0], -(r.n - p[1])) : 0; }, put = (p: P2) => { const g = new THREE.Group(); g.position.set(p[0], this.hf.top(p[0], -p[1]), -p[1]); g.rotation.y = face(p); this.group.add(g); return g; };
    const steel = std(0x4b4f52, 0.45, 0.7), glass = std(0x9fb2b0, 0.05, 0, 0.22), wood = std(0x7b6147, 0.85), red = std(0xc4161c, 0.35), dark = std(0x26292b, 0.6), green = std(0x2f5d3a, 0.55), pale = std(0xd8dadb, 0.4), blue = std(0x0050a0, 0.45), conc = std(0x8b8d8c, 0.9), D = this.obj.data;
    for (const s of D.shelters as P2[]) { const g = put(s), q = g.position; for (const x of [-1.9, 1.9]) for (const z of [-0.7, 0.6]) box(g, [0.07, 2.4, 0.07], [x, 1.2, z], steel); box(g, [4.2, 0.08, 1.75], [0, 2.44, 0], dark).rotation.x = 0.05; box(g, [3.75, 1.9, 0.012], [0, 1.25, -0.7], glass).castShadow = false; for (const x of [-1.9, 1.9]) box(g, [0.012, 1.9, 1.2], [x, 1.25, -0.05], glass).castShadow = false; box(g, [2.6, 0.05, 0.36], [0, 0.47, -0.42], wood); for (const x of [-1, 1]) box(g, [0.05, 0.46, 0.3], [x, 0.23, -0.42], steel); this.solid(q.x - Math.sin(g.rotation.y) * 0.7, q.z - Math.cos(g.rotation.y) * 0.7, q.y + 1.2, [1.95, 1.2, 0.06], g.rotation.y, 'sh'); }
    for (const p of D.poi) {
      const g0 = () => put(p.p), hit = (g: THREE.Group, h: [number, number, number]) => this.solid(g.position.x, g.position.z, g.position.y + h[1], h, g.rotation.y);
      if (p.v === 'post_box') { const g = g0(); box(g, [0.42, 0.62, 0.32], [0, 1.15, 0], red); box(g, [0.3, 0.035, 0.01], [0, 1.36, 0.165], dark); box(g, [0.07, 0.9, 0.07], [0, 0.45, 0], steel); hit(g, [0.22, 0.72, 0.17]); }
      else if (p.v === 'recycling') { const g = g0(); [dark, green, steel].forEach((c, i) => { box(g, [1.25, 1.35, 1.15], [(i - 1) * 1.45, 0.72, 0], c); box(g, [1.27, 0.1, 1.17], [(i - 1) * 1.45, 1.43, 0], dark); }); hit(g, [2.1, 0.75, 0.58]); }
      else if (p.v === 'charging_station') { const g = g0(); box(g, [0.5, 1.9, 0.4], [0, 0.95, 0], pale); box(g, [0.3, 0.22, 0.01], [0, 1.45, 0.205], dark); hit(g, [0.25, 0.95, 0.2]); }
      else if (p.v === 'bus_stop') { const r = this.obj.nearestRoad(p.p[0], p.p[1], 25); if (!r || D.signs.some((s: any) => Math.hypot(s.p[0] - p.p[0], s.p[1] - p.p[1]) < 12)) continue; const k = Math.max(r.d, r.r.w / 2 + 0.7) / Math.max(r.d, 0.01), g = put([r.x + (p.p[0] - r.x) * k, r.n + (p.p[1] - r.n) * k]); box(g, [0.06, 2.7, 0.06], [0, 1.35, 0], steel); g.rotation.y += Math.PI / 2; for (const z of [-0.036, 0.036]) box(g, [0.5, 0.5, 0.004], [0, 2.45, z], blue); }
    }
    for (const l of this.data.piers as P2[][]) if (l.length < 6 && !(l[0][0] > 570 && l[0][0] < 670 && l[0][1] > -810 && l[0][1] < -660) /* the marina draws its own */) for (let i = 1; i < l.length; i++) { const a = l[i - 1], b = l[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]), g = new THREE.Group(); g.position.set((a[0] + b[0]) / 2, 0.45, -(a[1] + b[1]) / 2); g.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0]); box(g, [L, 0.12, 2], [0, 0, 0], wood); box(g, [L, 0.5, 1.7], [0, -0.3, 0], conc); this.group.add(g); this.solid(g.position.x, g.position.z, 0.2, [L / 2, 0.31, 1], g.rotation.y); }
    this.group.add(...mergeStatic(this.group.children.filter((o) => !was.has(o))));
  }
  private parked() {
    const put = (x: number, n: number, yaw: number, k: number, deck?: number) => { const z = -n, y = deck ?? this.hf.top(x, z), nn = deck === undefined ? this.hf.normal(x, z, undefined, 2) : new THREE.Vector3(0, 1, 0); if (nn.y < 0.97 || y < 1) return; this.solidCar(this.cars.add(x, y, z, yaw, nn, k)); };
    this.data.bays.forEach((b: number[], i: number) => put(b[0], b[1], b[2] - Math.PI / 2, i, b[3])); // the fourth number is the height of a car deck
    this.b.garages.forEach(([gx, gn, ga], i) => { const h = Math.sin(gx * 12.9898 + gn * 4.1414) * 43758.5453, f = h - Math.floor(h), c = Math.cos(ga), s = Math.sin(ga), x = gx + c * 3.9, n = gn + s * 3.9; if (f > 0.34) return; const r = this.obj.nearestRoad(x, n, 14); if (r && r.d < r.r.w / 2 + 2.2) return; if (this.cars.list.some((q) => Math.hypot(q.p.x - x, q.p.z + n) < 5) || Math.abs(this.hf.top(x, -n) - this.hf.top(gx + c, -(gn + s))) > 0.9 || this.inside(x, n) || this.inside(x + c * 1.9, n + s * 1.9)) return; put(x, n, ga - Math.PI / 2 + (f < 0.1 ? Math.PI : 0), i + 999); });
    this.cars.build();
  }
  /** Is a point (x east, n north) inside any building footprint? */
  inside(x: number, n: number) {
    if (!this.grid.size) for (const f of this.data.footprints as P2[][]) { const xs = f.map((p) => p[0]), ns = f.map((p) => p[1]); for (let i = Math.floor(Math.min(...xs) / 40); i <= Math.floor(Math.max(...xs) / 40); i++) for (let j = Math.floor(Math.min(...ns) / 40); j <= Math.floor(Math.max(...ns) / 40); j++) { const k = `${i}_${j}`, l = this.grid.get(k); if (l) l.push(f); else this.grid.set(k, [f]); } }
    for (const f of this.grid.get(`${Math.floor(x / 40)}_${Math.floor(n / 40)}`) ?? []) { let c = false; for (let i = 0, j = f.length - 1; i < f.length; j = i++) if (f[i][1] > n !== f[j][1] > n && x < ((f[j][0] - f[i][0]) * (n - f[i][1])) / (f[j][1] - f[i][1]) + f[i][0]) c = !c; if (c) return true; } return false;
  }
}
