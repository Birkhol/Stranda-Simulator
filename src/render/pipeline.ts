import * as THREE from 'three';
import { BlendFunction, Effect, EffectComposer, EffectPass, RenderPass, SMAAEffect, SMAAPreset } from 'postprocessing';
import { N8AOPostPass } from 'n8ao';
import { Quality } from '../core/settings';
/** Exposure + neutral filmic response: linear mid-tones (so photo albedo stays true) with a soft highlight shoulder. */
class Grade extends Effect {
  constructor() { super('Grade', `uniform float uExp,uGrain,uCon,uSat; float gh(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
    void mainImage(const in vec4 i, const in vec2 uv, out vec4 o){ vec3 c=max(i.rgb,0.)*uExp; float pk=max(c.r,max(c.g,c.b)); const float s=.70; if(pk>s){ float d=1.-s; float np=1.-d*d/(pk+d-s); c*=np/pk; float g=1.-1./(.18*(pk-np)+1.); c=mix(c,vec3(np),g); }
      float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,uSat); c=max(c,0.); c=mix(c,c*c*(3.-2.*c),uCon); c+=(gh(uv*vec2(1931.,1097.)+uGrain)-.5)*.0045; o=vec4(c,1.); }`, { blendFunction: BlendFunction.SRC, uniforms: new Map<string, THREE.Uniform>([['uExp', new THREE.Uniform(1)], ['uGrain', new THREE.Uniform(0)], ['uCon', new THREE.Uniform(0.14)], ['uSat', new THREE.Uniform(1.08)]]) }); }
}
export class Pipeline {
  comp!: EffectComposer; ao: any; grade = new Grade(); constructor(private r: THREE.WebGLRenderer, private scene: THREE.Scene, private cam: THREE.PerspectiveCamera) {}
  build(q: Quality, w: number, h: number) {
    this.comp?.dispose(); this.grade = new Grade(); this.comp = new EffectComposer(this.r, { frameBufferType: THREE.HalfFloatType, multisampling: q.msaa }); this.comp.addPass(new RenderPass(this.scene, this.cam)); this.ao = null;
    if (q.ao) { const a = (this.ao = new N8AOPostPass(this.scene, this.cam, w, h) as any); a.configuration.aoRadius = 2.6; a.configuration.distanceFalloff = 0.6; a.configuration.intensity = 2.4; a.configuration.gammaCorrection = false; a.configuration.halfRes = q.ao < 3; a.configuration.color = new THREE.Color(0, 0, 0); a.setQualityMode(['', 'Performance', 'Medium', 'High'][q.ao]); this.comp.addPass(a); }
    if (!q.ao) this.comp.inputBuffer.depthTexture = new THREE.DepthTexture(w, h, THREE.FloatType);      // reversed depth only has its precision in a float buffer (the ambient occlusion pass already asks for one)
    this.comp.addPass(new EffectPass(this.cam, new SMAAEffect({ preset: q.msaa ? SMAAPreset.MEDIUM : SMAAPreset.HIGH }), this.grade)); this.comp.setSize(w, h, false);
  }
  set exposure(v: number) { this.grade.uniforms.get('uExp')!.value = v; }
  render(dt: number) { this.grade.uniforms.get('uGrain')!.value = Math.random(); this.comp.render(dt); }
}
