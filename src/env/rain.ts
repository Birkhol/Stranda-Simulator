import * as THREE from 'three';
import { U } from '../render/shared';
/** Falling rain streaks in a box that follows the camera, plus splash rings on the ground nearby. Above the snow line it falls as snow. */
export class Rain {
  mesh: THREE.Mesh; private o = { value: 0 }; private f = { value: 0 };
  constructor() {
    const n = 9000, g = new THREE.InstancedBufferGeometry(), p = new THREE.PlaneGeometry(1, 1); g.index = p.index; g.setAttribute('position', p.getAttribute('position')); const a = new Float32Array(n * 4); for (let i = 0; i < a.length; i++) a[i] = Math.random(); g.setAttribute('aO', new THREE.InstancedBufferAttribute(a, 4)); g.instanceCount = n;
    const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...U, uK: this.o, uF: this.f }, vertexShader: `attribute vec4 aO; uniform float uTime,uWind,uK,uF; varying float vY; uniform vec3 uCam; varying float vA; varying float vX; void main(){ vec3 B=vec3(26.,14.,26.); float sp=8.+aO.w*2.; vec3 v=uF>.5 ? vec3(uWind*.8,-1.1-aO.w*.5,uWind*.4) : vec3(uWind*1.4,-sp,uWind*.6); vec3 q=aO.xyz*B+v*uTime; if(uF>.5) q+=vec3(sin(uTime*1.3+aO.w*40.),0.,cos(uTime*1.1+aO.x*50.))*.25; vec3 w=uCam+mod(q-uCam+B*.5,B)-B*.5; vec3 up=-normalize(v), dir=normalize(w-cameraPosition), rt=normalize(cross(up,dir)); float d=distance(w,cameraPosition); float wd=max(.0011,d*.0006); vec3 pos=w+rt*position.x*wd+up*position.y*(.16+.1*aO.w); vA=uK*smoothstep(.5,1.6,d)*smoothstep(13.,7.,d)*(.0011/wd)*step(aO.w,uK*1.1); vX=position.y; vY=position.x; if(uF>.5){ float s=max(.024+.022*aO.y,d*.0052); pos=w+(rt*position.x+normalize(cross(dir,rt))*position.y)*s; vA=uK*smoothstep(.4,1.2,d)*smoothstep(13.,9.,d); } gl_Position=projectionMatrix*viewMatrix*vec4(pos,1.); }`,
      fragmentShader: 'uniform vec3 uAmb; uniform float uF; varying float vA; varying float vX; varying float vY; void main(){ if(uF>.5){ gl_FragColor=vec4(uAmb*1.9,vA*.95*smoothstep(.5,.2,length(vec2(vX,vY)))); return; } gl_FragColor=vec4(uAmb*1.25,vA*.42*(1.-abs(vX)*1.6)); }' });
    this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; this.mesh.renderOrder = 20; this.mesh.layers.set(1); this.mesh.visible = false;
  }
  get snowing() { return this.f.value > 0.5; }
  update(k: number) { this.f.value = U.uCam.value.y > U.uSnow.value.x ? 1 : 0; this.o.value += (k - this.o.value) * 0.05; this.mesh.visible = this.o.value > 0.02; }
}
