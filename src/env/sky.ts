import * as THREE from 'three';
import { NOISE, U } from '../render/shared';
const ATM = /* glsl */`
const float RE=6360e3, RA=6440e3; const vec3 BR=vec3(5.802e-6,13.558e-6,33.1e-6), OZ=vec3(.65e-6,1.881e-6,.085e-6);
uniform vec3 uSun; uniform float uTurb, uCover, uDens, uSeed, uNight;
vec2 rs(vec3 o, vec3 d, float r){ float b=dot(o,d), c=dot(o,o)-r*r, h=b*b-c; if(h<0.) return vec2(1e9,-1e9); h=sqrt(h); return vec2(-b-h,-b+h); }
vec3 od(vec3 o, vec3 d){ float L=rs(o,d,RA).y; vec2 g=rs(o,d,RE); float s=L/12.; float r=0.,m=0.,z=0.; for(int i=0;i<12;i++){ float h=length(o+d*s*(float(i)+.5))-RE; h=max(h,0.); r+=exp(-h/8000.)*s; m+=exp(-h/1200.)*s; z+=max(0.,1.-abs(h-25000.)/15000.)*s; } return vec3(r,m,z); }
vec3 trans(vec3 o, vec3 d){ vec3 t=od(o,d); return exp(-(BR*t.x+vec3(3.996e-6*uTurb*1.1)*t.y+OZ*t.z)); }
vec3 atmos(vec3 d, float maxd){ vec3 o=vec3(0.,RE+60.,0.); float L=min(rs(o,d,RA).y,maxd); vec2 g=rs(o,d,RE); if(g.x>0.) L=min(L,g.x); float mu=dot(d,uSun); float pr=.0596831*(1.+mu*mu); float G=.78; float pm=.1193662*((1.-G*G)*(1.+mu*mu))/((2.+G*G)*pow(1.+G*G-2.*G*mu,1.5));
  vec3 sR=vec3(0.), sM=vec3(0.), ms=vec3(0.); float r=0.,m=0.,z=0.; const int N=28; float t0=0.; for(int i=0;i<N;i++){ float t1=L*pow(float(i+1)/float(N),2.); float s=t1-t0; vec3 p=o+d*(t0+s*.5); t0=t1; float h=max(length(p)-RE,0.); float dr=exp(-h/8000.)*s, dm=exp(-h/1200.)*s; r+=dr; m+=dm; z+=max(0.,1.-abs(h-25000.)/15000.)*s;
    vec3 T=exp(-(BR*r+3.996e-6*uTurb*1.1*m+OZ*z)); float up=dot(normalize(p),uSun); float vis=smoothstep(-.12,.02,up+.02); vec3 S=trans(p,uSun)*vis; sR+=T*S*dr; sM+=T*S*dm; ms+=T*(dr*BR+dm*3.996e-6*uTurb)*vis*smoothstep(-.18,.25,up); }
  return 20.*(sR*BR*pr+sM*3.996e-6*uTurb*pm+ms*.045*vec3(.85,.95,1.)); }`;
const CLOUD = /* glsl */`
float h31(vec3 p){ p=fract(p*.1031); p+=dot(p,p.zyx+31.32); return fract((p.x+p.y)*p.z); }
float n3(vec3 p){ vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z); }
float den(vec3 p, bool hi){ float h=(p.y-1100.)/1500.; if(h<0.||h>1.) return 0.; vec3 q=p*.00042+uSeed; float b=n3(q)*.55+n3(q*2.1+3.)*.28+n3(q*4.3+9.)*.17; float w=n3(vec3(q.xz*.33,uSeed*.7).xzy); float cov=uCover+(w-.5)*.35*(1.-abs(uCover*2.-1.)*.6); float shp=smoothstep(0.,.12,h)*smoothstep(1.,mix(.35,.75,cov),h); float d=b*mix(.6,1.,shp)*shp-(1.-cov)*.62; if(d<=0.) return 0.; if(hi){ vec3 e=p*.0042; d-=(n3(e)*.6+n3(e*2.2)*.3+n3(e*4.7)*.15)*.17*(1.-d); } return clamp(d*3.2,0.,1.)*uDens; }
vec4 clouds(vec3 d, vec3 sunC, vec3 amb, vec3 haze){ if(d.y<.012) return vec4(0.,0.,0.,1.); float t0=1100./d.y, t1=min(2600./d.y,t0+14000.); if(t0>90000.) return vec4(0.,0.,0.,1.); const int N=44; float s=(t1-t0)/float(N); float j=h21(gl_FragCoord.xy*.7318); float T=1.; vec3 C=vec3(0.); float mu=dot(d,uSun); float hg=mix(.0796*(1.-.49)/pow(1.49-1.4*mu,1.5),.0796*(1.-.04)/pow(1.04+.4*mu,1.5),.45); float dist=0.,wd=0.;
  for(int i=0;i<N;i++){ vec3 p=d*(t0+s*(float(i)+j)); float k=den(p,true); if(k>0.){ float o=0.; vec3 l=normalize(uSun+vec3(0.,.12,0.)); for(int q=1;q<=5;q++) o+=den(p+l*(float(q*q)*38.),false)*float(2*q-1)*38.; float h=(p.y-1100.)/1500.; vec3 L=sunC*hg*(exp(-o*.02)+.42*exp(-o*.0045)+.16*exp(-o*.0012))*5.2*(1.-exp(-k*s*.05)*.35)+amb*mix(.42,1.25,h); float a=1.-exp(-k*s*.022); C+=T*a*L; dist+=T*a*(t0+s*float(i)); wd+=T*a; T*=1.-a; if(T<.01) break; } }
  float f=wd>0.? exp(-dist/wd*(.000032)) : 1.; C=C*f+haze*(1.-f)*(1.-T); return vec4(C,T); }`;
