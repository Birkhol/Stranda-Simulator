import { Heightfield } from './heightfield'; import { Physics } from '../physics/physics'; import { surf } from './landmarks'; import { Kit } from './kit';
/** North-west corner (east, north), length southwards along the road and depth towards the fjord. */
const O: [number, number] = [582.7, -503.2], L = 11.6, D = 8.6;
/** Inside the house: the survey's trees and bushes there are really the house itself. */
export const inShoreHouse = (x: number, z: number) => x > O[0] - 1.2 && x < O[0] + D + 2.4 && -z < O[1] + 0.8 && -z > O[1] - L - 0.8;
/**
 * House with a flat roof between Strandvegen and the fjord, by Hagenesvegen. OpenStreetMap does not have it.
 * MEASURED (2024 surface model, 0.5 m): place, outline, roof 13.75 m, parapet, terrace in the south-east corner, ground around it.
 * AFTER PICTURES (a street picture and the rental listing the player pointed to; only looked at, not used as textures): grey render, black edges, windows, porch, bins, blank north wall, wire railing, open space under the terrace, deck with rope fence and steps. ESTIMATED: all sizes of these, the width of the deck, the northern bedroom window towards the fjord.
 */
export class ShoreHouse extends Kit {
  constructor(hf: Heightfield, ph: Physics) { super(hf, ph, 'sh'); }
  build() {
    const rend = surf('shgrey', 0xbfc0bb, 0.85, 'diffuseColor.rgb*=.9+.14*fbm(vM*.8); gB=(fbm(vM*40.)-.5)*.08;'), black = surf('shblack', 0x1d1f20, 0.55, ''), glass = surf('shglass', 0x10161a, 0.07, ''), felt = surf('shfelt', 0x35383a, 0.95, 'diffuseColor.rgb*=.75+.4*fbm(vL.xz*.6); float r=fract(vL.x); diffuseColor.rgb*=mix(.8,1.,smoothstep(0.,.03,r));'), deck = surf('shdeck', 0x8a8780, 0.85, 'float r=fract(vL.x/.14); diffuseColor.rgb*=mix(.6,1.,smoothstep(0.,.06,r))*(.8+.3*fbm(vL.xz*vec2(7.,1.)));'), wood = surf('shwood', 0xa9854f, 0.8, 'diffuseColor.rgb*=.8+.3*fbm(vM*vec2(9.,1.5));'), rope = surf('shrope', 0xdedbd0, 0.9, ''), porch = surf('shporch', 0xdcdcd8, 0.8, 'diffuseColor.rgb*=.92+.12*fbm(vM);'), steel = surf('shsteel', 0x9aa0a2, 0.4, ''), door = surf('shdoor', 0x34383b, 0.6, '');
    const f = this.frame(O, [0, -1]), mid = 11.05, roof = 13.75, top = 14.05, TU = 8.4, TV = 4.9; // u southwards, v towards the fjord; the terrace starts at (TU, TV)
    f.box(rend, 0, TU, 0, D, 4, mid, true); f.box(rend, TU, L, 0, TV, 4, mid, true); f.box(rend, TU, L, TV, D, mid - 0.25, mid, true); f.box(wood, TU, L - 0.05, TV, D - 0.05, mid - 0.27, mid - 0.25); f.box(rend, 0, TU, 0, D, mid, roof, true); f.box(rend, TU, L, 0, TV, mid, roof, true);
    f.box(felt, 0.2, TU - 0.2, 0.2, D - 0.2, roof, roof + 0.03); f.box(felt, TU - 0.2, L - 0.2, 0.2, TV - 0.2, roof, roof + 0.03); f.box(deck, TU + 0.01, L - 0.1, TV + 0.01, D - 0.1, mid, mid + 0.04);
    // parapet with a black metal edge
    const rim = (u0: number, u1: number, v0: number, v1: number) => { f.box(rend, u0, u1, v0, v1, roof, top - 0.12); f.box(black, u0 - 0.03, u1 + 0.03, v0 - 0.03, v1 + 0.03, top - 0.12, top); };
    rim(0, L, 0, 0.2); rim(0, 0.2, 0.2, D - 0.2); rim(0, TU, D - 0.2, D); rim(L - 0.2, L, 0.2, TV - 0.2); rim(TU - 0.2, TU, TV, D - 0.2); rim(TU - 0.2, L, TV - 0.2, TV);
    /** Something flat on a wall: w = road side, e = fjord, n, s = ends, t = the wall behind the terrace. Reaches d out from it. */
    type Side = 'w' | 'e' | 'n' | 's' | 't'; const on = (s: Side, m: typeof rend, a: number, b: number, d0: number, d: number, z0: number, z1: number) => { if (s === 'w') f.box(m, a, b, -d, -d0, z0, z1); else if (s === 'e') f.box(m, a, b, D + d0, D + d, z0, z1); else if (s === 'n') f.box(m, -d, -d0, a, b, z0, z1); else { const u = s === 's' ? L : TU; f.box(m, u + d0, u + d, a, b, z0, z1); } };
    const win = (s: Side, a: number, b: number, z0: number, z1: number, n = 1) => { on(s, glass, a + 0.05, b - 0.05, 0, 0.012, z0 + 0.05, z1 - 0.05); on(s, black, a, b, 0, 0.05, z0, z0 + 0.06); on(s, black, a, b, 0, 0.05, z1 - 0.06, z1); for (let i = 0; i <= n; i++) { const u = a + ((b - a - 0.06) * i) / n; on(s, black, u, u + 0.06, 0, 0.05, z0 + 0.06, z1 - 0.06); } };
    // road side: two tall windows above, a canopy, two doors
    win('w', 2.2, 3.0, 11.75, 13.2); win('w', 6.8, 7.7, 11.75, 13.2); win('w', 0.7, 1.3, 9.4, 10.0); f.box(porch, 1.9, L, -1, 0, 10.72, 10.98); f.box(black, 1.87, L + 0.03, -1.05, 0, 10.98, 11.06); f.box(porch, 1.9, 2.05, -1, 0, 7.8, 10.72, true);
    const ground = (u: number, v: number) => { const p = f.P(u, v, 0); return this.hf.at(p[0], -p[1]); };
    for (const [a, b] of [[3.0, 3.95], [8.2, 9.2]]) { const z = ground((a + b) / 2, -0.4); on('w', black, a - 0.07, b + 0.07, 0, 0.03, z - 0.3, z + 2.2); on('w', door, a, b, 0.03, 0.05, z + 0.03, z + 2.12); on('w', steel, b - 0.14, b - 0.1, 0.05, 0.11, z + 0.95, z + 1.15); f.box(felt, a - 0.15, b + 0.15, -0.9, 0, z - 0.4, z + 0.03); }
    for (let i = 0; i < 4; i++) { const u = 9.45 + i * 0.54, z = ground(u + 0.23, -0.5); f.box(black, u, u + 0.47, -0.78, -0.2, z, z + 0.95, true); f.box(door, u - 0.015, u + 0.485, -0.82, -0.17, z + 0.95, z + 1.03); }
    // south end, terrace door, and the fjord side: lounge above, living room with a sliding door below; the north wall is blank
    const DK = 8.25; win('s', 3.0, 3.8, 11.6, 13.2); win('t', TV + 0.4, D - 0.4, mid + 0.08, 13.25, 2); win('e', 5.5, 7.9, 11.4, 13.3); win('e', 1.1, 2.9, 11.6, 13.2, 2);
    win('e', 1.2, 2.1, DK + 0.75, DK + 2.2); win('e', 1.2, 2.1, DK + 0.05, DK + 0.75); win('e', 2.1, 3.9, DK + 0.05, DK + 2.2); win('e', 5.0, 7.3, DK + 0.05, DK + 2.2, 2);
    f.box(wood, TU, TU + 0.55, TV, D, roof - 0.2, roof - 0.02); f.box(black, TU, TU + 0.58, TV, D + 0.03, roof - 0.02, roof + 0.06);
    // terrace: steel posts with wires on a black edge; it rests on a steel column
    const W = (a: [number, number], b: [number, number]) => { f.rail(steel, [...a, mid + 0.12], [...b, mid + 0.12], 0.95, 8, 1.3, 0.014); f.bar(steel, [...a, mid + 1.07], [...b, mid + 1.07], 0.045); };
    f.box(black, L - 0.14, L + 0.03, TV, D + 0.03, mid - 0.05, mid + 0.14); f.box(black, TU, L - 0.14, D - 0.14, D + 0.03, mid - 0.05, mid + 0.14); W([L - 0.06, TV + 0.05], [L - 0.06, D - 0.06]); W([TU + 0.05, D - 0.06], [L - 0.06, D - 0.06]); f.cyl(steel, L - 0.35, D - 0.35, DK, mid - 0.27, 0.06, 0.06, 16, true); f.cyl(steel, L - 0.35, D - 0.35, DK, DK + 0.03, 0.17, 0.17, 20);
    // timber deck along the fjord and under the terrace, wooden posts with rope, steps down to the rocks
    const E = D + 1.9, U0 = 0.6, S0 = 7.4, S1 = 8.6; f.box(deck, U0, L, D, E, DK - 0.14, DK, true); f.box(deck, TU, L, TV, D, DK - 0.14, DK, true);
    const post = (u: number, v: number) => f.box(wood, u - 0.045, u + 0.045, v - 0.045, v + 0.045, Math.min(ground(u, v), DK - 0.2) - 0.2, DK + 1.02);
    const ropes = (a: [number, number], b: [number, number], n: number) => { for (let i = 0; i <= n; i++) post(a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n); for (let i = 0; i < n; i++) for (const h of [0.5, 0.95]) for (let k = 0; k < 6; k++) { const q = (t: number): [number, number, number] => { const c = (i + t) / n; return [a[0] + (b[0] - a[0]) * c, a[1] + (b[1] - a[1]) * c, DK + h - 0.24 * t * (1 - t)]; }; f.bar(rope, q(k / 6), q((k + 1) / 6), 0.022); } const o: [number, number, number][] = []; for (const [u, v] of [a, b]) for (const w of [-0.03, 0.03]) for (const h of [0, 1]) { const p = f.P(u + (a[0] === b[0] ? w : 0), v + (a[0] === b[0] ? 0 : w), DK + h); o.push(p); } this.solid(o); };
    ropes([U0 + 0.05, E - 0.05], [S0, E - 0.05], 4); ropes([S1, E - 0.05], [L - 0.05, E - 0.05], 2); ropes([U0 + 0.05, D + 0.05], [U0 + 0.05, E - 0.05], 1); ropes([L - 0.05, D + 0.05], [L - 0.05, E - 0.05], 1);
    for (let i = 1; i < 14; i++) { const v = E + (i - 1) * 0.29, z = DK - i * 0.19; if (z < ground((S0 + S1) / 2, v) + 0.02) break; f.box(deck, S0 + 0.06, S1 - 0.06, v, v + 0.27, z - 0.05, z, true); for (const u of [S0 + 0.1, S1 - 0.16]) f.box(wood, u, u + 0.06, v, v + 0.29, z - 0.24, z - 0.05); }
    f.cyl(black, 4.4, 7.7, roof, roof + 1.05, 0.1, 0.1, 16); f.cyl(black, 4.4, 7.7, roof + 1.05, roof + 1.12, 0.17, 0.15, 16);
    this.flush('shorehouse');
  }
}
