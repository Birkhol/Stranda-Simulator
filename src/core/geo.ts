// WGS84/ETRS89 <-> UTM 32N (EPSG:25832) <-> local metres. x = east, y = NN2000 height, z = south.
export const ORIGIN_E = 393500, ORIGIN_N = 6910200, LAT0 = 62.3084, LON0 = 6.9456;
/** Half the side of the detailed square around the origin, in metres. Must equal CORE_HALF in tools/geo/config.py. */
export const CORE = 2560;
/** The detailed squares, all the same size, in order of precedence: village, Strandafjellet ski resort, the valley with the last part of Bygdavegen, and three along Dalevegen (Fv60) to its end; dal1 also has the end of Fursetvegen.
 * Centres in game coordinates (z = -north) and the height step of their maps; must equal CENTRES and HSTEPS in tools/geo/config.py. Neighbours overlap by 176 m or more. */
export const AREAS = [{ id: 'core', x: 0, z: 0, step: 0.0125 }, { id: 'fjell', x: -4944, z: 1024, step: 0.0195 }, { id: 'bygd', x: 1536, z: 4944, step: 0.0195 }, { id: 'dal1', x: -2560, z: 5968, step: 0.025 }, { id: 'dal2', x: -1904, z: 10912, step: 0.025 }, { id: 'dal3', x: -1600, z: 15856, step: 0.025 }];
/** Weight of a square's own data: 1 inside, fading to 0 over its last 80 m. */
export const areaW = (k: number, x: number, z: number) => { const t = Math.min(Math.max((CORE - 8 - Math.max(Math.abs(x - AREAS[k].x), Math.abs(z - AREAS[k].z))) / 80, 0), 1); return t * t * (3 - 2 * t); };
/** Which square's maps apply at a point: the first with full weight, else the one with the most. u and v 0..1 inside it, w how much of the detailed data to use. */
export function area(x: number, z: number) { let k = 0, w = -1; for (let i = 0; i < AREAS.length && w < 1; i++) { const q = areaW(i, x, z); if (q > w) { w = q; k = i; } } return { k, u: (x - AREAS[k].x + CORE) / (2 * CORE), v: (z - AREAS[k].z + CORE) / (2 * CORE), w }; }
/** The same in shaders: xy = map position, z = layer, w = weight. */
export const AREA_GLSL = /* glsl */`
#ifndef AREA_
#define AREA_
const vec2 AC[${AREAS.length}]=vec2[${AREAS.length}](${AREAS.map((a) => `vec2(${a.x}.,${a.z}.)`).join()});
float sqW(vec2 p){ return smoothstep(${CORE - 8}.,${CORE - 88}.,max(abs(p.x),abs(p.y))); }
vec4 area(vec2 p){ int k=0; float w=-1.; for(int i=0;i<${AREAS.length};i++){ float q=sqW(p-AC[i]); if(q>w){ w=q; k=i; } if(w>=1.) break; } return vec4((p-AC[k]+${CORE}.)/${2 * CORE}.,float(k),w); }
/* terrain normal from its two stored parts */
vec3 nrm2(vec2 q){ vec2 n=q*2.-1.; return vec3(n.x,sqrt(max(1.-dot(n,n),.0004)),n.y); }
/* 1 in the mountain square */
float onFj(vec4 a){ return a.z==1. ? 1. : 0.; }
/* how dry and straw-coloured the open mountain grass is: 0 outside the mountain square. Colour read off August panoramas at the ski centre */
float dryK(float layer,float h,float n){ return layer*smoothstep(330.,500.,h+(n-.5)*200.)*mix(.25,.95,smoothstep(.3,.7,n)); }
#endif
`;
const a = 6378137, f = 1 / 298.257222101, k0 = 0.9996, L0 = (9 * Math.PI) / 180, n = f / (2 - f);
const A = (a / (1 + n)) * (1 + n ** 2 / 4 + n ** 4 / 64);
const al = [n / 2 - (2 / 3) * n ** 2 + (5 / 16) * n ** 3, (13 / 48) * n ** 2 - (3 / 5) * n ** 3, (61 / 240) * n ** 3];
const be = [n / 2 - (2 / 3) * n ** 2 + (37 / 96) * n ** 3, n ** 2 / 48 + n ** 3 / 15, (17 / 480) * n ** 3];
const de = [2 * n - (2 / 3) * n ** 2 - 2 * n ** 3, (7 / 3) * n ** 2 - (8 / 5) * n ** 3, (56 / 15) * n ** 3];
export function geoToLocal(lat: number, lon: number) {
  const p = (lat * Math.PI) / 180, l = (lon * Math.PI) / 180 - L0, s = (2 * Math.sqrt(n)) / (1 + n);
  const t = Math.sinh(Math.atanh(Math.sin(p)) - s * Math.atanh(s * Math.sin(p)));
  const xi = Math.atan2(t, Math.cos(l)), et = Math.atanh(Math.sin(l) / Math.sqrt(1 + t * t));
  let E = et, N = xi;
  al.forEach((c, i) => { const j = 2 * (i + 1); E += c * Math.cos(j * xi) * Math.sinh(j * et); N += c * Math.sin(j * xi) * Math.cosh(j * et); });
  return { x: 500000 + k0 * A * E - ORIGIN_E, z: -(k0 * A * N - ORIGIN_N) };
}
export function localToGeo(x: number, z: number) {
  const xi = (ORIGIN_N - z) / (k0 * A), et = (x + ORIGIN_E - 500000) / (k0 * A);
  let X = xi, H = et;
  be.forEach((c, i) => { const j = 2 * (i + 1); X -= c * Math.sin(j * xi) * Math.cosh(j * et); H -= c * Math.cos(j * xi) * Math.sinh(j * et); });
  const chi = Math.asin(Math.sin(X) / Math.cosh(H)); let p = chi;
  de.forEach((c, i) => { p += c * Math.sin(2 * (i + 1) * chi); });
  return { lat: (p * 180) / Math.PI, lon: ((L0 + Math.atan2(Math.sinh(H), Math.cos(X))) * 180) / Math.PI };
}
/** Compass heading (deg, clockwise from grid north) <-> three.js yaw. */
export const headingToYaw = (h: number) => (-h * Math.PI) / 180;
export const yawToHeading = (y: number) => (((-y * 180) / Math.PI) % 360 + 360) % 360;
