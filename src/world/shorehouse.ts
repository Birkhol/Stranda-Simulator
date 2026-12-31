import { Heightfield } from './heightfield'; import { Physics } from '../physics/physics'; import { surf } from './landmarks'; import { Kit } from './kit';
/** North-west corner (east, north), length southwards along the road and depth towards the fjord. */
const O: [number, number] = [582.7, -503.2], L = 11.6, D = 8.6;
/** Inside the house: the survey's trees and bushes there are really the house itself. */
export const inShoreHouse = (x: number, z: number) => x > O[0] - 1.2 && x < O[0] + D + 0.8 && -z < O[1] + 0.8 && -z > O[1] - L - 0.8;
/**
 * White house with a flat roof between Strandvegen and the fjord, by Hagenesvegen. OpenStreetMap does not have it.
 * MEASURED (2024 surface model, 0.5 m): place, outline, roof 13.75 m, parapet, the cut-out terrace in the south-east corner, ground around it.
 * AFTER A STREET PICTURE supplied by the player (only looked at, not used as a texture): white render, black edges, windows, doors, canopy, bins on the road side, glass railing. ESTIMATED: the sides facing north and the fjord.
 */
export class ShoreHouse extends Kit {
  constructor(hf: Heightfield, ph: Physics) { super(hf, ph, 'sh'); }
  build() {
    const rend = surf('shwhite', 0xdcdcd8, 0.85, 'diffuseColor.rgb*=.9+.14*fbm(vM*.8); gB=(fbm(vM*40.)-.5)*.08;'), black = surf('shblack', 0x1d1f20, 0.55, ''), glass = surf('shglass', 0x10161a, 0.07, ''), felt = surf('shfelt', 0x35383a, 0.95, 'diffuseColor.rgb*=.75+.4*fbm(vL.xz*.6); float r=fract(vL.x); diffuseColor.rgb*=mix(.8,1.,smoothstep(0.,.03,r));'), deck = surf('shdeck', 0x8a8780, 0.85, 'float r=fract(vL.x/.14); diffuseColor.rgb*=mix(.6,1.,smoothstep(0.,.06,r))*(.8+.3*fbm(vL.xz*vec2(7.,1.)));'), steel = surf('shsteel', 0x9aa0a2, 0.4, ''), door = surf('shdoor', 0x34383b, 0.6, ''), pane = surf('shpane', 0x9fb4b8, 0.12, '');
    const f = this.frame(O, [0, -1]), mid = 11.05, roof = 13.75, top = 14.05, TU = 8.4, TV = 4.9; // u southwards, v towards the fjord; the terrace starts at (TU, TV)
    f.box(rend, 0, L, 0, D, 4, mid, true); f.box(rend, 0, TU, 0, D, mid, roof, true); f.box(rend, TU, L, 0, TV, mid, roof, true);
    f.box(felt, 0.2, TU - 0.2, 0.2, D - 0.2, roof, roof + 0.03); f.box(felt, TU - 0.2, L - 0.2, 0.2, TV - 0.2, roof, roof + 0.03); f.box(deck, TU + 0.01, L - 0.1, TV + 0.01, D - 0.1, mid, mid + 0.04);
    // parapet with a black metal edge
    const rim = (u0: number, u1: number, v0: number, v1: number) => { f.box(rend, u0, u1, v0, v1, roof, top - 0.12); f.box(black, u0 - 0.03, u1 + 0.03, v0 - 0.03, v1 + 0.03, top - 0.12, top); };
    rim(0, L, 0, 0.2); rim(0, 0.2, 0.2, D - 0.2); rim(0, TU, D - 0.2, D); rim(L - 0.2, L, 0.2, TV - 0.2); rim(TU - 0.2, TU, TV, D - 0.2); rim(TU - 0.2, L, TV - 0.2, TV);
    /** Something flat on a wall: w = road side, e = fjord, n, s = ends, t = the wall behind the terrace. Reaches d out from it. */
    type Side = 'w' | 'e' | 'n' | 's' | 't'; const on = (s: Side, m: typeof rend, a: number, b: number, d0: number, d: number, z0: number, z1: number) => { if (s === 'w') f.box(m, a, b, -d, -d0, z0, z1); else if (s === 'e') f.box(m, a, b, D + d0, D + d, z0, z1); else if (s === 'n') f.box(m, -d, -d0, a, b, z0, z1); else { const u = s === 's' ? L : TU; f.box(m, u + d0, u + d, a, b, z0, z1); } };
    const win = (s: Side, a: number, b: number, z0: number, z1: number, n = 1) => { on(s, glass, a + 0.05, b - 0.05, 0, 0.012, z0 + 0.05, z1 - 0.05); on(s, black, a, b, 0, 0.05, z0, z0 + 0.06); on(s, black, a, b, 0, 0.05, z1 - 0.06, z1); for (let i = 0; i <= n; i++) { const u = a + ((b - a - 0.06) * i) / n; on(s, black, u, u + 0.06, 0, 0.05, z0 + 0.06, z1 - 0.06); } };
    // road side: two tall windows above, a canopy, two doors
    win('w', 2.2, 3.0, 11.75, 13.2); win('w', 6.8, 7.7, 11.75, 13.2); f.box(rend, 1.7, L, -0.85, 0, 10.83, 10.98); f.box(black, 1.67, L + 0.03, -0.9, 0, 10.98, 11.06);
    const ground = (u: number, v: number) => { const p = f.P(u, v, 0); return this.hf.at(p[0], -p[1]); };
    for (const [a, b] of [[3.0, 3.95], [8.2, 9.2]]) { const z = ground((a + b) / 2, -0.4); on('w', black, a - 0.07, b + 0.07, 0, 0.03, z - 0.3, z + 2.2); on('w', door, a, b, 0.03, 0.05, z + 0.03, z + 2.12); on('w', steel, b - 0.14, b - 0.1, 0.05, 0.11, z + 0.95, z + 1.15); f.box(felt, a - 0.15, b + 0.15, -0.9, 0, z - 0.4, z + 0.03); }
    for (let i = 0; i < 4; i++) { const u = 9.45 + i * 0.54, z = ground(u + 0.23, -0.5); f.box(black, u, u + 0.47, -0.78, -0.2, z, z + 0.95, true); f.box(door, u - 0.015, u + 0.485, -0.82, -0.17, z + 0.95, z + 1.03); }
    // ends and the fjord side
    win('s', 1.6, 2.2, 11.6, 13.2); win('t', TV + 0.5, D - 0.5, mid + 0.08, 13.25, 2); win('n', 3.4, 4.6, 11.9, 13.1, 2);
    win('e', 0.8, 4.0, 11.25, 13.2, 3); win('e', 5.0, 7.6, 11.6, 13.2, 2); win('e', 1.0, 3.6, 8.4, 10.3, 3); win('e', 5.2, 6.4, 8.8, 10.3); win('e', 8.0, 10.6, 8.4, 10.3, 2);
    // terrace: glass between steel posts
    const rail = (u0: number, v0: number, u1: number, v1: number) => { const n = 3; for (let i = 0; i <= n; i++) { const u = u0 + ((u1 - u0) * i) / n, v = v0 + ((v1 - v0) * i) / n; f.box(steel, u - 0.02, u + 0.02, v - 0.02, v + 0.02, mid, mid + 1.05); } f.box(pane, Math.min(u0, u1) - 0.006, Math.max(u0, u1) + 0.006, Math.min(v0, v1) - 0.006, Math.max(v0, v1) + 0.006, mid + 0.1, mid + 0.98, true); f.bar(steel, [u0, v0, mid + 1.05], [u1, v1, mid + 1.05], 0.045); };
    rail(L - 0.05, TV + 0.05, L - 0.05, D - 0.05); rail(TU + 0.05, D - 0.05, L - 0.05, D - 0.05); f.box(black, TU, L + 0.03, D, D + 0.03, mid - 0.15, mid + 0.03); f.box(black, L, L + 0.03, TV, D, mid - 0.15, mid + 0.03);
    f.cyl(black, 5, 4.6, roof, roof + 1.05, 0.1, 0.1, 16); f.cyl(black, 5, 4.6, roof + 1.05, roof + 1.12, 0.17, 0.15, 16);
    this.flush('shorehouse');
  }
}
