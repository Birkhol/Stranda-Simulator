import * as THREE from 'three';
import { LAT0, LON0 } from '../core/geo';
/** NOAA solar position. Returns unit vector in the UTM grid frame (x east, y up, z south). */
export function sunDirection(date: Date, out = new THREE.Vector3(), lat = LAT0, lon = LON0) {
  const r = Math.PI / 180, jd = date.getTime() / 86400000 + 2440587.5, T = (jd - 2451545) / 36525, L = (280.46646 + T * (36000.76983 + 0.0003032 * T)) % 360, M = (357.52911 + T * (35999.05029 - 0.0001537 * T)) * r, e = 0.016708634 - T * 0.000042037;
  const C = Math.sin(M) * (1.914602 - T * 0.004817) + Math.sin(2 * M) * 0.019993 + Math.sin(3 * M) * 0.000289, lam = (L + C - 0.00569 - 0.00478 * Math.sin((125.04 - 1934.136 * T) * r)) * r, ob = (23.4392911 - 0.0130042 * T + 0.00256 * Math.cos((125.04 - 1934.136 * T) * r)) * r;
  const dec = Math.asin(Math.sin(ob) * Math.sin(lam)), y = Math.tan(ob / 2) ** 2, L0 = L * r, eot = 4 / r * (y * Math.sin(2 * L0) - 2 * e * Math.sin(M) + 4 * e * y * Math.sin(M) * Math.cos(2 * L0) - 0.5 * y * y * Math.sin(4 * L0) - 1.25 * e * e * Math.sin(2 * M));
  const min = date.getUTCHours() * 60 + date.getUTCMinutes() + date.getUTCSeconds() / 60, ha = (((min + eot + 4 * lon) / 4 - 180 + 540) % 360 - 180) * r, la = lat * r;
  const el = Math.asin(Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(ha)), az = Math.atan2(-Math.cos(dec) * Math.sin(ha), Math.sin(dec) * Math.cos(la) - Math.cos(dec) * Math.sin(la) * Math.cos(ha));
  const g = az + 1.82 * r, ref = el > -0.02 ? (1.02 / Math.tan((el / r + 10.3 / (el / r + 5.11)) * r)) / 60 * r : 0, h = el + ref;       // grid convergence, refraction
  return out.set(Math.sin(g) * Math.cos(h), Math.sin(h), -Math.cos(g) * Math.cos(h));
}
/** Local civil time in Stranda (CET/CEST) to UTC date. */
export function strandaTime(y: number, m: number, d: number, hours: number) {
  const last = (mo: number) => { const t = new Date(Date.UTC(y, mo, 31, 1)); while (t.getUTCMonth() !== mo) t.setUTCDate(t.getUTCDate() - 1); t.setUTCDate(t.getUTCDate() - t.getUTCDay()); return t.getTime(); };
  const t = Date.UTC(y, m - 1, d, 0, 0) + hours * 3600000 - 3600000, dst = t >= last(2) && t < last(9); return new Date(t - (dst ? 3600000 : 0));
}
