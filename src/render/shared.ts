import * as THREE from 'three';
import { CSM } from 'three/addons/csm/CSM.js';
/** Uniforms shared by every patched material. */
export const U = {
  uTime: { value: 0 }, uWet: { value: 0 }, uNight: { value: 0 }, uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uWind: { value: 1 }, uRain: { value: 0 },
  /** Lying snow: x = height of the snow line in metres, y = half the width of the belt where it fades in, z = 1 while deciduous trees are bare. */
  uSnow: { value: new THREE.Vector3(1e5, 60, 0) },
  uSunCol: { value: new THREE.Color(1, 1, 1) }, uAmb: { value: new THREE.Color(1, 1, 1) }, uCam: { value: new THREE.Vector3() }, uHazeSun: { value: new THREE.Color(0, 0, 0) },
  /** Mountain shadow map, and the nearest lamps: slots 0-1 are the car's headlights. xyz + intensity, direction + cone cosine. */
  uSV: { value: null as THREE.Texture | null }, uLP: { value: Array.from({ length: 10 }, () => new THREE.Vector4()) }, uLD: { value: Array.from({ length: 10 }, () => new THREE.Vector4(0, -1, 0, 0.3)) }, uLN: { value: 0 },
  /** How much of the sky's light reaches the car the player is in: below 1 inside a tunnel. */
  uTun: { value: 1 },
  /** The boat being driven, so the water is left out inside it: world to boat, and width, length, stern width share, 0 none / 1 hard chine / 2 round. */
  uBoatM: { value: new THREE.Matrix4() }, uBoatD: { value: new THREE.Vector4() }, uBoatK: { value: new THREE.Vector2() },
};
/** How much snow lies at a world position, 0..1. The line wanders a little up and down the slope. */
export const SNOW = /* glsl */`
#ifndef SNOW_
#define SNOW_
uniform vec3 uSnow;
float snowAt(vec3 p){ return uSnow.x>9000. ? 0. : smoothstep(uSnow.x-uSnow.y,uSnow.x+uSnow.y,p.y+sin(p.x*.013+sin(p.z*.011)*2.)*22.+sin(p.z*.037+p.x*.021)*12.); }
#endif
`;
/** Materials that put on their snow themselves, or that should have none (glass, water, the driver's own car). */
const NOSNOW = /^(terrain|grass|herbs|river|paint|carglass|carglassP|cabglass|carpaint|carstd|plate|liftrope|water|snet)/;
/** Snow on whatever faces up: roofs, rails, chairs, branches. */
function snow(s: { vertexShader: string; fragmentShader: string }, key: string) {
  if (NOSNOW.test(key) || !s.fragmentShader.includes('#include <lights_physical_fragment>') || !s.fragmentShader.includes('#include <fog_pars_fragment>')) return; const bark = key.startsWith('barkm'), tree = !bark && /^(leaf|impostor)/.test(key);
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + SNOW).replace('#include <lights_physical_fragment>', `{ vec3 sp=vFogRay+cameraPosition; float sk=snowAt(sp); if(sk>0.){ float up=inverseTransformDirection(normal,viewMatrix).y+(fract(sin(dot(floor(sp*${tree ? '5.' : bark ? '60.' : '2.'}),vec3(12.9,78.2,37.7)))*43758.5)-.5)*${tree ? '.7' : bark ? '.25' : '.12'}; float c=sk*smoothstep(${tree ? '.05,.95' : '.35,.62'},up)*${key === 'impostor' ? '(abs(vIR.x-1.5)<.6?.8:.30)' : tree ? '.8' : '1.'}; diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.78,.82,.88),c); roughnessFactor=mix(roughnessFactor,.9,c); metalnessFactor*=1.-c; } }
#include <lights_physical_fragment>`);
}
/** Forget the processor's copy of a shape once the graphics card has it. Only for shapes that never change and that nothing reads again; `keep` names what is still read. */
export function gpuOnly(g: THREE.BufferGeometry, keep: string[] = []) { const f = function (this: any) { this.array = new this.array.constructor(0); }; if (!g.boundingSphere) g.computeBoundingSphere(); for (const k in g.attributes) if (!keep.includes(k)) { const a = g.attributes[k] as any; (a.isInterleavedBufferAttribute ? a.data : a).onUpload(f); } if (g.index && !keep.includes('index')) (g.index as any).onUpload(f); }
let csm: CSM | null = null;
const patched = new Map<THREE.Material, { key: string; fn?: Patch }>();
/** Use new shadow cascades. CSM.dispose() strips the shader changes from every material, so they are put back here. */
const CU = { CSM_cascades: { value: [] as THREE.Vector2[] }, cameraNear: { value: 1 }, shadowFar: { value: 1 } };      // shared: a shader that is kept when the cascades are renewed must see the new values
export const dropCSM = (c: CSM) => { (c as any).shaders.clear(); c.remove(); c.dispose(); for (const l of c.lights) l.dispose(); };      // dispose() would delete values that kept shaders still use
export const setCSM = (c: CSM) => { csm = c; CU.CSM_cascades.value = []; (c as any).shaders.set({ defines: { CSM_FADE: '' } }, { uniforms: CU }); (c as any)._updateUniforms(); for (const [m, e] of patched) { attach(m, e.key, e.fn); m.needsUpdate = true; } };
function attach(m: THREE.Material, key: string, fn?: Patch) {
  if (csm) csm.setupMaterial(m);
  const base = m.onBeforeCompile;
  m.onBeforeCompile = (s: any, r: any) => { base?.call(m, s, r); if (csm) Object.assign(s.uniforms, CU); Object.assign(s.uniforms, U); fn?.(s); snow(s, key); light(s); if (/^(car|cab|plate)/.test(key)) s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uTun;\n#define SUNK smoothstep(.5,.95,uTun)').replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse*=uTun; reflectedLight.indirectSpecular*=uTun;'); };
}
/** Sun visibility behind the mountains, and lamp light, for every lit material. No light objects, so nothing recompiles at dusk. */
function light(s: { vertexShader: string; fragmentShader: string }) {
  if (!s.vertexShader.includes('#include <fog_vertex>') || !s.fragmentShader.includes('#include <lights_fragment_begin>')) return;
  s.vertexShader = s.vertexShader.replace('#include <fog_pars_vertex>', '#include <fog_pars_vertex>\nuniform sampler2D uSV; varying float vSunV;').replace('#include <fog_vertex>', '#include <fog_vertex>\nvSunV=textureLod(uSV,(vFogRay.xz+cameraPosition.xz)/40960.+.5,0.).r;');
  s.fragmentShader = s.fragmentShader.replace('#include <fog_pars_fragment>', '#include <fog_pars_fragment>\nvarying float vSunV;\n#ifndef SUNK\n#define SUNK 1.\n#endif\nuniform vec4 uLP[10]; uniform vec4 uLD[10]; uniform int uLN;')
    .replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin.replace(/getDirectionalLightInfo\(.*?\);/g, '$& directLight.color*=vSunV*SUNK;') + `
#ifdef RE_Direct
if(uLN>0){ vec3 wq=vFogRay+cameraPosition; for(int i=0;i<10;i++){ if(i>=uLN) break; vec3 dl=uLP[i].xyz-wq; float d2=dot(dl,dl); if(uLP[i].w<=0.||d2>12000.) continue; vec3 ld=dl/sqrt(d2); float cn=smoothstep(uLD[i].w,mix(uLD[i].w,1.,.6),dot(-ld,uLD[i].xyz)); if(cn<=0.) continue;
  directLight.direction=normalize((viewMatrix*vec4(ld,0.)).xyz); directLight.color=(i<2 ? vec3(1.,.95,.86) : vec3(1.,.85,.66))*uLP[i].w*cn*smoothstep(12000.,4000.,d2)/max(d2,.25); directLight.visible=true;
  RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight ); } }
#endif
`);
}
export type Patch = (s: { vertexShader: string; fragmentShader: string; uniforms: Record<string, { value: any }> }) => void;
/** Register a material with cascaded shadows and an optional shader patch. */
export function patch<T extends THREE.Material>(m: T, key: string, fn?: Patch): T {
  attach(m, key, fn); patched.set(m, { key, fn }); m.addEventListener('dispose', () => patched.delete(m));
  m.customProgramCacheKey = () => key;
  return m;
}
// Wavelength dependent extinction and sun-tinted in-scatter instead of three's grey fog.
THREE.ShaderChunk.fog_pars_vertex = `#ifdef USE_FOG\n centroid varying float vFogDepth; centroid varying vec3 vFogRay;\n#endif`;
THREE.ShaderChunk.fog_vertex = `#ifdef USE_FOG\n vFogDepth = length(mvPosition.xyz); vFogRay = (vec4(mvPosition.xyz,0.)*viewMatrix).xyz;\n#endif`;
THREE.ShaderChunk.fog_pars_fragment = `#ifdef USE_FOG\n uniform vec3 fogColor; centroid varying float vFogDepth; centroid varying vec3 vFogRay; uniform float fogDensity; uniform vec3 uHazeSun; uniform vec3 uSunDir;\n#endif`;
THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
 { vec3 fr = normalize(vFogRay); float fh = clamp(1. - fr.y*1.6, .25, 1.3); vec3 fT = exp(-vFogDepth*fogDensity*fh*vec3(.74,.95,1.28)); float fs = max(dot(fr,uSunDir),0.);
   gl_FragColor.rgb = gl_FragColor.rgb*fT + (fogColor + uHazeSun*(.25*fs*fs + pow(fs,12.)))*(1.-fT); }
#endif`;
export const NOISE = /* glsl */`
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x), mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x), f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<4;i++){ s+=a*vn(p); p=p*2.03+17.1; a*=.5; } return s; }`;
