import * as THREE from 'three';
import { CSM } from 'three/addons/csm/CSM.js';
import type { SunMap } from './sunmap'; import { Sky } from './sky'; import { sunDirection, strandaTime } from './sun'; import { U, setCSM, dropCSM } from '../render/shared'; import { Quality, settings } from '../core/settings';
export const WEATHER: Record<string, { label: string; cover: number; dens: number; turb: number; fog: number; wet: number; rain: number; wind: number }> = {
  clear: { label: 'Clear', cover: 0.22, dens: 0.9, turb: 1.6, fog: 0.00002, wet: 0, rain: 0, wind: 0.6 }, fair: { label: 'Partly cloudy', cover: 0.44, dens: 1, turb: 2, fog: 0.000032, wet: 0, rain: 0, wind: 0.9 },
  overcast: { label: 'Overcast', cover: 0.86, dens: 1, turb: 3, fog: 0.00002, wet: 0, rain: 0, wind: 1 }, rain: { label: 'Rain', cover: 1, dens: 1.15, turb: 4, fog: 0.00026, wet: 1, rain: 1, wind: 1.5 }, fog: { label: 'Fog', cover: 1, dens: 1, turb: 4, fog: 0.0062, wet: 0.45, rain: 0, wind: 0.3 },
};
/** Height of the snow line in the middle of each month, metres. ESTIMATED from the usual snow conditions in inner Sunnmøre, not from measurements for a given year. */
const SNOWLINE = [260, 230, 280, 400, 850, 1450, 2200, 2600, 1900, 1050, 560, 330];
export function snowLine(month: number, day: number) { const t = month - 1 + (day - 15) / 30.5, i = Math.floor(t), f = t - i, a = SNOWLINE[(i + 12) % 12], b = SNOWLINE[(i + 13) % 12]; return a + (b - a) * f; }
export class Environment {
  sky: Sky; csm!: CSM; sunMap: SunMap | null = null; sun = new THREE.Vector3(); exposure = 1; skyTex = { value: null as THREE.Texture | null }; rain = 0; year = 2025; cur = { cover: 0.44, dens: 1, turb: 2, fog: 0.00003, wet: 0, rain: 0, wind: 1 }; private key = '';
  constructor(private r: THREE.WebGLRenderer, private scene: THREE.Scene, private cam: THREE.PerspectiveCamera, q: Quality) {
    this.sky = new Sky(r, q.sky); this.skyTex.value = this.sky.hi.texture; scene.add(this.sky.dome); scene.fog = new THREE.FogExp2(0xffffff, 0.00003); this.shadows(q);
  }
  shadows(q: Quality) { if (this.csm) dropCSM(this.csm); this.csm = new CSM({ maxFar: q.shadowFar, cascades: q.cascades, mode: 'practical', parent: this.scene, shadowMapSize: q.shadow, lightDirection: new THREE.Vector3(-0.3, -1, 0.2).normalize(), camera: this.cam, lightIntensity: 1, lightNear: 1, lightFar: 2600, lightMargin: 700, shadowBias: -0.00004 } as any); const f = (this.csm as any).mainFrustum; f.zNear = 1; f.zFar = 0; this.csm.updateFrustums(); this.csm.fade = true; for (const l of this.csm.lights) { l.shadow.normalBias = 0.06; l.shadow.radius = 1.6; l.layers.enableAll(); } setCSM(this.csm); this.key = ''; /* the new lights have no colour yet: apply() must run in full */ }
  /** Recompute sun, sky, environment light and exposure. Cheap to call: only rebuilds when something changed. */
  apply(force = false) {
    const w = WEATHER[settings.weather] ?? WEATHER.fair, k = [settings.weather, settings.hour.toFixed(2), settings.day, settings.month].join(); if (k === this.key && !force) return; this.key = k; Object.assign(this.cur, w); { const m = settings.month + (settings.day - 15) / 30.5, l = snowLine(settings.month, settings.day); U.uSnow.value.set(l > 1300 ? 1e5 : l, 55 + l * 0.08, m > 10.8 || m < 4.9 ? 1 : 0); }
    sunDirection(strandaTime(this.year, settings.month, settings.day, settings.hour), this.sun); const s = this.sky; s.update({ sun: this.sun, turbidity: w.turb, cover: w.cover, density: w.dens, seed: 3.7 + settings.day * 0.37 + settings.month * 1.13 });
    const night = 1 - THREE.MathUtils.smoothstep(this.sun.y, -0.1, 0.045), moon = this.sun.y < -0.06; this.scene.environment = s.env; const dir = moon ? new THREE.Vector3(0.45, 0.6, 0.5).normalize() : this.sun; U.uSunDir.value.copy(dir); const sc = moon ? new THREE.Color(0.012, 0.016, 0.026).multiplyScalar(1 - w.cover * 0.8) : s.sunColor.clone();
    U.uSunCol.value.copy(sc); U.uAmb.value.copy(s.ambient); U.uNight.value = night; this.sunMap?.update(dir, !moon, force); U.uWet.value = w.wet; U.uRain.value = this.rain = w.rain; U.uWind.value = w.wind; this.csm.lightDirection.copy(dir).negate(); if (this.csm.lightDirection.y > -0.03) { this.csm.lightDirection.y = -0.03; this.csm.lightDirection.normalize(); }
    const mx = Math.max(sc.r, sc.g, sc.b, 1e-4); for (const l of this.csm.lights) { l.color.setRGB(sc.r / mx, sc.g / mx, sc.b / mx); l.intensity = mx; l.castShadow = mx > 0.01; }
    const f = this.scene.fog as THREE.FogExp2, thick = THREE.MathUtils.smoothstep(w.fog, 0.0004, 0.004); f.density = w.fog; f.color.copy(s.horizon).lerp(s.ambient, 0.25 + thick * 0.5); U.uHazeSun.value.copy(sc).multiplyScalar(0.035 * (1 - thick)); const du = (s.dome.material as THREE.ShaderMaterial).uniforms; du.uHaze.value.copy(f.color); du.uHazeK.value = thick * 0.97 + (w.rain ? 0.25 : 0);
    const lum = (c: THREE.Color) => c.r * 0.2126 + c.g * 0.7152 + c.b * 0.0722, e = lum(s.ambient) + (lum(sc) * Math.max(dir.y, 0.12)) / Math.PI; this.exposure = 1.2 / Math.max(Math.pow(e, 0.92) * 1.0, 0.055);
  }
  private seen: { p: THREE.Vector3; d: THREE.Vector3; n: number; k: string }[] = [];
  /** The nearest shadow map is redrawn every frame. The wider ones change little from one frame to the next, so they take turns, unless the view has moved or turned noticeably. */
  update() {
    this.csm.update(); const e = this.cam.matrixWorld.elements, x = e[12], y = e[13], z = e[14], L = this.csm.lights, far = [0, 0.8, 2, 5], every = [1, 2, 3, 4];
    L.forEach((l, i) => { const s = (this.seen[i] ??= { p: new THREE.Vector3(1e9, 0, 0), d: new THREE.Vector3(), n: 0, k: '' }), k = this.key + l.shadow.mapSize.x + l.uuid; s.n++; const go = !i || s.n >= every[Math.min(i, 3)] || k !== s.k || Math.hypot(s.p.x - x, s.p.y - y, s.p.z - z) > far[Math.min(i, 3)] || -(s.d.x * e[8] + s.d.y * e[9] + s.d.z * e[10]) < 0.9985; l.shadow.autoUpdate = false; l.shadow.needsUpdate = go; if (go) { s.p.set(x, y, z); s.d.set(-e[8], -e[9], -e[10]); s.n = 0; s.k = k; } });
  }
}
