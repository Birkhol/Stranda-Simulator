export type Preset = 'low' | 'medium' | 'high' | 'ultra' | 'photo';
export interface Quality { scale: number; msaa: number; shadow: number; cascades: number; shadowFar: number; ao: 0 | 1 | 2 | 3; reflect: number; reflectEvery: number; near: number; mid: number; lod: number; grass: number; herbs: number; sky: number; win: number }
export const PRESETS: Record<Preset, Quality> = {
  low: { scale: 0.7, msaa: 0, shadow: 1024, cascades: 2, shadowFar: 160, ao: 0, reflect: 0, reflectEvery: 1, near: 14, mid: 40, lod: 1.5, grass: 0, herbs: 0, sky: 2048, win: 400 },
  medium: { scale: 0.85, msaa: 0, shadow: 2048, cascades: 3, shadowFar: 260, ao: 1, reflect: 0.33, reflectEvery: 2, near: 22, mid: 52, lod: 1.9, grass: 14000, herbs: 12000, sky: 2048, win: 600 },
  high: { scale: 1, msaa: 4, shadow: 2048, cascades: 4, shadowFar: 420, ao: 2, reflect: 0.5, reflectEvery: 2, near: 30, mid: 66, lod: 2.3, grass: 36000, herbs: 42000, sky: 4096, win: 900 },
  ultra: { scale: 1, msaa: 4, shadow: 4096, cascades: 4, shadowFar: 600, ao: 3, reflect: 0.6, reflectEvery: 1, near: 42, mid: 90, lod: 2.8, grass: 70000, herbs: 72000, sky: 4096, win: 1300 },
  photo: { scale: 1.5, msaa: 4, shadow: 4096, cascades: 4, shadowFar: 800, ao: 3, reflect: 1, reflectEvery: 1, near: 55, mid: 120, lod: 3.4, grass: 110000, herbs: 110000, sky: 8192, win: 2500 },
};
export const settings = { preset: 'high' as Preset, fov: 70, sens: 1, headBob: 0.5, master: 0.8, ambience: 0.8, vehicle: 0.8, minimap: false, traffic: 0.7, people: 0.8, crosshair: true, dynRes: true, weather: 'fair', hour: 13, month: 8, day: 13, timeFlow: false };
const K = 'stranda.settings';
export function loadSettings() { try { Object.assign(settings, JSON.parse(localStorage.getItem(K) ?? '{}')); } catch { /* defaults */ } if (!(settings.preset in PRESETS)) settings.preset = 'high'; }
export const saveSettings = () => { try { localStorage.setItem(K, JSON.stringify(settings)); } catch { /* storage unavailable */ } };
