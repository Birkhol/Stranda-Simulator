import * as THREE from 'three';
import { Heightfield, HEIGHT_GLSL } from './heightfield';
import { NOISE, U } from '../render/shared'; import { OUTLINE_GLSL } from '../vehicle/boatModel';
/** Storfjorden: wind-driven spectrum of ripples, Fresnel, planar reflection of the real mountains, depth absorption. */
export class Water {
  mesh: THREE.Mesh; rt: THREE.WebGLRenderTarget; cam = new THREE.PerspectiveCamera(); mat: THREE.ShaderMaterial; enabled = true; scale = 0.5; every = 1; private f = 0; private tm = new THREE.Matrix4();
  constructor(hf: Heightfield, sky: { value: THREE.Texture | null }) {
    this.rt = new THREE.WebGLRenderTarget(960, 540, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, depthTexture: new THREE.DepthTexture(960, 540, THREE.FloatType) }); this.cam.layers.set(0); this.cam.layers.enable(2);
    this.mat = new THREE.ShaderMaterial({ transparent: true, fog: true, uniforms: { ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog), tCore: { value: hf.coreTex }, tFar: { value: hf.farTex }, tRef: { value: this.rt.texture }, tSky: sky, uTM: { value: this.tm }, uHasRef: { value: 1 }, ...U },
      vertexShader: `centroid varying vec3 vW; centroid varying vec4 vR; uniform mat4 uTM; #include <fog_pars_vertex>\nvoid main(){ vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; vR=uTM*w; vec4 mvPosition=viewMatrix*w; gl_Position=projectionMatrix*mvPosition; #include <fog_vertex>\n }`.replace(/; #include/g, ';\n#include').replace(/\n }/, '\n}'),
      fragmentShader: `centroid varying vec3 vW; centroid varying vec4 vR; uniform sampler2D tRef,tSky; uniform float uTime,uWind,uHasRef,uRain; uniform sampler2D uSV; uniform vec3 uSunCol,uAmb; ${NOISE} ${HEIGHT_GLSL} ${OUTLINE_GLSL} uniform mat4 uBoatM; uniform vec4 uBoatD; uniform vec2 uBoatK;
        #include <fog_pars_fragment>
        vec2 wave(vec2 p, vec2 d, float k, float a, float s){ float x=dot(p,d)*k+uTime*s; return d*cos(x)*a; }
        vec2 rip(vec2 p, float sc, vec2 v){ p=p*sc+v*uTime; const float e=.35; float a=vn(p); return vec2(vn(p+vec2(e,0.))-a, vn(p+vec2(0.,e))-a)/e; }
        void main(){ if(uBoatD.w>.5){ vec3 q=(uBoatM*vec4(vW,1.)).xyz; float t=.5-q.z/uBoatD.y; if(t>.012&&t<.97&&abs(q.x)<uBoatD.x*.5*boatOut(t,uBoatD.z,uBoatD.w-1.)*mix(.93,.7,smoothstep(.55,.95,t))&&q.y>.1-uBoatK.x+(uBoatK.y*.86+uBoatK.x)*pow(max((t-.58)/.42,0.),uBoatD.w>1.5 ? 3.2 : 2.4)&&q.y<1.) discard; }
          float sv=textureLod(uSV,vW.xz/40960.+.5,0.).r; vec3 V=cameraPosition-vW; float D=length(V); V/=D; vec2 p=vW.xz; float gust=.45+.9*smoothstep(.3,.75,fbm(p*.0045+uTime*.006)); float w=uWind*gust;
          vec2 g=wave(p,vec2(.8,.6),.32,.018,1.75)+wave(p,vec2(.55,.835),.57,.02,2.35)+wave(p,vec2(.96,.28),.9,.018,3.); g+=rip(p,.55,vec2(.35,.28))*.085; g+=rip(p,1.6,vec2(-.5,.62))*.075*smoothstep(600.,30.,D); g+=rip(p,4.7,vec2(1.1,.7))*.06*smoothstep(120.,8.,D); g*=w; g+=rip(p,9.,vec2(3.,-2.))*.10*uRain*smoothstep(60.,4.,D);
          vec3 N=normalize(vec3(-g.x,1.,-g.y)); float far=smoothstep(80.,2500.,D); float nv=max(dot(N,V),0.); float s2=.0025+.011*w; nv=max(nv,mix(.0,.09,far)); float F=.02+.98*pow(1.-nv,5.); F*=mix(1.,.72,far*w*.6);
          vec3 R=reflect(-V,N); R.y=abs(R.y); vec2 uv=vec2(atan(R.z,R.x)/6.2831853+.5,asin(clamp(R.y,0.,1.))/1.5707963); vec3 sky=textureLod(tSky,vec2(uv.x,max(uv.y,.006)),0.).rgb; vec3 ref=sky;
          if(uHasRef>.5){ vec2 q=vR.xy/vR.w; vec2 off=g*mix(.9,2.2,smoothstep(3.,60.,D))*vec2(.22,.5); float lod=mix(1.,3.2,smoothstep(5.,600.,D))*min(w+.3,1.); vec4 r=textureLod(tRef,q+off*vec2(1.,-1.)*.4,lod)*.4+textureLod(tRef,q+vec2(0.,abs(off.y)*.8+.002),lod+.6)*.35+textureLod(tRef,q-vec2(0.,abs(off.y)*.4),lod+.6)*.25; ref=sky*(1.-clamp(r.a,0.,1.))+r.rgb; }
          float dep=max(-height(p),0.); dep=mix(14.,dep,area(p).w); vec3 L=uAmb*.75+uSunCol*sv*.22*max(uSunDir.y,0.); vec3 body=L*vec3(.0065,.021,.0235)*(1.+.25*w); float path=dep/max(V.y*.75+.35,.35); vec3 Tr=exp(-path*vec3(.62,.27,.24)); float al=1.-dot(Tr,vec3(.3,.45,.25))*.93;
          vec3 H=normalize(uSunDir+V); float nh=max(dot(N,H),0.); float a2=s2*s2*mix(8.,60.,far)+.00002; float dg=a2/(3.14159*pow(nh*nh*(a2-1.)+1.,2.)); vec3 spec=uSunCol*sv*min(dg,mix(900.,40.,far))*.25*(.02+.98*pow(1.-max(dot(H,V),0.),5.))*smoothstep(0.,.05,uSunDir.y);
          float foam=smoothstep(.34,.0,dep+(.10*sin(uTime*.8+vn(p*.4)*7.)))*smoothstep(.45,.7,fbm(p*3.1+uTime*.14))*.35; vec3 col=mix(body,ref,F)+spec; col=mix(col,L*.55,foam); float A=max(max(al,F),foam); gl_FragColor=vec4(col,clamp(A,0.,1.));
          #include <fog_fragment>
        }` });
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(81920, 81920, 64, 64).rotateX(-Math.PI / 2), this.mat); this.mesh.frustumCulled = false; this.mesh.layers.set(1); this.mesh.renderOrder = 5; this.mesh.name = 'water';
    // ask the graphics card whether any water was visible: without it the mirror picture is not drawn at all
    let q: WebGLQuery | null = null, wait = false; this.mesh.onBeforeRender = (r) => { const gl = r.getContext() as WebGL2RenderingContext; q ??= gl.createQuery(); if (wait && gl.getQueryParameter(q!, gl.QUERY_RESULT_AVAILABLE)) { this.visible = !!gl.getQueryParameter(q!, gl.QUERY_RESULT); wait = false; } if (!wait) { gl.beginQuery(gl.ANY_SAMPLES_PASSED, q!); this.asking = true; } };
    this.mesh.onAfterRender = (r) => { if (this.asking) { (r.getContext() as WebGL2RenderingContext).endQuery((r.getContext() as WebGL2RenderingContext).ANY_SAMPLES_PASSED); this.asking = false; wait = true; } };
  }
  private asking = false; visible = true;
  /** Mirror the scene (terrain, buildings, tree impostors) about sea level. */
  render(r: THREE.WebGLRenderer, scene: THREE.Scene, cam: THREE.PerspectiveCamera, w: number, h: number, before: (c: THREE.PerspectiveCamera) => void) {
    this.mat.uniforms.uHasRef.value = this.enabled ? 1 : 0; if (!this.enabled || !this.visible || this.f++ % this.every) return; const W = Math.round(w * this.scale), H = Math.round(h * this.scale); if (this.rt.width !== W || this.rt.height !== H) this.rt.setSize(W, H);
    const c = this.cam; c.copy(cam, false); c.layers.set(0); c.layers.enable(2); const p = cam.getWorldPosition(new THREE.Vector3()), d = cam.getWorldDirection(new THREE.Vector3()), up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.getWorldQuaternion(new THREE.Quaternion()));
    c.position.set(p.x, -p.y, p.z); c.up.set(up.x, -up.y, up.z).negate(); c.up.set(-up.x, up.y, -up.z); c.lookAt(p.x + d.x, -p.y - d.y, p.z + d.z); c.updateMatrixWorld(true); c.projectionMatrix.copy(cam.projectionMatrix); c.projectionMatrixInverse.copy(cam.projectionMatrixInverse);
    this.tm.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 1, 0, 0, 0, 0, 1).multiply(c.projectionMatrix).multiply(c.matrixWorldInverse);
    const clip = r.clippingPlanes, sh = r.shadowMap.autoUpdate, tm = r.toneMapping, cc = r.getClearAlpha(); r.toneMapping = THREE.NoToneMapping; r.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, 1, 0), 0.05)]; r.shadowMap.autoUpdate = false; before(c);
    r.setClearAlpha(0); r.setRenderTarget(this.rt); r.clear(); r.render(scene, c); r.setRenderTarget(null); r.clippingPlanes = clip; r.shadowMap.autoUpdate = sh; r.toneMapping = tm; r.setClearAlpha(cc);
  }
}
