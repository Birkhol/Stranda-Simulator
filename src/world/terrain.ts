import * as THREE from 'three';
import { Heightfield, HEIGHT_GLSL } from './heightfield';
import { patch, NOISE, U, SNOW } from '../render/shared'; import { AREA_GLSL, AREAS, CORE } from '../core/geo';
import { BASE, json, mapStack, tex, texArray, track } from '../core/assets';
const GRID = 40, ROOT = 40960, MAXI = 2600;
/** Continuous-LOD quadtree terrain (40 m leaves at 1 m resolution) with photo ground tiles near the panoramas. */
export class Terrain {
  mesh!: THREE.Mesh; geo!: THREE.InstancedBufferGeometry; inst!: THREE.InstancedBufferAttribute; count = 0; lodK = 2.3; uni: Record<string, { value: any }> = {};
  private hi!: THREE.DataArrayTexture; private hiSlots = 48; private slotOf = new Map<string, number>(); private free: number[] = []; private loading = new Set<string>(); private idx = new Uint8Array(160 * 160); private idxTex!: THREE.DataTexture; private tiles: [number, number][] = [];
  private hiW: THREE.WebGLRenderer; private last = new THREE.Vector3(1e9, 0, 0); private minmax = new Map<number, [number, number]>(); reflectLod = 1;
  constructor(public hf: Heightfield, r: THREE.WebGLRenderer) { this.hiW = r; }
  async load() {
    const M = ['lawn', 'meadow', 'forest', 'asphalt', 'gravel', 'rock', 'shore', 'pave'], T = import.meta.env.BASE_URL + 'tex/';
    const [D, N, land, sdf, far, base, gi] = await Promise.all([track('materials', texArray(M.map((m) => `${T}${m}_d.webp`), 1024, true)), track('normals', texArray(M.map((m) => `${T}${m}_n.webp`), 1024, false, M.map((m) => `${T}${m}_r.webp`))),
      mapStack(AREAS.map((a) => a.id + '_land.webp'), this.hiW), mapStack(AREAS.map((a) => a.id + '_sdf.webp'), this.hiW, { mips: false }), track('surroundings', tex(BASE + 'far_land.webp')), track('street photo base', tex(BASE + 'ground/base.webp', { srgb: true })), json('ground/index.json')]);
    this.tiles = gi.tiles; this.hi = new THREE.DataArrayTexture(new Uint8Array(1024 * 1024 * 4 * this.hiSlots), 1024, 1024, this.hiSlots); this.hi.colorSpace = THREE.SRGBColorSpace; this.hi.generateMipmaps = true; this.hi.minFilter = THREE.LinearMipmapLinearFilter; this.hi.magFilter = THREE.LinearFilter; this.hi.anisotropy = 16; this.hi.needsUpdate = true;
    this.hiW.initTexture(this.hi); (this.hi as any).image.data = null; this.hi.needsUpdate = false; for (let i = this.hiSlots; i > 0; i--) this.free.push(i);
    this.idxTex = new THREE.DataTexture(this.idx, 160, 160, THREE.RedFormat, THREE.UnsignedByteType); this.idxTex.needsUpdate = true;
    this.uni = { tCore: { value: this.hf.coreTex }, tFar: { value: this.hf.farTex }, tNC: { value: this.normals(this.hf.coreTex, 1, AREAS.length) }, tNF: { value: this.normals(this.hf.farTex, 10) }, tD: { value: D }, tN: { value: N }, tLand: { value: land }, tSdf: { value: sdf }, tFarLand: { value: far }, tPhoto: { value: base }, tHi: { value: this.hi }, tIdx: { value: this.idxTex }, uLodK: { value: this.lodK }, uPB: { value: new THREE.Vector3(gi.base.cx, gi.base.cn, gi.base.half) } };
    this.build();
  }
  private normals(h: THREE.Texture, cell: number, layers = 0) {
    const n = (h.image as any).width, o = { format: layers ? THREE.RGFormat : THREE.RGBAFormat, type: THREE.UnsignedByteType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, anisotropy: 8 } as const, rt = layers ? new THREE.WebGLArrayRenderTarget(n, n, layers, o) : new THREE.WebGLRenderTarget(n, n, o);
    const m = new THREE.ShaderMaterial({ uniforms: { t: { value: h }, c: { value: cell }, k: { value: 0 }, st: { value: 1 } }, vertexShader: 'void main(){ gl_Position=vec4(position.xy,0.,1.); }', depthTest: false,
      fragmentShader: `uniform highp ${layers ? 'usampler2DArray' : 'sampler2D'} t; uniform float c,st; uniform int k; float s(ivec2 p){ p=clamp(p,ivec2(0),textureSize(t,0).xy-1); return float(texelFetch(t,${layers ? 'ivec3(p,k)' : 'p'},0).r)*st; }
      void main(){ ivec2 p=ivec2(gl_FragCoord.xy); float dx=(s(p+ivec2(1,0))-s(p-ivec2(1,0)))*2.+s(p+ivec2(1,1))-s(p+ivec2(-1,1))+s(p+ivec2(1,-1))-s(p+ivec2(-1,-1)); float dy=(s(p+ivec2(0,1))-s(p-ivec2(0,1)))*2.+s(p+ivec2(1,1))-s(p+ivec2(1,-1))+s(p+ivec2(-1,1))-s(p+ivec2(-1,-1));
      vec3 n=normalize(vec3(-dx/(8.*c),1.,-dy/(8.*c))); gl_FragColor=vec4(n.xz*.5+.5,n.y,1.); }` });
    const s = new THREE.Scene(), q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m); q.frustumCulled = false; s.add(q); const cam = new THREE.OrthographicCamera(); for (let k = 0; k < Math.max(layers, 1); k++) { m.uniforms.k.value = k; if (layers) m.uniforms.st.value = AREAS[k].step; this.hiW.setRenderTarget(rt, k); this.hiW.render(s, cam); } this.hiW.setRenderTarget(null); return rt.texture;
  }
  private build() {
    const g = (this.geo = new THREE.InstancedBufferGeometry()), v: number[] = [], ix: number[] = [], n = GRID + 1;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) v.push(i, 0, j);
    for (let j = 0; j < GRID; j++) for (let i = 0; i < GRID; i++) { const a = j * n + i, b = a + 1, c = a + n, d = c + 1; if ((i + j) & 1) ix.push(a, c, b, b, c, d); else ix.push(a, c, d, a, d, b); }
    g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); g.setIndex(ix); this.inst = new THREE.InstancedBufferAttribute(new Float32Array(MAXI * 3), 3); this.inst.setUsage(THREE.DynamicDrawUsage); g.setAttribute('aNode', this.inst); g.instanceCount = 0;
    const VP = `attribute vec3 aNode; uniform vec3 uEye; uniform float uLodK; varying vec3 vW; ${HEIGHT_GLSL}
      vec3 nodePos(){ float c=aNode.z/${GRID}.; vec2 g=position.xz; vec2 p=aNode.xy+g*c; float d=distance(p,uEye.xz); float r=aNode.z*2.*uLodK; float m=clamp((d/r-.62)/.3,0.,1.); g-=fract(g*.5)*2.*m; p=aNode.xy+g*c; return vec3(p.x,height(p),p.y); }`;
    const eye = { value: new THREE.Vector3() }; this.uni.uEye = eye;
    const mat = patch(new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0, envMapIntensity: 1 }), 'terrain', (s) => {
      Object.assign(s.uniforms, this.uni);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VP).replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(0.,1.,0.);').replace('#include <begin_vertex>', 'vec3 transformed=nodePos(); vW=transformed;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vW; uniform sampler2D tNF,tFarLand,tPhoto,tIdx; uniform mediump sampler2DArray tD,tN,tHi; uniform sampler2DArray tNC,tLand,tSdf; ${AREA_GLSL} ${SNOW} uniform float uWet,uTime,uRain; uniform vec3 uPB; ${NOISE}
        vec3 gN; float gR; float gPhoto; 
        const vec3 LAWN=vec3(.088,.118,.032), MEAD=vec3(.125,.142,.046), FORE=vec3(.072,.086,.034), ASPH=vec3(.150,.151,.147), GRAV=vec3(.225,.212,.186), ROCK=vec3(.165,.166,.158), SHOR=vec3(.17,.16,.14), PAVE=vec3(.205,.2,.19);
        struct Lay{ vec3 c; vec3 n; float r; };
        Lay lay(float k, vec2 uv, vec3 tint, float vary){ mat2 R=mat2(.8,.6,-.6,.8); vec2 u2=R*uv*.173+3.7; vec3 a=texture(tD,vec3(uv,k)).rgb, b=texture(tD,vec3(u2,k)).rgb; vec3 m=textureLod(tD,vec3(.5,.5,k),10.).rgb+.002; float la=dot(a,vec3(.33)), lb=dot(b,vec3(.33)), lm=dot(m,vec3(.33));
          Lay o; float q=mix(la,lb,.45)/lm; vec3 ch=mix(vec3(1.),clamp(mix(a,b,.45)/(q*lm)/(m/lm),.6,1.6),vary); o.c=tint*mix(1.,q,.9)*ch; vec4 n4=texture(tN,vec3(uv,k)); vec3 n=n4.xyz*2.-1.; n.xy+=(texture(tN,vec3(u2,k)).xy*2.-1.)*.5; o.n=normalize(n); o.r=n4.a; return o; }
        void blend(inout Lay a, Lay b, float w){ a.c=mix(a.c,b.c,w); a.n=mix(a.n,b.n,w); a.r=mix(a.r,b.r,w); }`)
      .replace('#include <map_fragment>', `
        ${this.holes()}vec2 P=vW.xz; float dC=distance(vW,cameraPosition); vec4 ar=area(P); float cw=ar.w; vec2 gx=dFdx(P)/${2 * CORE}., gy=dFdy(P)/${2 * CORE}.;      /* gradients of the position, not of the map coordinate, which jumps where the squares meet */
        vec2 uf=(P+20480.)/40960.; vec3 nc=nrm2(textureGrad(tNC,ar.xyz,gx,gy).xy), nf=texture2D(tNF,uf).xyz; vec3 wn=normalize(mix(vec3(nf.x*2.-1.,max(nf.z,.02),nf.y*2.-1.),nc,cw));
        float mac=fbm(P*.013), mid=fbm(P*.11), fine=vn(P*1.7); float slope=1.-wn.y; vec4 fl=texture2D(tFarLand,uf);
        vec3 land=textureGrad(tLand,ar.xyz,gx,gy).rgb*cw; float forest=mix(fl.r,land.r,cw), farm=land.g; float rk=max(land.b, smoothstep(mix(.50,.36,cw),mix(.78,.6,cw),slope+(mid-.5)*.24)*(1.-forest*mix(.55,.2,cw))); rk=max(rk,cw*(1.-farm)*smoothstep(.15,.26,slope)*smoothstep(.50,.60,fbm(P*.23+4.))*.85); 
        Lay s=lay(0.,P*.42,LAWN*mix(.8,1.25,mac)*mix(vec3(1.),vec3(1.25,1.05,.8),smoothstep(.45,.75,mid)*.6),.35);
        blend(s,lay(1.,P*.35,MEAD*mix(.75,1.2,mac),.3),max(farm*smoothstep(.2,.5,mid+.15),onFj(ar)*.85));
        float heath=smoothstep(480.,780.,vW.y+(mac-.5)*260.)*(1.-farm), alp=mix(smoothstep(520.,900.,vW.y+(mac-.5)*260.),heath*.9,cw); blend(s,lay(1.,P*.2,mix(vec3(.105,.1,.042),vec3(.13,.125,.09),smoothstep(900.,1300.,vW.y)),.2),max(alp,(1.-cw)*.75));
        float dk=max(dryK(onFj(ar)*cw,vW.y,mix(mac,mid,.45)),(1.-cw)*alp*.5); s.c=mix(s.c,vec3(dot(s.c,vec3(.4,.5,.1)))*vec3(1.66,1.27,.55),dk);
        blend(s,lay(2.,P*.4,FORE*mix(.7,1.3,mid),.5),smoothstep(.25,.6,forest+(fine-.5)*.25)*cw);
        vec3 can=mix(vec3(.025,.034,.014),vec3(.011,.018,.010),fl.g)*mix(.65,1.35,vn(P*.09)*.6+vn(P*.031)*.4); can*=mix(1.,.45+1.1*vn(P*.21),smoothstep(5000.,900.,dC)); s.c=mix(s.c,can,(1.-cw)*smoothstep(.3,.6,forest)*(1.-alp));
        vec3 tw=abs(wn); vec2 ru= tw.x>tw.z ? vec2(P.y,vW.y) : vec2(P.x,vW.y); float wv=smoothstep(.34,.5,slope); float hiAlt=(1.-cw)*smoothstep(1050.,1500.,vW.y+mid*250.); rk=max(rk,hiAlt*.75);
        if(rk>.004){ vec3 rt=ROCK*mix(.7,1.25,mac)*mix(vec3(1.),vec3(.85,.95,.7),smoothstep(.5,.8,mid)*.5); float rs=mix(.03,.16,cw); Lay rl=lay(5.,P*rs,rt,0.); if(wv>.004) blend(rl,lay(5.,ru*rs,rt,0.),wv); blend(s,rl,rk); }
        s.c=mix(s.c,vec3(.72,.75,.78),(1.-cw)*smoothstep(1380.,1650.,vW.y+(mac-.5)*500.)*smoothstep(.5,.3,slope)*smoothstep(.45,.6,mid));
        float sh=cw*smoothstep(1.5,.7,vW.y+(fine-.5)*.7); blend(s,lay(6.,P*.3,SHOR*mix(.45,1.,smoothstep(.2,.9,vW.y)),.4),sh);
        vec3 sd=(textureLod(tSdf,ar.xyz,0.).rgb*255.-128.)/127.*4.; sd-=step(sd,vec3(-3.85))*200.; float aa=max(fwidth(P.x)+fwidth(P.y),.02); float ed=(fbm(P*2.3)-.5)*.35;
        float gv=smoothstep(-aa-.25,aa+.25,sd.g+ed*1.6)*cw, fo=smoothstep(-aa,aa,sd.b+ed*.4)*cw, as=smoothstep(-aa,aa,sd.r+ed*.35)*cw;
        blend(s,lay(4.,P*.5,GRAV*mix(.75,1.1,mac)*mix(.85,1.,fine),.1),gv);
        float wear=fbm(P*.35)*.5+fbm(P*.06)*.5; Lay asl=lay(3.,P*.33,ASPH*mix(.9,1.12,wear),0.); Lay fol=lay(3.,P*.4,ASPH*mix(1.15,1.35,wear),0.); blend(s,fol,fo); 
        float crack=smoothstep(.012,.0,abs(fbm(P*.42+7.)-.5))*smoothstep(.5,.62,mac); asl.c*=1.-crack*.35; asl.c*=mix(1.,.86,smoothstep(.7,.0,sd.r)*.7); blend(s,asl,as);
        s.r=mix(s.r,.93,.5); gR=s.r; gPhoto=0.; float ph=0.;
        if(cw>0.&&max(abs(P.x-uPB.x),abs(P.y+uPB.y))<uPB.z-1.){ vec2 pu=vec2(P.x-uPB.x+uPB.z,P.y+uPB.y+uPB.z)/(2.*uPB.z); vec4 b=texture2D(tPhoto,pu); vec3 pc=b.rgb; ph=smoothstep(.45,.9,b.a); float hw=0.;
          vec2 tc=vec2(P.x,-P.y)/25.6; vec2 ti=floor(tc); float k=texelFetch(tIdx,ivec2(ti)+80,0).r*255.; if(k>.5){ vec2 q=vec2(fract(tc.x),1.-fract(tc.y)); vec2 px=vec2(P.x,P.y)/25.6; vec4 h=textureGrad(tHi,vec3(clamp(q,.0006,.9994),k-1.),dFdx(px),dFdy(px)); hw=smoothstep(.35,.85,h.a); pc=mix(pc,h.rgb,hw); ph=max(ph*step(.01,b.a),hw); }
          /* the junction at Esso: photos smeared over its verges, mound and islands are left out */
          float cut=smoothstep(75.,62.,distance(P,vec2(-1168.,4.))); ph*=1.-cut;
          pc=pow(max(pc,0.),vec3(1.06))*1.04; float hard=max(as,max(fo,gv)); vec3 d0=lay(3.,P*.33,vec3(1.),0.).c, dt=mix(d0,vec3(1.),.72); float ex=(1.-smoothstep(.94,.985,b.a))*(1.-hw); pc*=mix(vec3(1.),d0*(.80+.40*fbm(P*.35))*mix(1.,.8+.4*fbm(P*1.9),.7),ex); s.c=mix(s.c,pc*mix(vec3(1.),dt,smoothstep(9.,2.,dC)*.8),ph); gPhoto=ph; float gr=max(cut,smoothstep(0.,.02,pc.g-max(pc.r,pc.b)*1.02)); s.n=mix(s.n,mix(vec3(0.,0.,1.),s.n,mix(.7,1.,gr)),ph); gR=mix(gR,mix(.88,1.,gr),ph);
          /* roads and pavements: one even surface instead of the stitched photos, whose paint, cobbles and patches jump from picture to picture; a grey strip the photo shows just outside the mapped edge belongs to the road too */
          float rim=smoothstep(-1.3,-.9,sd.r)*(1.-gr)*(1.-gv), ro=max(as,rim), fw=fo*(1.-ro)*.8; s.c=mix(s.c,fol.c,fw); s.c=mix(s.c,asl.c,ro); s.n=mix(s.n,fol.n,fw); s.n=mix(s.n,asl.n,ro); gR=mix(gR,.93,max(ro,fw)); }
        float ndist=smoothstep(mix(90.,1500.,1.-cw),12.,dC); vec3 tn=vec3(s.n.x,0.,-s.n.y)*mix(.9,.55,max(as,ph))*ndist; float bump=(1.-cw)*(1.-smoothstep(.0,.6,forest)*.0); vec2 bg=vec2(vn(P*.06+11.)-vn(P*.06+vec2(11.6,11.)),vn(P*.06+11.)-vn(P*.06+vec2(11.,11.6))); vec2 bg2=vec2(vn(P*.17)-vn(P*.17+vec2(.6,0.)),vn(P*.17)-vn(P*.17+vec2(0.,.6)));
        gN=normalize(wn+tn+vec3(bg.x,0.,bg.y)*bump*mix(.6,2.2,forest)*(1.-alp*.5)+vec3(bg2.x,0.,bg2.y)*bump*.7*smoothstep(9000.,2500.,dC));
        float hardS=max(as,max(fo,ph*(1.-smoothstep(0.,.02,s.c.g-s.c.r*1.05)))); float pud=smoothstep(.56,.68,fbm(P*.22+3.))*hardS*smoothstep(.985,.998,wn.y)*uWet; s.c*=mix(1.,mix(.72,.5,hardS),uWet); gR=mix(gR,mix(gR*.8,.32,hardS),uWet); gR=mix(gR,.04,pud); gN=normalize(mix(gN,vec3(0.,1.,0.),pud*.95));
        float sk=snowAt(vW); if(sk>0.){ float ff=fbm(P*.9), fs=fbm(P*.12), a=textureLod(tLand,ar.xyz,0.).a*255.; float run=onFj(ar)*step(a,254.5)*(1.-forest)*(1.-max(as,gv)), ed=(128.-a)/8.+(ff-.5)*1.5, pist=run*smoothstep(-1.,1.,ed);
          float cov=sk*smoothstep(.40,.60,gN.y+(mid-.5)*.22+(ff-.5)*.10+pist*.3)*mix(1.,.86+.14*smoothstep(.35,.6,ff),forest);
          cov*=mix(1.,.12+.6*smoothstep(.45,.75,vn(P*.16)*.65+vn(P*.41)*.35),(1.-cw)*smoothstep(.3,.6,forest)*(1.-alp*.6));      /* woods in the distance: snow between dark crowns */
          float rd=max(as,gv), edge=max(sd.r,sd.g); rd*=smoothstep(.45,.95,textureLod(tSdf,ar.xyz,0.).a); cov*=mix(1.,mix(.22,.9,smoothstep(.42,.66,fbm(P*.55)*.6+fbm(P*vec2(.13,.17))*.4))*mix(1.,.75,smoothstep(.6,2.2,edge)),rd);      /* ploughed roads: packed snow, asphalt showing through */
          vec3 sc=vec3(.80,.84,.90)*mix(.93,1.03,fs)*mix(.96,1.02,mac); sc=mix(sc,vec3(.62,.64,.66),rd*.7); vec3 n1=vec3(0.,1.,0.); float fade=smoothstep(140.,20.,dC);
          vec2 dr=vec2(fbm(P*.33)-fbm(P*.33+vec2(.35,0.)),fbm(P*.33)-fbm(P*.33+vec2(0.,.35)))*1.1; vec3 sn=normalize(mix(gN,wn,.65)+vec3(dr.x,0.,dr.y)*(1.-pist)*smoothstep(900.,60.,dC));
          if(pist>.01){ vec2 o=vec2(6./2560./2.,0.); vec2 gd=vec2(textureLod(tLand,vec3(ar.xy+o,ar.z),0.).a-textureLod(tLand,vec3(ar.xy-o,ar.z),0.).a,textureLod(tLand,vec3(ar.xy+o.yx,ar.z),0.).a-textureLod(tLand,vec3(ar.xy-o.yx,ar.z),0.).a); if(dot(gd,gd)>1e-6){ float an=floor(atan(gd.y,gd.x)/.19635+.5)*.19635; vec2 ax=vec2(cos(an),sin(an)); float q=dot(P,ax), fw=fwidth(q); float co=sin(q*52.)*(1.-smoothstep(.02,.055,fw)); float ln=abs(fract(ed/4.6)-.5)*2.; sn=normalize(sn+vec3(ax.x,0.,ax.y)*co*.16*pist); sc*=mix(1.,(1.+co*.04)*mix(.95,1.02,smoothstep(.86,.97,1.-ln)*0.+smoothstep(.0,.08,ln)),pist); } }
          s.c=mix(s.c,sc,cov); gN=normalize(mix(gN,sn,cov)); gR=mix(gR,mix(.88,.72,pist),cov); }
        diffuseColor.rgb=s.c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=gR;').replace('#include <normal_fragment_begin>', 'float faceDirection=1.; vec3 normal=normalize((viewMatrix*vec4(gN,0.)).xyz); vec3 nonPerturbedNormal=normal;').replace('#include <normal_fragment_maps>', '')
      .replace('#include <aomap_fragment>', 'reflectedLight.indirectDiffuse*=mix(1.,.72,smoothstep(.3,.8,forest)*cw); reflectedLight.indirectSpecular*=mix(1.,.4,smoothstep(.3,.8,forest)*cw);');
    });
    this.mesh = new THREE.Mesh(g, mat); this.mesh.frustumCulled = false; this.mesh.receiveShadow = true; this.mesh.castShadow = true; this.mesh.name = 'terrain'; this.mesh.renderOrder = 0.5; /* its shader is the heaviest: draw it after what stands in front */
    this.mesh.customDepthMaterial = new THREE.ShaderMaterial({ uniforms: this.uni, vertexShader: `${VP} void main(){ gl_Position=projectionMatrix*viewMatrix*vec4(nodePos(),1.); }`, fragmentShader: 'void main(){ gl_FragColor=vec4(1.); }' });
  }
  /** Shader line for plants at map point W: sets `ok` to 0 on the steep face that closes a tunnel opening in the survey. */
  bare() { const p = this.hf.portals(); return p.length ? `if(W.y>13000.){ float mh=height(W); ${p.map((q) => `{ vec2 q=W-vec2(${q.x.toFixed(3)},${q.z.toFixed(3)}); const vec2 d=vec2(${q.tx.toFixed(5)},${q.tz.toFixed(5)}); float s=dot(q,d), v=(q.y*d.x-q.x*d.y)/${(q.a + 1.8).toFixed(3)}, h=(mh-${q.y.toFixed(3)})/${(q.b + 1.2).toFixed(3)}; if(s>-12.&&s<13.&&v*v+h*h<1.) ok=0.; }`).join(' ')} }` : ''; }
  /** Leaves the openings of the road tunnels free. */
  private holes() { const p = this.hf.portals(); return p.length ? `if(vW.z>13000.){ ${p.map((q) => `{ vec2 q=vW.xz-vec2(${q.x.toFixed(3)},${q.z.toFixed(3)}); const vec2 d=vec2(${q.tx.toFixed(5)},${q.tz.toFixed(5)}); float s=dot(q,d), v=(q.y*d.x-q.x*d.y)/${q.a.toFixed(3)}, h=vW.y-${q.y.toFixed(3)}; if(s>-14.&&s<12.&&h>.35&&v*v+h*h/${(q.b * q.b).toFixed(3)}<1.) discard; }`).join(' ')} }\n        ` : ''; }
  private range(x: number, z: number, s: number): [number, number] {       // cached conservative height bounds
    const k = ((x + 20480) / 40) * 1048576 + ((z + 20480) / 40) * 1024 + Math.log2(s / 40); let r = this.minmax.get(k);
    if (!r) { let a = 1e9, b = -1e9; const n = s > 640 ? 24 : 8; for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) { const h = this.hf.at(x + (s * i) / n, z + (s * j) / n); if (h < a) a = h; if (h > b) b = h; } const p = s > 640 ? 120 : 4 + s * 0.08; r = [a - p, b + p]; this.minmax.set(k, r); }
    return r;
  }
  private fr = new THREE.Frustum(); private pm = new THREE.Matrix4(); private bx = new THREE.Box3();
  select(cam: THREE.PerspectiveCamera, cull = true) {
    const e = cam.getWorldPosition(this.uni.uEye.value as THREE.Vector3), a = this.inst.array as Float32Array; let c = 0; this.uni.uLodK.value = this.lodK; this.fr.setFromProjectionMatrix(this.pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), cam.coordinateSystem, (cam as any).reversedDepth);
    const rec = (x: number, z: number, s: number) => {
      const dx = Math.max(x - e.x, 0, e.x - x - s), dz = Math.max(z - e.z, 0, e.z - z - s), d = Math.hypot(dx, dz);
      if (cull && s <= 5120 && d > 160) { const [lo, hi] = this.range(x, z, s); this.bx.min.set(x, lo, z); this.bx.max.set(x + s, hi, z + s); if (!this.fr.intersectsBox(this.bx)) return; }
      if (s > 40 && d < s * this.lodK) { const h = s / 2; rec(x, z, h); rec(x + h, z, h); rec(x, z + h, h); rec(x + h, z + h, h); } else if (c < MAXI) { a[c * 3] = x; a[c * 3 + 1] = z; a[c * 3 + 2] = s; c++; }
    };
    rec(-ROOT / 2, -ROOT / 2, ROOT); this.geo.instanceCount = this.count = c; this.inst.clearUpdateRanges(); this.inst.addUpdateRange(0, c * 3); this.inst.needsUpdate = true;
  }
  /** Stream 2.5 cm photo tiles nearest to the viewer. */
  private wanted = new Set<string>(); private kept = new Map<string, Blob>(); private retry = 0;
  /** A tile stays in memory in packed form once fetched, so the ground also stays sharp if the connection to the server is lost later. */
  private async packed(k: string) { let b = this.kept.get(k); if (!b) { const r = await fetch(`${BASE}ground/g_${k}.webp`); if (!r.ok) throw new Error(k); this.kept.set(k, (b = await r.blob())); } return b; }
  /** Fetch the remaining tiles quietly after the start (44 MB in all). */
  async fetchAll() { const l = this.tiles.map(([i, j]) => `${i}_${j}`); const run = async () => { for (let k = l.pop(); k; k = l.pop()) { while (this.loading.size) await new Promise((r) => setTimeout(r, 100)); try { await this.packed(k); } catch { l.unshift(k); await new Promise((r) => setTimeout(r, 3000)); } } }; await Promise.all([run(), run(), run()]); }
  async stream(p: THREE.Vector3) {
    if (p.distanceToSquared(this.last) < 36) return; this.last.copy(p);
    const d = this.tiles.map(([i, j]) => ({ i, j, k: `${i}_${j}`, d: Math.hypot((j + 0.5) * 25.6 - p.x, -(i + 0.5) * 25.6 - p.z) })).sort((a, b) => a.d - b.d), want = d.slice(0, this.hiSlots - 2).filter((t) => t.d < 260), keep = this.wanted = new Set(want.map((t) => t.k));
    for (const [k, s] of this.slotOf) if (!keep.has(k)) { this.slotOf.delete(k); this.free.push(s); const [i, j] = k.split('_').map(Number); this.idx[(i + 80) * 160 + j + 80] = 0; this.idxTex.needsUpdate = true; }
    for (const t of want) { if (this.slotOf.has(t.k) || this.loading.has(t.k)) continue; this.loading.add(t.k);
      this.packed(t.k).then((q) => createImageBitmap(q, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })).then((b) => { this.loading.delete(t.k); const s = this.wanted.has(t.k) ? this.free.pop() : undefined; if (s === undefined) { b.close(); return; } /* no longer near the viewer: do not take a place from a tile that is */ this.upload(b, s - 1); this.slotOf.set(t.k, s); this.idx[(t.i + 80) * 160 + t.j + 80] = s; this.idxTex.needsUpdate = true; b.close(); }).catch(() => { this.loading.delete(t.k); clearTimeout(this.retry); this.retry = window.setTimeout(() => this.last.set(1e9, 0, 0), 2000); /* try again, also when the viewer stands still */ }); }
  }
  get streaming() { return this.loading.size; }
  private mipAt = 0;
  private upload(b: ImageBitmap, layer: number) {
    const r = this.hiW, gl = r.getContext() as WebGL2RenderingContext, t = (r.properties.get(this.hi) as any).__webglTexture; r.state.activeTexture(gl.TEXTURE0); r.state.bindTexture(gl.TEXTURE_2D_ARRAY, t);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4); gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer, 1024, 1024, 1, gl.RGBA, gl.UNSIGNED_BYTE, b); r.state.unbindTexture();
    clearTimeout(this.mipAt); this.mipAt = window.setTimeout(() => { r.state.activeTexture(gl.TEXTURE0); r.state.bindTexture(gl.TEXTURE_2D_ARRAY, t); gl.generateMipmap(gl.TEXTURE_2D_ARRAY); r.state.unbindTexture(); }, 60);
  }
}
