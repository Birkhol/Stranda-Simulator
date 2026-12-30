import * as THREE from 'three'; import RAPIER from '@dimforge/rapier3d-compat';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { Heightfield } from '../world/heightfield'; import { Physics } from '../physics/physics'; import { NOISE, patch } from '../render/shared'; import { snowAt } from './water';
/**
 * Three big jumps built of snow beside Fursetheisa. The resort has a terrain park, but no source at hand says where or what is in it: place, number and size are made up for the game.
 * They stand on the measured slope along a mapped run. Sizes come from a simulation with the same physics as the skiing: rolling from the start without tucking lands on every landing slope.
 */
interface Jump { /** where it begins along the axis */ s: number; /** length and height of the kicker */ k: number; h: number; /** height and length of the table */ d: number; t: number; /** length of the landing */ l: number }
export const JUMPS: Jump[] = [{ s: 45, k: 12, h: 2.6, d: 1.9, t: 10, l: 30 }, { s: 116, k: 16, h: 3.6, d: 2.9, t: 16, l: 46 }, { s: 210, k: 19, h: 4.3, d: 3.5, t: 22, l: 60 }];
/** Start of the axis (east, north), and its direction downhill. */
const T: [number, number] = [0.91865, 0.39512], O: [number, number] = [-5917.3 - T[1] * 3, -2077.2 + T[0] * 3], END = 312, SIDE = 1.3, W0 = 3.2, W1 = 6.8, clamp = THREE.MathUtils.clamp, ss = THREE.MathUtils.smoothstep;
const local = (x: number, z: number): [number, number] => { const e = x - O[0], n = -z - O[1]; return [e * T[0] + n * T[1], e * T[1] - n * T[0]]; };
/** Saplings here are cleared for the park. */
export const inPark = (x: number, z: number) => { const [s, l] = local(x, z); return s > -4 && s < END + 8 && Math.abs(l) < 12; };
export class Park {
  group = new THREE.Group(); on = false; heading = (Math.atan2(T[0], T[1]) * 180) / Math.PI; private B: number[] = []; private C: number[] = [];
  constructor(private hf: Heightfield, private ph: Physics) {
    const raw = (s: number, l: number) => this.ground(s, l), blur = (f: (s: number) => number, s: number) => { let a = 0, w = 0; for (let k = -14; k <= 14; k++) { const g = Math.exp(-((k / 6) ** 2) / 2); a += f(s + k) * g; w += g; } return a / w; };
    for (let s = 0; s <= END + 20; s++) { this.B.push(blur((q) => raw(q, 0), s)); this.C.push(blur((q) => (raw(q, 6) - raw(q, -6)) / 12, s)); } this.build(); this.group.visible = false;
  }
  private world(s: number, l: number): [number, number] { return [O[0] + T[0] * s + T[1] * l, -(O[1] + T[1] * s - T[0] * l)]; }
  private ground(s: number, l: number) { const [x, z] = this.world(s, l); return this.hf.at(x, z); }
  private lin(a: number[], s: number) { const i = clamp(Math.floor(s), 0, a.length - 2); return a[i] + (a[i + 1] - a[i]) * (s - i); }
  /** Snow above the slope on the axis, and half the width of the flat part. */
  private prof(j: Jump, s: number): [number, number] { let u = s - j.s; if (u < 0) return [0, W0]; if (u <= j.k) return [j.h * (u / j.k) ** 2, W0]; u -= j.k; const w = W0 + 1 + (W1 - W0 - 1) * ss(u, 0, j.t); if (u < j.t) return [j.d, w]; u -= j.t; return u < j.l ? [j.d * (1 - u / j.l) ** 1.4, w] : [0, w]; }
  private find(s: number) { for (const j of JUMPS) if (s >= j.s && s < j.s + j.k + j.t + j.l) return j; return null; }
  /** Height of the built snow, or null where the slope is bare. */
  private built(s: number, l: number, j = this.find(s)): number | null { if (!j) return null; const [d, w] = this.prof(j, s), e = Math.min(d, (w + d * SIDE - Math.abs(l)) / SIDE); if (e <= 0) return null; const g = this.ground(s, l); return g + e + (this.lin(this.B, s) + this.lin(this.C, s) * l - g) * ss(e, 0, 0.6); }
  at(x: number, z: number) { if (!this.on) return null; const [s, l] = local(x, z); return s < 0 || s > END || Math.abs(l) > 14 ? null : this.built(s, l); }
  /** Over or beside the jumps: nothing to run into there. */
  over(x: number, z: number) { if (!this.on) return false; const [s, l] = local(x, z), j = this.find(s); return !!j && Math.abs(l) < 13; }
  near(x: number, z: number) { const [s, l] = local(x, z); return this.on && s > -10 && s < END + 20 && Math.abs(l) < 14; }
  /** Slope of the built snow. On a kicker it is read uphill, so the edge does not tip the skis before they have left it. */
  normal(x: number, z: number, out: THREE.Vector3) { const h = this.at(x, z); if (h === null) return null; const [s, l] = local(x, z), j = this.find(s)!, up = s <= j.s + j.k ? -0.3 : 0.3, f = (a: number, b: number) => this.built(a, b, j) ?? this.ground(a, b), a = (f(s + up, l) - h) / up, b = (f(s, l + 0.3) - f(s, l - 0.3)) / 0.6; return out.set(-(a * T[0] + b * T[1]), 1, a * T[1] - b * T[0]).normalize(); }
  start() { const [x, z] = this.world(1, 0); return new THREE.Vector3(x, this.hf.at(x, z), z); }
  /** Only while snow lies here. */
  update() { const p = this.world(160, 0), on = snowAt(p[0], this.hf.at(p[0], p[1]), p[1]) > 0.7; if (on === this.on) return; this.on = this.group.visible = on; JUMPS.forEach((j, i) => { const c = this.world(j.s + (j.k + j.t + j.l) / 2, 0); if (on) this.ph.addStatic('park' + i, c[0], c[1], () => { const [v, ix] = this.shape(j); return RAPIER.ColliderDesc.trimesh(v, ix).setFriction(1); }); else this.ph.removeStatic('park' + i); }); }
  private shape(j: Jump, uv?: number[]): [Float32Array, Uint32Array] {
    const S: [number, number][] = [], e = j.s + j.k, end = e + j.t + j.l, n0 = Math.round(j.k / 0.5), V: number[] = [], I: number[] = []; for (let i = 0; i <= n0; i++) S.push([j.s + (j.k * i) / n0, 0]); S.push([e + 0.03, 1]); for (let s = e + 0.5; s <= end; s += 0.5) S.push([s, 1]); const half = 13, nl = 52;
    S.forEach(([s], r) => { for (let c = 0; c <= nl; c++) { const l = -half + (c * 2 * half) / nl, [x, z] = this.world(s, l), s1 = Math.min(s, end - 0.001), [d, w] = this.prof(j, s1), e1 = Math.min(d, (w + d * SIDE - Math.abs(l)) / SIDE), y = (this.built(s1, l, j) ?? this.hf.at(x, z) + Math.max(e1, -0.6)) - 0.05 * (1 - ss(e1, 0, 0.15)); V.push(x, y, z); /* the sides run on into the ground, so the seam follows the real edge */ uv?.push(s - e, l); if (r && c < nl) { const a = (r - 1) * (nl + 1) + c, b = a + nl + 1; I.push(a, a + 1, b, a + 1, b + 1, b); } } }); return [new Float32Array(V), new Uint32Array(I)];
  }
  private build() {
    const post: THREE.BufferGeometry[] = [], blue: THREE.BufferGeometry[] = [], red: THREE.BufferGeometry[] = [];
    for (const j of JUMPS) {
      const uv: number[] = [], [v, ix] = this.shape(j, uv), g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(v, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(new THREE.BufferAttribute(ix, 1)); g.computeVertexNormals();
      const N = g.getAttribute('normal') as THREE.BufferAttribute, w = 53, lip = Math.round(j.k / 0.5); if (N.getY(w * (lip + 30) + 26) < 0) { for (let i = 0; i < N.count; i++) N.setXYZ(i, -N.getX(i), -N.getY(i), -N.getZ(i)); for (let i = 0; i < ix.length; i += 3) [ix[i], ix[i + 1]] = [ix[i + 1], ix[i]]; } for (let c = 0; c < w; c++) for (const [a, b] of [[lip, lip - 1], [lip + 1, lip + 2]]) N.setXYZ(a * w + c, N.getX(b * w + c), N.getY(b * w + c), N.getZ(b * w + c)); // the edge stays sharp
      const m = patch(new THREE.MeshStandardMaterial({ roughness: 0.9, side: THREE.DoubleSide }), 'paintpark', (s) => { s.uniforms.uTab = s.uniforms.uTab ?? { value: 0 }; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float aT; varying vec3 vS;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvS=vec3(uv,aT);').replace('#include <uv_pars_vertex>', '#include <uv_pars_vertex>');
        s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vS; ${NOISE}`).replace('#include <map_fragment>', `float px=max(length(fwidth(vS.xy)),1e-4), fine=1.-smoothstep(.02,.07,px); float groom=sin(vS.y*48.); vec3 c=vec3(.80,.84,.90)*(.94+.10*fbm(vS.xy*vec2(.35,1.1)))*(1.+.035*groom*fine);
          float ln=0.; for(int i=0;i<2;i++){ float a=i==0?vS.x+.12:vS.x-vS.z, w=i==0?.09:.13; ln=max(ln,smoothstep(w+px,w-px*.5,abs(a))); } float sd=abs(abs(vS.y)-2.95); ln=max(ln,smoothstep(.06+px,.05,sd)*step(-4.,vS.x)*step(vS.x,0.)); ln*=.55+.45*smoothstep(.3,.6,fbm(vS.xy*vec2(5.,5.))); c=mix(c,vec3(.10,.24,.62),ln*.72); diffuseColor.rgb=c;`)
          .replace('#include <normal_fragment_maps>', '{ float px2=length(fwidth(vS.xy)); float hh=sin(vS.y*48.)*.0035*(1.-smoothstep(.02,.07,px2))+fbm(vS.xy*vec2(1.6,2.4))*.05*(1.-smoothstep(.1,.5,px2)); vec3 q0=dFdx(-vViewPosition), q1=dFdy(-vViewPosition), r1=cross(q1,normal), r2=cross(normal,q0); float dt=dot(q0,r1); normal=normalize(abs(dt)*normal-sign(dt)*(dFdx(hh)*r1+dFdy(hh)*r2)); }'); });
      g.setAttribute('aT', new THREE.Float32BufferAttribute(new Float32Array(N.count).fill(j.t), 1)); const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; o.name = 'jump'; this.group.add(o);
      // flags on bamboo poles at the edge, half way up and at the knuckle; a board with the length of the table
      const e = j.s + j.k, pole = (s: number, l: number, h: number, L: THREE.BufferGeometry[]) => { const [x, z] = this.world(s, l), y = this.built(s, l) ?? this.hf.at(x, z); post.push(new THREE.CylinderGeometry(0.011, 0.015, h + 0.4, 8).translate(x, y + h / 2 - 0.2, z)); const f = new THREE.PlaneGeometry(0.42, 0.3, 8, 3), p = f.getAttribute('position'); for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin((p.getX(i) + 0.21) * 13) * 0.035 * (p.getX(i) + 0.21) * 2); L.push(f.translate(0.21, 0, 0).rotateY(0.9 + l).translate(x, y + h - 0.17, z)); };
      for (const q of [-1, 1]) { pole(e - 0.15, q * 3.45, 1.5, red); pole(e - j.k * 0.5, q * 3.6, 1.2, blue); pole(e + j.t, q * (W1 + 0.6), 1.3, blue); pole(e + j.t + j.l, q * (W1 + 1), 1.2, blue); }
      const c = document.createElement('canvas'); c.width = 256; c.height = 192; const x = c.getContext('2d')!; x.fillStyle = '#16181b'; x.fillRect(0, 0, 256, 192); x.fillStyle = '#e8761c'; x.fillRect(0, 0, 256, 14); x.fillStyle = '#f2f2ee'; x.font = '700 104px "Segoe UI",sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(`${j.t} m`, 128, 108); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
      const [sx, sz] = this.world(j.s - 3, 5.2), y = this.hf.at(sx, sz), b = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.9), patch(new THREE.MeshStandardMaterial({ map: t, roughness: 0.6, side: THREE.DoubleSide }), 'paintparksign')); b.position.set(sx, y + 1.65, sz); b.rotation.y = Math.atan2(-T[0], T[1]); b.castShadow = true; this.group.add(b); for (const q of [-0.5, 0.5]) post.push(new THREE.CylinderGeometry(0.03, 0.03, 2.5, 10).translate(sx + Math.cos(b.rotation.y) * q - T[0] * -0.035, y + 0.85, sz - Math.sin(b.rotation.y) * q + T[1] * -0.035));
    }
    for (const [L, col] of [[post, 0x9a8455], [blue, 0x1d4fa8], [red, 0xd8501c]] as const) { const m = new THREE.Mesh(mergeGeometries(L.map((q) => q.toNonIndexed()))!, patch(new THREE.MeshStandardMaterial({ color: col, roughness: 0.75, side: THREE.DoubleSide }), 'paintgate')); m.castShadow = true; this.group.add(m); }
  }
}
