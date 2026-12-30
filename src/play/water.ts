import * as THREE from 'three';
import { U } from '../render/shared'; import { Heightfield } from '../world/heightfield'; import { json } from '../core/assets';
export type Kind = 'fjord' | 'river' | 'stream' | 'lake';
/** y = height of the surface, d = depth, fx/fz = flow. */
export interface Wet { y: number; d: number; fx: number; fz: number; kind: Kind }
export interface PlayData { rivers: { name: string; p: [number, number][] }[]; lakes: { name: string; c: [number, number]; a: number; p: [number, number][] }[]; runs: { d: string; p: [number, number][] }[]; course: { start: [number, number, number, number]; end: [number, number, number, number]; gates: [number, number, number, number][]; drop: number } }
/** Snow at a point, 0 to 1: the same as snowAt() in the shaders. */
export const snowAt = (x: number, y: number, z: number) => { const s = U.uSnow.value; return s.x > 9000 ? 0 : THREE.MathUtils.smoothstep(y + Math.sin(x * 0.013 + Math.sin(z * 0.011) * 2) * 22 + Math.sin(z * 0.037 + x * 0.021) * 12, s.x - s.y, s.x + s.y); };
/** Where there is water, how deep and how fast: the fjord from the ground heights, rivers and lakes from the drawn water surface. */
export class Waters {
  data!: PlayData; private head!: Uint32Array; private ids!: Uint32Array; private P!: Float32Array; private F!: Float32Array; private x0 = 0; private z0 = 0; private w = 0; private h = 0;
  constructor(private hf: Heightfield, private mesh: THREE.Mesh) {}
  async load() { this.data = await json<PlayData>('play.json'); }
  private index() { const g = this.mesh.geometry, P = (this.P = g.getAttribute('position').array as Float32Array); this.F = g.getAttribute('aF').array as Float32Array; const n = P.length / 3; let x1 = -1e9, z1 = -1e9; this.x0 = this.z0 = 1e9; for (let i = 0; i < n; i++) { const x = P[i * 3], z = P[i * 3 + 2]; if (x < this.x0) this.x0 = x; if (x > x1) x1 = x; if (z < this.z0) this.z0 = z; if (z > z1) z1 = z; } this.w = Math.floor((x1 - this.x0) / 16) + 1; this.h = Math.floor((z1 - this.z0) / 16) + 1; const c = (this.head = new Uint32Array(this.w * this.h + 1)), cell = (i: number) => Math.floor((P[i * 3] - this.x0) / 16) + Math.floor((P[i * 3 + 2] - this.z0) / 16) * this.w; for (let i = 0; i < n; i++) c[cell(i) + 1]++; for (let i = 1; i < c.length; i++) c[i] += c[i - 1]; const at = c.slice(); this.ids = new Uint32Array(n); for (let i = 0; i < n; i++) this.ids[at[cell(i)]++] = i; }
  /** Fresh water within 1.1 m of the point. */
  private fresh(x: number, z: number) { if (!this.head) this.index(); let b = -1, d0 = 1.21; for (const cx of new Set([Math.floor((x - 1.1 - this.x0) / 16), Math.floor((x + 1.1 - this.x0) / 16)])) for (const cz of new Set([Math.floor((z - 1.1 - this.z0) / 16), Math.floor((z + 1.1 - this.z0) / 16)])) { if (cx < 0 || cz < 0 || cx >= this.w || cz >= this.h) continue; const c = cx + cz * this.w; for (let k = this.head[c]; k < this.head[c + 1]; k++) { const i = this.ids[k], d = (this.P[i * 3] - x) ** 2 + (this.P[i * 3 + 2] - z) ** 2; if (d < d0) { d0 = d; b = i; } } } return b; }
  at(x: number, z: number): Wet | null { const g = this.hf.at(x, z); if (g < -0.12) return { y: 0, d: g < -18.4 ? 75 : -g, fx: 0, fz: 0, kind: 'fjord' }; const i = this.fresh(x, z); if (i < 0) return null; const d = this.F[i * 3 + 2], fx = this.F[i * 3], fz = this.F[i * 3 + 1], y = this.P[i * 3 + 1]; if (d < 0.05 || y < g - 0.3) return null; const still = Math.hypot(fx, fz) < 1e-3; return { y, d, fx, fz, kind: still ? 'lake' : /^(Storelva|Ringstadelva|Daleelva)$/.test(this.river(x, z)) ? 'river' : 'stream' }; }
  private river(x: number, z: number) { let n = '', d0 = 60 ** 2; for (const r of this.data.rivers) for (const p of r.p) { const d = (p[0] - x) ** 2 + (p[1] + z) ** 2; if (d < d0) { d0 = d; n = r.name; } } return n; }
  /** What people call the water here. */
  name(x: number, z: number, k: Kind) { if (k === 'fjord') return 'Storfjorden'; if (k !== 'lake') return this.river(x, z) || 'A nameless stream'; let n = '', d0 = 1e9; for (const l of this.data.lakes) { const d = Math.max(Math.hypot(l.c[0] - x, l.c[1] + z) - Math.sqrt(l.a / Math.PI), 0); if (d < d0) { d0 = d; n = l.name; } } return (d0 < 60 && n) || 'Mountain tarn'; }
  /** Nearest water within reach r of a point, for the hint. */
  reach(p: THREE.Vector3, r = 14) { for (let d = 1; d <= r; d += d < 5 ? 1.5 : 3) for (let k = 0; k < 12; k++) { const a = (k / 12) * 6.283 + d, w = this.at(p.x + Math.cos(a) * d, p.z + Math.sin(a) * d); if (w && w.d > 0.25 && Math.abs(w.y - p.y) < 7) return w; } return null; }
}