export interface SkyState { sun: THREE.Vector3; turbidity: number; cover: number; density: number; seed: number }
/** Physically based single-scattering sky with ray-marched clouds, baked to a panorama and an environment map. */
export class Sky {
  hi: THREE.WebGLRenderTarget; lo: THREE.WebGLRenderTarget; dome: THREE.Mesh; env: THREE.Texture | null = null; sunColor = new THREE.Color(); ambient = new THREE.Color(); horizon = new THREE.Color();
  private pm: THREE.PMREMGenerator; private envRT: THREE.WebGLRenderTarget | null = null; private q: THREE.Mesh; private s = new THREE.Scene(); private c = new THREE.OrthographicCamera(); private m: THREE.ShaderMaterial;
  constructor(private r: THREE.WebGLRenderer, w = 4096) {
    const o = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping } as const;
    this.hi = new THREE.WebGLRenderTarget(w, w / 4, o); this.lo = new THREE.WebGLRenderTarget(512, 256, o); this.pm = new THREE.PMREMGenerator(r);
    this.m = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { uSun: { value: new THREE.Vector3() }, uTurb: { value: 2 }, uCover: { value: 0.3 }, uDens: { value: 1 }, uSeed: { value: 1 }, uNight: { value: 0 }, uFull: { value: 0 }, uSunC: { value: new THREE.Vector3() }, uAmbC: { value: new THREE.Vector3() }, uGround: { value: new THREE.Vector3(0.09, 0.1, 0.07) } }, vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }',
      fragmentShader: `varying vec2 vUv; uniform float uFull; uniform vec3 uSunC,uAmbC,uGround; ${NOISE} ${ATM} ${CLOUD}
      void main(){ float az=(vUv.x-.5)*6.2831853, el= uFull>.5 ? (vUv.y-.5)*3.14159265 : vUv.y*1.5707963; vec3 d=vec3(cos(el)*cos(az),sin(el),cos(el)*sin(az)); vec3 u=vec3(d.x,max(d.y,.004),d.z); u=normalize(u); vec3 sky=atmos(u,1e9);
        vec3 hz=atmos(normalize(vec3(d.x,.03,d.z)),1e9); vec4 c=clouds(u,uSunC,uAmbC,mix(hz,uAmbC*.9,uCover)); vec3 col=sky*c.a+c.rgb; float ov=smoothstep(.55,1.,uCover); vec2 cp=d.xz/(d.y+.14); float b1=fbm(cp*.55+uSeed), b2=fbm(cp*1.7+vec2(b1*2.4,uSeed*1.7)), b3=fbm(cp*5.+b2*2.); float b4=fbm(cp*12.+b3*3.); float str=clamp((b1*.40+b2*.36+b3*.24-.27)/.44,0.,1.); str=mix(str,str*str*(3.-2.*str),.5)*(.82+.36*b4); float gap=smoothstep(.56,.74,b2*.6+b1*.4+(b3-.5)*.12)*(1.-smoothstep(.9,1.,uCover)); vec3 deck=uAmbC*mix(vec3(.27,.335,.40),vec3(1.16,1.28,1.37),clamp(str,0.,1.))*mix(.86,1.05,smoothstep(0.,.7,d.y)); deck=mix(deck,mix(sky*1.3,uAmbC*vec3(2.0,2.2,2.4),.55),gap*.8); col=mix(col,deck,ov*.93);
        float st=step(.9975,h21(floor(vec2(az*420.,el*420.))))*h21(floor(vec2(az*420.,el*420.))+3.); col+=vec3(.9,.95,1.1)*st*.006*uNight*c.a*smoothstep(0.,.25,d.y); col+=vec3(.0011,.0016,.003)*uNight*(1.+uCover);
        if(uFull>.5&&d.y<0.) col=(uAmbC*.9+uSunC*.12*max(uSun.y,0.))*uGround*mix(1.,.8,-d.y); gl_FragColor=vec4(col,1.); }` });
    this.q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.m); this.q.frustumCulled = false; this.s.add(this.q);
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: true, fog: false, uniforms: { t: { value: this.hi.texture }, uSunDir: U.uSunDir, uSunCol: U.uSunCol, uHaze: { value: new THREE.Color() }, uHazeK: { value: 0 } },
      vertexShader: 'varying vec3 vD; void main(){ vD=position; vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position*1000.,1.); gl_Position=p; gl_Position.z = 0.; }',
      fragmentShader: `varying vec3 vD; uniform sampler2D t; uniform vec3 uSunDir,uSunCol,uHaze; uniform float uHazeK; void main(){ vec3 d=normalize(vD); float az=atan(d.z,d.x), el=asin(clamp(d.y,-1.,1.)); vec2 uv=vec2(az/6.2831853+.5,max(el,.0015)/1.5707963); vec2 gx=dFdx(uv),gy=dFdy(uv); vec3 c=textureLod(t,uv,0.).rgb; float s=dot(d,uSunDir); c+=uSunCol*(smoothstep(.999982,.999992,s)*260.+pow(max(s,0.),1800.)*.35); c=mix(c,uHaze,uHazeK*(1.-smoothstep(0.,.35,d.y)*.6)); gl_FragColor=vec4(min(c,vec3(900.)),1.); }` }));
    this.dome.frustumCulled = false; this.dome.renderOrder = 1000; this.dome.name = 'sky';
  }
  private transmittance(sun: THREE.Vector3, turb: number) {      // same optical depths as the shader, for the direct light
    const h = Math.max(sun.y, -0.05), z = Math.acos(Math.min(1, Math.max(-1, h))) * 57.29578, am = 1 / (Math.max(h, 0) + 0.50572 * Math.pow(96.07995 - Math.min(z, 95), -1.6364)), f = (b: number, m: number, o: number) => Math.exp(-(b * 8000 + m * 1200) * am - o * 15000 * Math.min(am, 12)); const M = 3.996e-6 * turb * 1.1;
    return new THREE.Color(f(5.802e-6, M, 0.65e-6), f(13.558e-6, M, 1.881e-6), f(33.1e-6, M, 0.085e-6)).multiplyScalar(THREE.MathUtils.smoothstep(sun.y, -0.012, 0.03));
  }
  update(s: SkyState) {
    const u = this.m.uniforms, T = this.transmittance(s.sun, s.turbidity), day = THREE.MathUtils.smoothstep(s.sun.y, -0.16, 0.12), ov = THREE.MathUtils.smoothstep(s.cover, 0.35, 0.95), tw = THREE.MathUtils.smoothstep(s.sun.y, -0.2, 0.0);
    u.uSun.value.copy(s.sun); u.uTurb.value = s.turbidity; u.uCover.value = s.cover; u.uDens.value = s.density; u.uSeed.value = s.seed; u.uNight.value = 1 - tw; const gy = (T.r + T.g + T.b) / 3; u.uSunC.value.set(T.r + (gy - T.r) * ov, T.g + (gy - T.g) * ov, T.b + (gy - T.b) * ov).multiplyScalar(20);
    const e = Math.max(s.sun.y, 0), a = (0.35 + 1.5 * Math.pow(e, 0.7)) * day * (1 + ov * 0.15) + 0.0035; u.uAmbC.value.set(a * (0.86 + 0.16 * ov), a * (0.95 + 0.03 * ov), a * (1.12 - 0.2 * ov));
    this.sunColor.copy(T).multiplyScalar(20 * Math.pow(1 - ov, 1.6)); this.ambient.setRGB(u.uAmbC.value.x, u.uAmbC.value.y, u.uAmbC.value.z);
    const r = this.r, at = r.autoClear, tm = r.toneMapping; r.toneMapping = THREE.NoToneMapping; u.uFull.value = 0; r.setRenderTarget(this.hi); r.render(this.s, this.c); u.uFull.value = 1; r.setRenderTarget(this.lo); r.render(this.s, this.c); r.setRenderTarget(null); r.toneMapping = tm; r.autoClear = at;
    this.lo.texture.mapping = THREE.EquirectangularReflectionMapping; const old = this.envRT; this.envRT = this.pm.fromEquirectangular(this.lo.texture); this.env = this.envRT.texture; old?.dispose();
    const b = new Uint16Array(4 * 64); r.readRenderTargetPixels(this.lo, 0, 134, 64, 1, b); let R = 0, G = 0, B = 0; for (let i = 0; i < 64; i++) { R += THREE.DataUtils.fromHalfFloat(b[i * 4]); G += THREE.DataUtils.fromHalfFloat(b[i * 4 + 1]); B += THREE.DataUtils.fromHalfFloat(b[i * 4 + 2]); } this.horizon.setRGB(R / 64, G / 64, B / 64);
  }
}
