import * as THREE from 'three';
import { Heightfield } from '../world/heightfield'; import { U } from '../render/shared';
/** Shadow of the mountains over the whole 41 km region: marches the measured terrain towards the sun. 1 = sun visible. */
export class SunMap {
  private rt: THREE.WebGLRenderTarget; private scene = new THREE.Scene(); private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); private mat: THREE.ShaderMaterial; private last = new THREE.Vector3(9, 9, 9);
  constructor(private r: THREE.WebGLRenderer, hf: Heightfield, size = 1024) {
    this.rt = new THREE.WebGLRenderTarget(size, size, { depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    this.mat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { tFar: { value: hf.farTex }, uDir: { value: new THREE.Vector3(0, 1, 0) }, uOn: { value: 1 } }, vertexShader: 'varying vec2 vP; void main(){ vP=position.xy*20480.; gl_Position=vec4(position.xy,0.,1.); }',
      fragmentShader: `varying vec2 vP; uniform highp sampler2D tFar; uniform vec3 uDir; uniform float uOn;
        float hb(vec2 p){ p=clamp((p+20480.)*.1-.5,vec2(0.),vec2(4094.99)); ivec2 i=ivec2(p); vec2 f=p-vec2(i); return mix(mix(texelFetch(tFar,i,0).r,texelFetch(tFar,i+ivec2(1,0),0).r,f.x),mix(texelFetch(tFar,i+ivec2(0,1),0).r,texelFetch(tFar,i+ivec2(1,1),0).r,f.x),f.y); }
        void main(){ float v=1.; if(uOn>.5){ float l=max(length(uDir.xz),1e-4), k=uDir.y/l, h=max(hb(vP),0.)+6., t=60.; vec2 d=uDir.xz/l; for(int i=0;i<62;i++){ float y=h+k*t; if(y>1950.) break; v=min(v,clamp((y-hb(vP+d*t))/(t*.014+6.)+.5,0.,1.)); if(v<=0.) break; t*=1.088; } } gl_FragColor=vec4(v,v,v,1.); }` });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.mat); m.frustumCulled = false; this.scene.add(m); U.uSV.value = this.rt.texture;
  }
  update(dir: THREE.Vector3, on: boolean, force = false) {
    const k = on ? dir : new THREE.Vector3(0, 1, 0); if (!force && this.last.distanceTo(k) < 0.004) return; this.last.copy(k); this.mat.uniforms.uDir.value.copy(dir); this.mat.uniforms.uOn.value = on ? 1 : 0;
    const t = this.r.getRenderTarget(); this.r.setRenderTarget(this.rt); this.r.render(this.scene, this.cam); this.r.setRenderTarget(t);
  }
}
