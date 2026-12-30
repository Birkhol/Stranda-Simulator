import * as THREE from 'three';
import { pixels, BASE, track, json } from '../core/assets'; import { areaW, AREA_GLSL, AREAS, CORE } from '../core/geo';
/** Measured elevation: 1 m grid for the detailed squares, 10 m grid for 41 km of surroundings. */
export interface Deck { ex: [number, number]; est: boolean; a: [number, number]; d: [number, number]; n: [number, number]; L: number; w: number; z: number[]; hw: string; name?: string; c: number }
/** Road tunnel, see tools/geo/build_tunnels.py: centre line p = [x, n, height of the road], arch of half width a and height b outside, t thick; rim = how far the opening's foot and crown lie along the line; open = passable to the other end. */
export interface Tunnel { name: string; L: number; a: number; b: number; t: number; rim: [number, number]; open: boolean; p: [number, number, number][] }
export class Heightfield {
  decks: Deck[] = []; tunnels: Tunnel[] = [];
  /** Point on a tunnel's road centre line at s metres, continued straight beyond the ends; (tx, tz) points inwards along it. */
  tunnelPoint(t: Tunnel, s: number) { const P = t.p, n = P.length; let i = Math.min(Math.max(Math.floor(s / 5), 0), n - 2), f = (s - i * 5) / (i === n - 2 ? t.L - i * 5 || 1 : 5); const a = P[i], b = P[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return { x: a[0] + (b[0] - a[0]) * f, z: -(a[1] + (b[1] - a[1]) * f), y: a[2] + (b[2] - a[2]) * Math.min(Math.max(f, 0), 1), tx: (b[0] - a[0]) / l, tz: -(b[1] - a[1]) / l }; }
  /** Where a map point lies in a tunnel: s along it, v to the side, y height of the road there. */
  tunnelAt(t: Tunnel, x: number, z: number) { let b: { s: number; v: number; y: number } | null = null, bd = 14; const P = t.p; for (let i = 0; i < P.length - 1; i++) { const p = P[i], q = P[i + 1], dx = q[0] - p[0], dz = -(q[1] - p[1]), l = Math.hypot(dx, dz) || 1, X = x - p[0], Z = z + p[1]; let u = (X * dx + Z * dz) / l; if (Math.abs(X) > 40 || Math.abs(Z) > 40) continue; const lo = i ? 0 : -14, hi = i === P.length - 2 ? l + 14 : l; if (u < lo - 0.5 || u > hi + 0.5) continue; const v = (-X * dz + Z * dx) / l; if (Math.abs(v) < bd) { bd = Math.abs(v); b = { s: i * 5 + u, v, y: p[2] + (q[2] - p[2]) * Math.min(Math.max(u / l, 0), 1) }; } } return b; }
  /** Openings: position, inward direction, height of the road, inner half width and height. */
  portals() { return this.tunnels.flatMap((t) => (t.open ? [0, t.L] : [0]).map((s) => { const q = this.tunnelPoint(t, s), k = s ? -1 : 1; return { x: q.x, z: q.z, y: q.y, tx: q.tx * k, tz: q.tz * k, a: t.a - t.t, b: t.b - t.t }; })); }
  /** The surveyed ground closes the openings with a steep face: is this point of it one that must be left out? The same test as in the terrain shader. */
  hole(x: number, y: number, z: number) { for (const p of this.portals()) { const X = x - p.x, Z = z - p.z, s = X * p.tx + Z * p.tz, v = -X * p.tz + Z * p.tx, h = y - p.y; if (s > -14 && s < 12 && h > 0.35 && (v / p.a) ** 2 + (h / p.b) ** 2 < 1) return true; } return false; }
  /** Between the foot of a portal and the inside of the tunnel, where src/world/tunnels.ts draws floor, lines and walls itself. */
  mouth(x: number, z: number) { return z > 13000 && this.tunnels.some((t) => { const q = this.tunnelAt(t, x, z); return !!q && Math.abs(q.v) < t.a && q.s > -9.5 && (!t.open || q.s < t.L + 9.5); }); }
  /** On the road in a tunnel, under the hill. */
  inTunnel(x: number, y: number, z: number) { return z > 13000 && this.tunnels.some((t) => { const q = this.tunnelAt(t, x, z); return !!q && q.s > -9 && q.s < t.L + 9 && Math.abs(q.v) < t.a && y > q.y - 1.5 && y < q.y + t.b; }); }
  /** Heights of the detailed squares, one after the other, 1 m apart, in steps of AREAS[k].step above -20 m. */
  core!: Uint16Array; far!: Float32Array; coreTex!: THREE.DataArrayTexture; farTex!: THREE.DataTexture;
  static CH = CORE; static FH = 20480;
  async load(gl: WebGL2RenderingContext) {
    const n = 2 * CORE, q = n * n, get = async (f: string) => (await track(f, pixels(BASE + f, gl))).d;
    this.decks = await json<Deck[]>('bridges.json'); this.tunnels = await json<Tunnel[]>('tunnels.json'); this.core = new Uint16Array(AREAS.length * q); this.far = new Float32Array(4096 * 4096);
    let next = 0; const run = async () => { while (next < AREAS.length) { const k = next++, d = await get(`height_${AREAS[k].id}.webp`), a = this.core.subarray(k * q, (k + 1) * q); for (let i = 0, j = 0; i < q; i++, j += 4) a[i] = d[j] * 256 + d[j + 1]; } }; await Promise.all([run(), run(), run()]);      // three at a time: unpacked they take 105 MB each
    { const d = await get('height_far.webp'); for (let i = 0, j = 0; i < this.far.length; i++, j += 4) this.far[i] = (d[j] * 256 + d[j + 1]) * 0.03125 - 20; }
    const mk = <T extends THREE.Texture>(t: T, f: THREE.PixelFormat, y: THREE.TextureDataType) => { t.format = f; t.type = y; t.minFilter = t.magFilter = THREE.NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; return t; };
    this.coreTex = mk(new THREE.DataArrayTexture(this.core as any, n, n, AREAS.length), THREE.RedIntegerFormat, THREE.UnsignedShortType); this.coreTex.internalFormat = 'R16UI'; this.coreTex.unpackAlignment = 1; this.farTex = mk(new THREE.DataTexture(this.far as any, 4096, 4096), THREE.RedFormat, THREE.FloatType);
  }
  /** Height in square k at metres from its corner. */
  private sq(k: number, x: number, z: number) { const n = 2 * CORE; return this.bil(this.core, n, x - AREAS[k].x + CORE - 0.5, z - AREAS[k].z + CORE - 0.5, k * n * n) * AREAS[k].step - 20; }
  private bil(a: Float32Array | Uint16Array, N: number, u: number, v: number, o = 0) {
    u = Math.min(Math.max(u, 0), N - 1.001); v = Math.min(Math.max(v, 0), N - 1.001); const j = u | 0, i = v | 0, f = u - j, g = v - i, k = o + i * N + j;
    return (a[k] * (1 - f) + a[k + 1] * f) * (1 - g) + (a[k + N] * (1 - f) + a[k + N + 1] * f) * g;
  }
  /** The squares in order of precedence; where one fades out the next takes over, last the 10 m grid. */
  at(x: number, z: number) {
    let h = 0, l = 1; for (let k = 0; k < AREAS.length; k++) { const w = areaW(k, x, z); if (w > 0) { h += l * w * this.sq(k, x, z); l *= 1 - w; if (w === 1) return h; } }
    return h + l * this.bil(this.far, 4096, (x + 20480) / 10 - 0.5, (z + 20480) / 10 - 0.5);
  }
  /** Walkable height: terrain, or the bridge deck above it. */
  top(x: number, z: number) { let h = this.at(x, z); for (const b of this.decks) { const e = x - b.a[0], n = -z - b.a[1], u = e * b.d[0] + n * b.d[1], v = e * b.n[0] + n * b.n[1]; if (u < 0 || u > b.L || Math.abs(v) > b.w / 2) continue; const t = (u / b.L) * (b.z.length - 1), i = Math.min(Math.floor(t), b.z.length - 2); h = Math.max(h, b.z[i] + (b.z[i + 1] - b.z[i]) * (t - i)); } return h; }
  normal(x: number, z: number, out = new THREE.Vector3(), e = 1) { return out.set(this.at(x - e, z) - this.at(x + e, z), 2 * e, this.at(x, z - e) - this.at(x, z + e)).normalize(); }
}
export const HEIGHT_GLSL = /* glsl */`${AREA_GLSL}
uniform highp sampler2D tFar; uniform highp usampler2DArray tCore;
const float HS[${AREAS.length}]=float[${AREAS.length}](${AREAS.map((a) => a.step).join()});
float hb(highp sampler2D t, vec2 p){ p=clamp(p,vec2(0.),vec2(textureSize(t,0))-1.01); ivec2 i=ivec2(p); vec2 f=p-vec2(i);
  return mix(mix(texelFetch(t,i,0).r,texelFetch(t,i+ivec2(1,0),0).r,f.x),mix(texelFetch(t,i+ivec2(0,1),0).r,texelFetch(t,i+ivec2(1,1),0).r,f.x),f.y); }
float hc(int k, vec2 p){ p=clamp(p-AC[k]+${CORE - 0.5},vec2(0.),vec2(${2 * CORE - 1.01})); ivec2 i=ivec2(p); vec2 f=p-vec2(i);
  return mix(mix(float(texelFetch(tCore,ivec3(i,k),0).r),float(texelFetch(tCore,ivec3(i+ivec2(1,0),k),0).r),f.x),mix(float(texelFetch(tCore,ivec3(i+ivec2(0,1),k),0).r),float(texelFetch(tCore,ivec3(i+ivec2(1,1),k),0).r),f.x),f.y)*HS[k]-20.; }
float height(vec2 p){ float h=0., l=1.; for(int k=0;k<${AREAS.length};k++){ float w=sqW(p-AC[k]); if(w>0.){ h+=l*w*hc(k,p); l*=1.-w; if(w>=1.) return h; } } return h+l*hb(tFar,(p+20480.)*.1-.5); }`;
