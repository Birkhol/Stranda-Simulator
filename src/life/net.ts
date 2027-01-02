import type { Road } from '../world/objects';
/** The mapped roads as a network: split wherever two of them share a point. Points are (east, north) in metres. */
export interface Edge { id: number; r: Road; a: number; b: number; p: [number, number][]; len: number; cum: number[]; w: number; rank: number }
export interface Node { x: number; n: number; e: number[] }
/** Nobody goes here: the ramp down to the ferry. */ const CLOSED = new Set([316662607]);
export class Net {
  nodes: Node[] = []; edges: Edge[] = []; private cell = new Map<string, number[]>();
  constructor(roads: Road[], use: (r: Road) => boolean, rank: (r: Road) => number) {
    const R = roads.filter((r) => use(r) && r.p.length > 1 && !CLOSED.has(r.id)), grid = new Map<string, number[]>(), at = (x: number, n: number, mk: boolean) => { const i = Math.floor(x), j = Math.floor(n); for (let a = i - 1; a <= i + 1; a++) for (let b = j - 1; b <= j + 1; b++) for (const k of grid.get(`${a}_${b}`) ?? []) if (Math.hypot(this.nodes[k].x - x, this.nodes[k].n - n) < 0.35) return k; if (!mk) return -1; this.nodes.push({ x, n, e: [] }); const k = this.nodes.length - 1, q = `${i}_${j}`; (grid.get(q) ?? grid.set(q, []).get(q)!).push(k); return k; };
    const cnt = new Map<number, number>(); for (const r of R) r.p.forEach((q, i) => { const k = at(q[0], q[1], true); cnt.set(k, (cnt.get(k) ?? 0) + (i && i < r.p.length - 1 ? 1 : 2)); });
    for (const r of R) { let s = 0; for (let i = 1; i < r.p.length; i++) { const k = at(r.p[i][0], r.p[i][1], false); if (i < r.p.length - 1 && (cnt.get(k) ?? 0) < 2) continue; const p = r.p.slice(s, i + 1).map((q) => [q[0], q[1]] as [number, number]), cum = [0]; for (let j = 1; j < p.length; j++) cum.push(cum[j - 1] + Math.hypot(p[j][0] - p[j - 1][0], p[j][1] - p[j - 1][1])); const len = cum[cum.length - 1], a = at(p[0][0], p[0][1], false); s = i; if (len < 0.5 || a === k) continue; const id = this.edges.length; this.edges.push({ id, r, a, b: k, p, len, cum, w: r.w, rank: rank(r) }); this.nodes[a].e.push(id); this.nodes[k].e.push(id); } }
    for (const e of this.edges) for (let s = 0; s <= e.len; s += 40) { const [x, n] = this.pos(e, s), k = `${Math.floor(x / 100)}_${Math.floor(n / 100)}`, l = this.cell.get(k) ?? this.cell.set(k, []).get(k)!; if (!l.includes(e.id)) l.push(e.id); }
  }
  /** Point and direction (east, north) at a distance along an edge. */
  pos(e: Edge, s: number): [number, number, number, number] { s = Math.min(Math.max(s, 0), e.len); let i = 1; while (i < e.cum.length - 1 && e.cum[i] < s) i++; const a = e.p[i - 1], b = e.p[i], l = e.cum[i] - e.cum[i - 1] || 1, t = (s - e.cum[i - 1]) / l; return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / l, (b[1] - a[1]) / l]; }
  near(x: number, n: number, r: number) { const o = new Set<number>(); for (let i = Math.floor((x - r) / 100); i <= Math.floor((x + r) / 100); i++) for (let j = Math.floor((n - r) / 100); j <= Math.floor((n + r) / 100); j++) for (const k of this.cell.get(`${i}_${j}`) ?? []) o.add(k); return [...o].map((k) => this.edges[k]); }
  /** The lane of an edge travelled from node a or b: points every 1.5 m, `off` metres right of the middle, leaving `trim` free at both ends for the turn. */
  lane(e: Edge, from: number, off: number, trim: number): [number, number][] {
    const o: [number, number][] = [], back = from !== e.a, t = Math.min(trim, e.len * 0.4), m = Math.max(1, Math.round((e.len - 2 * t) / 1.5)); for (let i = 0; i <= m; i++) { const s = t + ((e.len - 2 * t) * i) / m, u = back ? e.len - s : s, a = this.pos(e, u - 1.6), b = this.pos(e, u + 1.6), k = back ? -1 : 1, x = (b[0] - a[0]) * k, y = (b[1] - a[1]) * k, l = Math.hypot(x, y) || 1, c = this.pos(e, u); o.push([(a[0] + b[0] + 2 * c[0]) / 4 + (y / l) * off, (a[1] + b[1] + 2 * c[1]) / 4 - (x / l) * off]); } return o;
  }
}
/** Smooth turn from the end of one lane to the start of the next. */
export function turn(a: [number, number][], b: [number, number][]): [number, number][] {
  const p = a[a.length - 1], q = b[0], pa = a[a.length - 2] ?? p, qb = b[1] ?? q, u = [p[0] - pa[0], p[1] - pa[1]], v = [qb[0] - q[0], qb[1] - q[1]], lu = Math.hypot(...u) || 1, lv = Math.hypot(...v) || 1, d = Math.hypot(q[0] - p[0], q[1] - p[1]), n = Math.max(1, Math.round(d / 1.2)), k = d * 0.42, o: [number, number][] = [];
  for (let i = 1; i < n; i++) { const t = i / n, s = 1 - t, A = s * s * s, B = 3 * s * s * t, C = 3 * s * t * t, D = t * t * t; o.push([0, 1].map((j) => A * p[j] + B * (p[j] + (u[j] / lu) * k) + C * (q[j] - (v[j] / lv) * k) + D * q[j]) as [number, number]); } return o;
}
