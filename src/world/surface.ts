import { pixels, BASE, track } from '../core/assets'; import { area, AREAS } from '../core/geo';
export type Ground = 'asphalt' | 'gravel' | 'grass' | 'forest' | 'rock' | 'wood' | 'water';
/** Which material is underfoot, read from the same maps that shade the terrain. */
export class Surface {
  /** One byte per point: 1 asphalt, 2 gravel, and from the land cover map 1 rock, 2 forest. */
  private s: Uint8Array[] = []; private l: Uint8Array[] = []; private n = 0; private m = 0;
  async load(gl: WebGL2RenderingContext) {
    const pk = async (f: string, c: (r: number, g: number, b: number) => number) => { const { d, w } = await track('surfaces', pixels(`${BASE}${f}.webp`, gl)), o = new Uint8Array(w * w); for (let i = 0, j = 0; i < o.length; i++, j += 4) o[i] = c(d[j], d[j + 1], d[j + 2]); return { o, w }; };
    let next = 0; const run = async () => { while (next < AREAS.length) { const k = next++, a = AREAS[k].id, s = await pk(a + '_sdf', (r, g, b) => (r > 127 || b > 127 ? 1 : g > 127 ? 2 : 0)), l = await pk(a + '_land', (r, _, b) => (b > 127 ? 1 : r > 110 ? 2 : 0)); this.s[k] = s.o; this.n = s.w; this.l[k] = l.o; this.m = l.w; } }; await Promise.all([run(), run()]);
  }
  /** Set by the game: is this point on the road inside a tunnel? */
  under: ((x: number, y: number, z: number) => boolean) | null = null;
  at(x: number, z: number, y = 1e9): Ground { if (z > 13000 && this.under?.(x, y, z)) return 'asphalt'; const q = area(x, z), px = (a: Uint8Array, n: number) => { const u = Math.floor(q.u * n), v = Math.floor(q.v * n); return u < 0 || v < 0 || u >= n || v >= n ? 0 : a[v * n + u]; }, s = px(this.s[q.k], this.n); if (s) return s === 1 ? 'asphalt' : 'gravel'; const l = px(this.l[q.k], this.m); return l === 1 ? 'rock' : l === 2 ? 'forest' : 'grass'; }
}
