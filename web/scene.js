// The front-page scene: the plain around Lahore from 7 am to dusk, drawn with one small HDR pipeline.
//   ground and city -> HDR target with depth -> ray-marched smoke at low resolution -> bloom -> filmic tone curve.
// How thick the smoke is, per district and hour, comes from the study (smoke one field sends to Lahore). Land and buildings are illustrative.
import * as T from "three";

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, t) => a + (b - a) * t;
const K = 2.3, COS = Math.cos(31 * Math.PI / 180), AREA = 16, OX = -1.5, OZ = 0;      // 1 degree = 2.3 units; Lahore is the origin; north is -z
const at = (lo, la) => [(lo - 74.34) * COS * K, -(la - 31.55) * K];
const RIVERS = [[[75.3, 32.4], [74.95, 32.02], [74.62, 31.78], [74.29, 31.64], [74.12, 31.42], [73.86, 31.22], [73.3, 30.93], [72.6, 30.68], [71.8, 30.6]], [[74.7, 32.8], [74.46, 32.67], [73.97, 32.42], [73.6, 32.3], [72.95, 31.75], [72.5, 31.4], [72.1, 31.1]], [[75.4, 31.12], [74.9, 31.08], [74.55, 31], [73.87, 30.4], [73.1, 30.05], [72.4, 29.8]]].map(r => r.map(p => at(...p)));
const TOWNS = [[73.98, 31.71, .9], [74.19, 32.16, 1.2], [74.45, 31.12, .9], [73.08, 31.42, 1.6], [74.53, 32.49, 1], [73.45, 30.81, .7], [73.69, 32.07, .7], [74.87, 32.1, .6], [73.1, 30.67, .7], [74.08, 32.57, .7]].map(([a, b, s]) => [...at(a, b), s]);
const ROADS = [[0, 1], [0, 3], [0, 2], [3, 4], [2, 5], [4, 5], [6, 9], [3, 7], [0, 8]].map(([a, b]) => { const n = i => i ? TOWNS[i - 1] : [0, 0]; return [n(a), n(b)]; });
const LABELS = [["Lahore", -.03, -.095, .42], ["Sheikhupura", ...at(73.98, 31.71), .2], ["Hafizabad", ...at(73.69, 32.07), .2], ["Gujranwala", ...at(74.19, 32.16), .2], ["Kasur", ...at(74.45, 31.12), .2]];

// Time of day. Colours are linear light. `mix` = how high smoke rises, `run` = how far it drifts, `hug` = haze lying over the city.
const KEYS = [
  { h: 7, el: 9, az: 186, sun: [1, .62, .32], si: 6, zen: [.11, .2, .33], hor: [.86, .56, .36], amb: [.27, .31, .4], mix: .5, run: .95, night: .1, ex: 1.02 },
  { h: 9.5, el: 27, az: 178, sun: [1, .87, .66], si: 5.4, zen: [.1, .22, .41], hor: [.6, .61, .6], amb: [.34, .41, .5], mix: .75, run: .85, night: 0, ex: .95 },
  { h: 12.5, el: 44, az: 196, sun: [1, .95, .85], si: 5.6, zen: [.06, .18, .42], hor: [.42, .58, .73], amb: [.34, .42, .54], mix: 1.8, run: .5, night: 0, ex: .95 },
  { h: 15.5, el: 21, az: 232, sun: [1, .74, .4], si: 4.7, zen: [.1, .17, .3], hor: [.74, .54, .32], amb: [.3, .31, .35], mix: .6, run: 1.05, night: 0, ex: .95 },
  { h: 17.1, el: 6.5, az: 252, sun: [1, .42, .13], si: 3.8, zen: [.06, .07, .14], hor: [.7, .28, .085], amb: [.16, .14, .17], mix: .34, run: 1.5, night: .5, ex: .95 },
  { h: 18.5, el: .9, az: 256, sun: [1, .26, .06], si: 1.1, zen: [.012, .018, .042], hor: [.42, .125, .035], amb: [.05, .055, .09], mix: .25, run: 1.9, night: 1, ex: 1.25 }];
const VIEW = [{ h: 7, d: 4.3, el: 16.5, az: 99, y: .22 }, { h: 9.5, d: 4.2, el: 17, az: 95, y: .22 }, { h: 12.5, d: 4, el: 15.5, az: 90, y: .34 }, { h: 15.5, d: 3.3, el: 13, az: 84, y: .24 }, { h: 18.5, d: 2.5, el: 10.5, az: 77, y: .17 }];
const mixKeys = (A, h) => { let i = 0; while (i < A.length - 2 && h > A[i + 1].h) i++; const a = A[i], b = A[i + 1], t = clamp((h - a.h) / (b.h - a.h)), o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((v, j) => lerp(v, b[k][j], t)) : lerp(a[k], b[k], t); return o; };

const NOISE = `float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*vn(p);p=p*2.03+7.1;a*=.5;}return s;}`;
const SKY = `uniform vec3 zen,hor,sunC,sunD;uniform float si,night;
vec3 sky(vec3 d){float y=max(d.y,0.);vec3 c=mix(hor,zen,1.-exp(-y*5.5));float m=max(dot(d,sunD),0.);
  vec2 f=normalize(d.xz+1e-5),g=normalize(sunD.xz+1e-5);float side=.5+.5*dot(f,g);c*=mix(.62,1.12,side*side);
  return c+sunC*(pow(m,12.)*.12+pow(m,140.)*.55)*min(si,3.)*.5;}`;
const FULL = `varying vec2 uv0;void main(){uv0=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}`;
const RAY = `uniform sampler2D tDepth;uniform mat4 invP,invV;uniform vec3 eye;varying vec2 uv0;
vec3 far(vec2 u){vec4 a=invP*vec4(u*2.-1.,1.,1.);return (invV*vec4(a.xyz/a.w,0.)).xyz;}
float reach(vec2 u){float z=texture2D(tDepth,u).x;if(z>=.99999)return 1e4;vec4 a=invP*vec4(vec3(u,z)*2.-1.,1.);return length(a.xyz/a.w);}`;

export function makeScene({ canvas, stage, labels, geo, names, smoke, ratios, hour, still, onHour }) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" }), gl = R.getContext();
  if (!R.extensions.has("EXT_color_buffer_float") && !R.extensions.has("EXT_color_buffer_half_float")) throw Error("no HDR targets");
  R.toneMapping = T.NoToneMapping; R.outputColorSpace = T.LinearSRGBColorSpace; R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.shadowMap.autoUpdate = false; R.info.autoReset = false;
  const phone = Math.min(innerWidth, innerHeight) < 600, S = new T.Scene(), cam = new T.PerspectiveCamera(31, 1, .05, 60);
  let seed = 20251; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, lin = c => new T.Color().setStyle(c, T.SRGBColorSpace);
  const inside = (p, r) => { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > p[1]) !== (r[j][1] > p[1]) && p[0] < (r[j][0] - r[i][0]) * (p[1] - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) c = !c; return c; };
  const segd = (p, a, b) => { const x = b[0] - a[0], y = b[1] - a[1], t = clamp(((p[0] - a[0]) * x + (p[1] - a[1]) * y) / (x * x + y * y)); return Math.hypot(p[0] - a[0] - x * t, p[1] - a[1] - y * t); };
  const riverAt = p => Math.min(...RIVERS.map(r => Math.min(...r.slice(1).map((b, i) => segd(p, r[i], b)))));
  const D = geo.features.map(f => ({ id: f.id, ring: f.geometry.coordinates[0].map(p => at(...p)), n: names.indexOf(f.id) }));

  // ---------- ground: one procedural painting of the fields, baked once at two scales ----------
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2)), qs = new T.Scene(), qc = new T.Camera(); quad.frustumCulled = false; qs.add(quad);
  const pass = (m, to) => { quad.material = m; R.setRenderTarget(to); R.render(qs, qc); };
  const segs = []; RIVERS.forEach(r => r.slice(1).forEach((b, i) => segs.push(new T.Vector4(...r[i], ...b)))); const roads = ROADS.map(([a, b]) => new T.Vector4(a[0], a[1], b[0], b[1]));
  const paint = new T.ShaderMaterial({ depthTest: false, uniforms: { box: { value: new T.Vector3() }, segs: { value: segs }, roads: { value: roads }, towns: { value: TOWNS.map(t => new T.Vector3(...t)) } }, vertexShader: FULL, fragmentShader: `uniform vec3 box;uniform vec4 segs[${segs.length}];uniform vec4 roads[${roads.length}];uniform vec3 towns[${TOWNS.length}];varying vec2 uv0;${NOISE}
    float sd(vec2 p,vec4 s){vec2 a=p-s.xy,b=s.zw-s.xy;return length(a-b*clamp(dot(a,b)/dot(b,b),0.,1.));}
    float ln(float d,float w){float e=fwidth(d);return 1.-smoothstep(w,w+max(e,.0012),d);}
    void main(){vec2 w=box.xy+(uv0-.5)*box.z;
      // land is split into blocks that each run in their own direction, as canal colonies do
      vec2 q=w/1.15,c=floor(q),best=vec2(0.);float d1=9.;for(int i=-1;i<2;i++)for(int j=-1;j<2;j++){vec2 o=c+vec2(i,j);vec2 s=o+.5+.42*vec2(h1(o)-.5,h1(o+9.7)-.5)*2.;float d=length(q-s);if(d<d1){d1=d;best=o;}}
      float an=(h1(best+3.1)-.5)*.9;mat2 r=mat2(cos(an),-sin(an),sin(an),cos(an));vec2 p=r*w+h1(best)*5.;
      float M=.17;vec2 b=floor(p/M),f=fract(p/M);float k=h1(b+best*17.);vec2 n=k<.35?vec2(2,4):k<.7?vec2(4,2):vec2(3,3);if(h1(b+2.2)>.72)n*=vec2(1.,2.);
      vec2 g=f*n,id=b*8.+floor(g)+best*31.,l=fract(g);float t=h1(id),v=h1(id+5.5);
      vec3 straw=mix(vec3(.50,.335,.125),vec3(.62,.44,.19),v),stub=mix(vec3(.40,.31,.185),vec3(.48,.385,.24),v),soil=mix(vec3(.17,.112,.07),vec3(.25,.17,.105),v),green=mix(vec3(.075,.125,.04),vec3(.13,.17,.055),v),ash=mix(vec3(.03,.027,.024),vec3(.07,.058,.048),v);
      vec3 col=t<.36?straw:t<.6?stub:t<.76?soil:t<.92?green:ash;
      bool x=n.x<n.y;float row=sin((x?p.y:p.x)*(t<.5?1500.:1050.));col*=1.+.09*row*smoothstep(.004,.0008,fwidth(p.x));
      col*=.74+.52*fbm(p*26.+t*20.);col*=.86+.28*fbm(w*2.3);col=mix(col,col*vec3(1.12,1.,.82),fbm(w*.8+4.));
      vec2 e=min(l,1.-l)/n*M;float bund=ln(min(e.x,e.y),.0011);col=mix(col,vec3(.13,.13,.06),bund*.75);
      vec2 E=min(f,1.-f)*M;float lane=ln(min(E.x,E.y),.0022);col=mix(col,vec3(.40,.33,.24),lane*.75);
      float cd=abs(fract(p.x/(M*5.))-.5);cd=(.5-cd)*M*5.;col=mix(col,vec3(.1,.12,.055),ln(cd,.0085));float can=ln(cd,.0042);col=mix(col,vec3(.085,.105,.1),can);
      float wet=can;
      float rd=9.;for(int i=0;i<${roads.length};i++)rd=min(rd,sd(w+(vn(w*3.)-.5)*.05,roads[i]));col=mix(col,vec3(.2,.17,.13),ln(rd,.011));col=mix(col,vec3(.085,.083,.08),ln(rd,.0062));
      float tw=0.;for(int i=0;i<${TOWNS.length};i++)tw=max(tw,1.-smoothstep(.35,1.,length(w-towns[i].xy)/(.17*towns[i].z)+(fbm(w*14.)-.5)*.8));
      float R=length(w*vec2(1.,.86)-vec2(.02,.04)),city=1.-smoothstep(.5,.78,R+(fbm(w*7.)-.5)*.42);
      vec3 urb=mix(vec3(.16,.142,.125),vec3(.29,.25,.21),fbm(w*60.));col=mix(col,urb,max(city*.93,tw*.85));
      float rv=9.;vec2 m=w+vec2(fbm(w*2.6)-.5,fbm(w*2.6+8.)-.5)*.17;for(int i=0;i<${segs.length};i++)rv=min(rv,sd(m,segs[i]));
      float wide=.02+.024*fbm(w*3.4);col=mix(col,mix(vec3(.12,.15,.055),col,.35),1.-smoothstep(wide*2.2,wide*5.,rv));col=mix(col,vec3(.42,.36,.27)*(.8+.4*fbm(w*30.)),1.-smoothstep(wide*1.5,wide*2.,rv));
      float river=1.-smoothstep(wide*.85,wide,rv+(fbm(w*18.)-.5)*.012);col=mix(col,vec3(.075,.088,.082),river);wet=max(wet,river);
      float park=1.-smoothstep(.135,.15,length(w-vec2(-.13,-.13)));col=mix(col,vec3(.08,.12,.04)*(.8+.5*fbm(w*50.)),park);
      gl_FragColor=vec4(sqrt(col),1.-wet);}` });
  const bake = (x, z, size, px) => { const t = new T.WebGLRenderTarget(px, px, { generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, anisotropy: 8, depthBuffer: false }); paint.uniforms.box.value.set(x, z, size); pass(paint, t); return t.texture; };
  const wide = bake(OX, OZ, AREA, phone ? 1024 : 2048), near = bake(-.35, 0, 4.6, phone ? 2048 : 3072); R.setRenderTarget(null); paint.dispose();

  // district borders: red = line, green = glow, blue = inside the study area
  const cv = document.createElement("canvas"); cv.width = cv.height = phone ? 1024 : 2048; const x2 = cv.getContext("2d"), px = cv.width / AREA, trace = r => { x2.beginPath(); r.forEach(([x, z], i) => x2[i ? "lineTo" : "moveTo"]((x - OX + AREA / 2) * px, (z - OZ + AREA / 2) * px)); x2.closePath(); };
  x2.fillStyle = "#000"; x2.fillRect(0, 0, cv.width, cv.width); x2.globalCompositeOperation = "lighter"; x2.lineJoin = "round"; D.forEach(d => { trace(d.ring); x2.fillStyle = "#00f"; x2.fill(); }); x2.globalCompositeOperation = "lighten"; [[14, "#001400"], [9, "#002c00"], [5, "#005000"], [1.5, "#ff7000"]].forEach(([w, c]) => { x2.lineWidth = w * cv.width / 2048; x2.strokeStyle = c; D.forEach(d => { trace(d.ring); x2.stroke(); }); });
  const border = new T.CanvasTexture(cv); border.flipY = false; border.anisotropy = 8;

  // ---------- fires: more of them near the city; each is a short burning line across a field ----------
  const fires = [], level = v => clamp((Math.log10(Math.max(v, 1)) - 1.1) / 2.9);
  for (const d of D) {
    const cx = d.ring.reduce((a, p) => a + p[0], 0) / d.ring.length, cz = d.ring.reduce((a, p) => a + p[1], 0) / d.ring.length, xs = d.ring.map(p => p[0]), zs = d.ring.map(p => p[1]), want = d.id === "Lahore" ? 3 : Math.round(lerp(3, 13, clamp(1.35 - Math.hypot(cx, cz) / 3.2)));
    for (let k = 0, n = 0; n < want && k < 400; k++) { const p = [lerp(Math.min(...xs), Math.max(...xs), rnd()), lerp(Math.min(...zs), Math.max(...zs), rnd())]; if (inside(p, d.ring) && Math.hypot(...p) > .8 && riverAt(p) > .1 && fires.every(f => Math.hypot(f.x - p[0], f.z - p[1]) > .16)) { fires.push({ x: p[0], z: p[1], a: rnd() * 6.283, s: .7 + rnd() * .6, v: smoke[d.n].map(level) }); n++; } }
  }
  const FN = 512, fd = new Float32Array(FN * FN * 4); for (const f of fires) for (let j = -3; j <= 3; j++) { const c = [f.x + Math.cos(f.a) * j * .011, f.z + Math.sin(f.a) * j * .011].map((v, i) => (v - (i ? OZ : OX) + AREA / 2) / AREA * FN - .5), ix = Math.round(c[0]), iz = Math.round(c[1]); for (let a = -4; a < 5; a++) for (let b = -4; b < 5; b++) { const X = ix + a, Z = iz + b; if (X < 0 || Z < 0 || X >= FN || Z >= FN) continue; const g = Math.exp(-((X - c[0]) ** 2 + (Z - c[1]) ** 2) / 1.7) * .3 * f.s; for (let s = 0; s < 4; s++) fd[(Z * FN + X) * 4 + s] += g * (.2 + f.v[s]); } }
  const fm = new T.DataTexture(Uint16Array.from(fd, v => T.DataUtils.toHalfFloat(v)), FN, FN, T.RGBAFormat, T.HalfFloatType); fm.minFilter = T.LinearMipmapLinearFilter; fm.magFilter = T.LinearFilter; fm.generateMipmaps = true; fm.needsUpdate = true;

  // ---------- light ----------
  const amb = new T.HemisphereLight(0xffffff, 0x3a2c1c, 1), sun = new T.DirectionalLight(0xffffff, 3); sun.castShadow = true; sun.shadow.mapSize.setScalar(phone ? 1024 : 2048); Object.assign(sun.shadow.camera, { left: -1.7, right: 1.7, top: 1.5, bottom: -1.5, near: .5, far: 14 }); sun.shadow.bias = -.0008; sun.shadow.normalBias = .004; sun.shadow.radius = 2.5; S.add(amb, sun, sun.target);
  const L = { zen: { value: new T.Vector3() }, hor: { value: new T.Vector3() }, sunC: { value: new T.Vector3() }, sunD: { value: new T.Vector3(0, 1, 0) }, si: { value: 1 }, night: { value: 0 }, slot: { value: new T.Vector4(1, 0, 0, 0) }, time: { value: 0 }, eye: { value: new T.Vector3() } };

  const land = new T.MeshLambertMaterial(); land.onBeforeCompile = s => {
    Object.assign(s.uniforms, L, { wide: { value: wide }, near: { value: near }, border: { value: border }, fm: { value: fm } });
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 wp;").replace("#include <begin_vertex>", "#include <begin_vertex>\nwp=(modelMatrix*vec4(position,1.)).xyz;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\nvarying vec3 wp;uniform sampler2D wide,near,border,fm;uniform vec4 slot;uniform vec3 eye;${SKY}`).replace("#include <map_fragment>", `
      vec2 a=(wp.xz-vec2(${OX.toFixed(2)},${OZ.toFixed(2)}))/${AREA.toFixed(1)}+.5,b=(wp.xz-vec2(-.35,0.))/4.6+.5;vec2 ed=smoothstep(0.,.07,min(b,1.-b));vec4 g=mix(texture2D(wide,a),texture2D(near,b),ed.x*ed.y);vec2 ea=smoothstep(0.,.06,min(a,1.-a));float on=ea.x*ea.y;
      vec4 e=texture2D(border,a)*on;vec3 al=mix(vec3(.3,.235,.14),g.rgb*g.rgb,on);al=mix(al*.62,al,.25+.75*e.b);diffuseColor.rgb=al;float wet=(1.-g.a)*on;`)
      .replace("#include <emissivemap_fragment>", `vec3 V=normalize(wp-eye);totalEmissiveRadiance+=wet*sky(reflect(V,vec3(0.,1.,0.)))*(.1+.9*pow(1.+V.y,3.))*.8;
      float far=smoothstep(9.,2.5,length(wp-eye));totalEmissiveRadiance+=vec3(1.,.5,.1)*(e.r*.62+e.g*.17)*mix(.75,.5,night)*(.35+.65*far);
      totalEmissiveRadiance+=vec3(1.,.27,.04)*(textureLod(fm,a,1.).x*.9+textureLod(fm,a,2.6).x*.8)*mix(.12,1.15,night);`);
  };
  const ground = new T.Mesh(new T.PlaneGeometry(70, 70).rotateX(-Math.PI / 2), land); ground.receiveShadow = true; S.add(ground);

  // ---------- buildings, one instanced mesh; windows light up at dusk ----------
  const box = new T.BoxGeometry(1, 1, 1).translate(0, .5, 0), B = [], pal = ["#a89a85", "#94866f", "#b8ac99", "#8a5a45", "#7f6350", "#9f927f", "#776e64", "#c2b8a8", "#8c7f6c"].map(lin), put = (x, z, w, h, d, r, c) => B.push([x, z, w, h, d, r, c || pal[Math.floor(rnd() * pal.length)]]);
  const LM = [-.13, -.13], step = .0215;
  for (let i = -42; i <= 42; i++) for (let j = -42; j <= 42; j++) {
    if (i % 9 === 0 || j % 11 === 0 || rnd() < .04) continue; const a = .32, u = i * step, v = j * step, x = u * Math.cos(a) - v * Math.sin(a), z = u * Math.sin(a) + v * Math.cos(a), q = Math.hypot(x, z * .86);
    if (q > .8 || rnd() < (q - .34) * 1.9 || Math.hypot(x - LM[0], z - LM[1]) < .165 || riverAt([x, z]) < .085) continue;
    const tall = rnd() < .012 * (1 - q) && q > .12, h = tall ? .04 + rnd() * .035 : .008 + rnd() * .021 * (1.35 - q); put(x + (rnd() - .5) * .006, z + (rnd() - .5) * .006, step * (tall ? .6 : .68 + rnd() * .3), h, step * (tall ? .6 : .68 + rnd() * .3), a);
    if (!tall && rnd() < .45) put(x + (rnd() - .5) * .01, z + (rnd() - .5) * .01, step * .3, h + .006 + rnd() * .006, step * .26, a);
  }
  for (const [x, z, s] of TOWNS) for (let k = 0; k < 90 * s; k++) { const a = rnd() * 6.283, r = Math.sqrt(rnd()) * .13 * s; put(x + Math.cos(a) * r, z + Math.sin(a) * r, .014 + rnd() * .014, .008 + rnd() * .022, .014 + rnd() * .014, .3); }
  const spots = []; for (let k = 0; k < 420 && spots.length < 150; k++) { const x = -3.6 + rnd() * 5.4, z = -2.5 + rnd() * 4.6; if (Math.hypot(x, z) < .9 || riverAt([x, z]) < .12 || TOWNS.some(t => Math.hypot(t[0] - x, t[1] - z) < .2)) continue; spots.push([x, z]); const n = 5 + rnd() * 12; for (let i = 0; i < n; i++) put(x + (rnd() - .5) * .08, z + (rnd() - .5) * .08, .009 + rnd() * .009, .006 + rnd() * .008, .009 + rnd() * .009, rnd() * .6); }
  const bm = new T.MeshLambertMaterial(); bm.onBeforeCompile = s => {
    s.uniforms.night = L.night; s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 lp,ln;varying float sd;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvec3 sc=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz));lp=position*sc;ln=normal;sd=fract(instanceMatrix[3].x*917.3+instanceMatrix[3].z*431.7);");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\nvarying vec3 lp,ln;varying float sd;uniform float night;${NOISE}`).replace("#include <emissivemap_fragment>", `if(abs(ln.y)<.5){vec2 w=vec2(abs(ln.x)>.5?lp.z:lp.x,lp.y)/vec2(.0036,.0048);vec2 c=floor(w),f=fract(w);float fw=clamp(1.3-max(fwidth(w.x),fwidth(w.y))*1.5,0.,1.);float pane=step(.25,f.x)*step(f.x,.75)*step(.3,f.y)*step(f.y,.78);float lit=step(.6,h1(c+sd*91.));
      diffuseColor.rgb*=mix(1.,1.-.45*pane,fw);totalEmissiveRadiance+=vec3(1.,.56,.2)*night*lit*mix(.17,pane,fw)*1.7;}else diffuseColor.rgb*=.92+.16*sd;`);
  };
  const m4 = new T.Matrix4(), q4 = new T.Quaternion(), up = new T.Vector3(0, 1, 0), v3 = new T.Vector3(), s3 = new T.Vector3(); const city = new T.InstancedMesh(box, bm, B.length); B.forEach(([x, z, w, h, d, r, c], i) => { city.setMatrixAt(i, m4.compose(v3.set(x, 0, z), q4.setFromAxisAngle(up, -r), s3.set(w, h, d))); city.setColorAt(i, c); }); city.castShadow = city.receiveShadow = true; city.frustumCulled = false; S.add(city);

  // ---------- Badshahi Mosque and Minar-e-Pakistan, larger than life so they can be recognised ----------
  const lm = new T.Group(); lm.position.set(LM[0], 0, LM[1]); lm.rotation.y = -.32; S.add(lm);
  const mat = (c, e = 0) => { const m = new T.MeshLambertMaterial({ color: lin(c), emissive: lin("#ff9d45") }); m.userData.glow = e; return m; }, red = mat("#a4513a", .07), dark = mat("#7c3a2a", .03), marble = mat("#f1ebdf", .2), pave = mat("#b48a70", .04), concrete = mat("#e4ddcf", .24), gold = mat("#f3b21b", .5), mats = [red, dark, marble, pave, concrete, gold];
  const add = (g, m, x, y, z) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; lm.add(o); return o; }, bx = (w, h, d, m, x, y, z) => add(new T.BoxGeometry(w, h, d), m, x, y + h / 2, z), lathe = (P, m, x, y, z, n = 24) => add(new T.LatheGeometry(P.map(p => new T.Vector2(...p)), n), m, x, y, z);
  const dome = s => [[0, 0], [.72, 0], [.78, .06], [.9, .22], [1, .45], [1.02, .68], [.95, .95], [.78, 1.22], [.52, 1.45], [.24, 1.62], [.08, 1.74], [.05, 1.95], [0, 2.1]].map(p => [p[0] * s, p[1] * s]);
  { const x = -.035, z = 0; bx(.17, .008, .17, dark, x, 0, z); bx(.156, .003, .156, pave, x, .008, z); [[0, -.081, .162, .008], [0, .081, .162, .008]].forEach(w => bx(w[2], .022, w[3], red, x + w[0], .008, z + w[1])); [-.081, .081].forEach(k => bx(.008, .022, .162, red, x + k, .008, z));
    bx(.036, .04, .118, red, x - .058, .008, z); bx(.04, .058, .034, red, x - .056, .008, z); bx(.003, .04, .02, marble, x - .0355, .012, z); [-.042, .042].forEach(k => { bx(.003, .026, .015, marble, x - .0395, .01, z + k); bx(.003, .026, .009, marble, x - .0395, .01, z + k * .58); });
    [[0, .021, .066], [-.041, .016, .048], [.041, .016, .048]].forEach(([k, r, y]) => { add(new T.CylinderGeometry(r * .74, r * .74, r * .5, 24), marble, x - .06, y + r * .1, z + k); lathe(dome(r), marble, x - .06, y + r * .3, z + k, 28); });
    [[-1, -1], [-1, 1], [1, -1], [1, 1]].forEach(([a, b]) => { const X = x + a * .083, Z = z + b * .083; lathe([[0, 0], [.0092, 0], [.0088, .05], [.0105, .052], [.0105, .056], [.0082, .058], [.0076, .104], [.0096, .106], [.0096, .11], [.007, .112], [.0064, .15], [.0092, .153], [.0092, .157], [0, .157]], red, X, 0, Z, 8); add(new T.CylinderGeometry(.0052, .0052, .013, 8), marble, X, .1635, Z); lathe(dome(.0068), marble, X, .169, Z, 12); [[-1, 0], [1, 0], [0, -1], [0, 1]].forEach(([p, q]) => bx(.012, .036, .012, red, x + a * .083, 0, z + b * .083)); });
    bx(.02, .044, .04, red, x + .083, .008, z); bx(.004, .03, .016, marble, x + .0925, .01, z); [-1, 1].forEach(k => lathe(dome(.004), marble, x + .083, .052, z + k * .015, 10)); }
  { const x = .1, z = .035; [[.05, .058, .005, 0], [.042, .046, .006, .005], [.034, .037, .006, .011]].forEach(([a, b, h, y]) => add(new T.CylinderGeometry(a, b, h, 40), concrete, x, y + h / 2, z));
    for (let k = 0; k < 10; k++) { const a = k * .62832, g = new T.BufferGeometry(), p = [], P = (r, y, t) => [Math.cos(a + t) * r, y, Math.sin(a + t) * r], A = P(.03, .015, -.2), C = P(.03, .015, .2), top = P(.0125, .075, 0), back = P(.012, .02, 0); [[A, top, C], [C, top, back], [back, top, A]].forEach(t => t.forEach(v => p.push(...v))); g.setAttribute("position", new T.Float32BufferAttribute(p, 3)); g.computeVertexNormals(); const o = add(g, concrete, x, 0, z); o.material = concrete; }
    lathe([[0, 0], [.0165, 0], [.0142, .05], [.0116, .11], [.0094, .19], [.0082, .27], [.0086, .285], [.0165, .292], [.0165, .299], [.0098, .301], [.0092, .318], [.014, .321], [.014, .326], [.0074, .328], [.0068, .344], [0, .344]], concrete, x, .015, z, 20); lathe(dome(.0085), gold, x, .357, z, 20); }
  concrete.side = T.DoubleSide;

  // ---------- trees ----------
  const leaf = new T.IcosahedronGeometry(1, 1), lp = leaf.attributes.position; for (let i = 0; i < lp.count; i++) { const k = 1 + .22 * Math.sin(lp.getX(i) * 7 + lp.getY(i) * 5 + lp.getZ(i) * 9); lp.setXYZ(i, lp.getX(i) * k, lp.getY(i) * k * 1.12 + .9, lp.getZ(i) * k); } leaf.computeVertexNormals();
  const TR = [], tree = (x, z, s) => TR.push([x, z, s * (.7 + rnd() * .7)]); for (let k = 0; k < 130; k++) { const a = rnd() * 6.283, r = .115 + rnd() * .04; tree(LM[0] + Math.cos(a) * r, LM[1] + Math.sin(a) * r, .0056); }
  spots.forEach(([x, z]) => { for (let i = 0; i < 9; i++) tree(x + (rnd() - .5) * .14, z + (rnd() - .5) * .14, .0065); }); ROADS.forEach(([a, b]) => { const n = Math.hypot(b[0] - a[0], b[1] - a[1]) / .028; for (let i = 0; i < n; i++) { const t = i / n, x = lerp(a[0], b[0], t), z = lerp(a[1], b[1], t); if (Math.hypot(x, z) > .55 && rnd() < .6) tree(x + (rnd() - .5) * .07, z + (rnd() - .5) * .07, .006); } });
  for (let k = 0; k < (phone ? 700 : 1700); k++) { const x = -3.4 + rnd() * 5, z = -2.4 + rnd() * 4.4, d = riverAt([x, z]); if (Math.hypot(x, z) < .5 || d < .075 || (d > .2 && rnd() < .55)) continue; const n = 1 + rnd() * 3; for (let i = 0; i < n; i++) tree(x + (rnd() - .5) * .04, z + (rnd() - .5) * .04, .0062); }
  const trees = new T.InstancedMesh(leaf, new T.MeshLambertMaterial(), TR.length), gc = [lin("#4c5a2c"), lin("#3d4d26"), lin("#5f6a33"), lin("#34431f")]; TR.forEach(([x, z, s], i) => { trees.setMatrixAt(i, m4.compose(v3.set(x, 0, z), q4.setFromAxisAngle(up, i), s3.set(s, s * 1.15, s))); trees.setColorAt(i, gc[i % 4]); }); trees.castShadow = true; trees.frustumCulled = false; S.add(trees);

  // ---------- flames: camera-facing cards along each burning line ----------
  const PER = 9, fg = new T.InstancedBufferGeometry(); fg.setAttribute("position", new T.Float32BufferAttribute([-.5, 0, 0, .5, 0, 0, .5, 1, 0, -.5, 1, 0], 3)); fg.setIndex([0, 1, 2, 0, 2, 3]); const fo = [], fr = []; fires.forEach(f => { for (let j = 0; j < PER; j++) { const t = (j / (PER - 1) - .5) * .085 * f.s; fo.push(f.x + Math.cos(f.a) * t + (rnd() - .5) * .006, 0, f.z + Math.sin(f.a) * t + (rnd() - .5) * .006); fr.push(rnd(), (.6 + rnd() * .8) * f.s); } }); fg.setAttribute("o", new T.InstancedBufferAttribute(new Float32Array(fo), 3)); fg.setAttribute("r", new T.InstancedBufferAttribute(new Float32Array(fr), 2)); fg.instanceCount = fo.length / 3;
  const flames = new T.Mesh(fg, new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, uniforms: L, vertexShader: `attribute vec3 o;attribute vec2 r;varying vec2 u;varying float s;void main(){u=vec2(position.x+.5,position.y);s=r.x;vec3 x=vec3(viewMatrix[0][0],viewMatrix[1][0],viewMatrix[2][0]);vec3 p=o+x*position.x*.022*r.y+vec3(0.,position.y*.0185*r.y,0.);gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`,
    fragmentShader: `uniform float time,night;varying vec2 u;varying float s;${NOISE} void main(){float n=fbm(vec2(u.x*3.+s*40.,u.y*2.4-time*1.7+s*9.));float w=abs(u.x-.5+(n-.47)*.4*u.y)*2.;float f=(1.-u.y)*1.2-w*(.95+.5*u.y)+(n-.45)*.9;f=smoothstep(.05,.75,f)*smoothstep(0.,.06,u.y+.03);gl_FragColor=vec4(mix(vec3(1.,.07,.004),vec3(1.,.27,.035),f)*f*mix(1.7,4.6,night),1.);}` })); flames.frustumCulled = false; S.add(flames);

  // ---------- smoke volume ----------
  const NN = 48, nz = new Uint8Array(NN ** 3), oct = [4, 8, 16].map(n => ({ n, g: Float32Array.from({ length: n ** 3 }, rnd) })); { let i = 0; const sm = t => t * t * (3 - 2 * t); for (let z = 0; z < NN; z++) for (let y = 0; y < NN; y++) for (let x = 0; x < NN; x++) { let s = 0, a = .56; for (const { n, g } of oct) { const X = x * n / NN, Y = y * n / NN, Z = z * n / NN, x0 = X | 0, y0 = Y | 0, z0 = Z | 0, u = sm(X - x0), v = sm(Y - y0), w = sm(Z - z0), x1 = (x0 + 1) % n, y1 = (y0 + 1) % n * n, z1 = (z0 + 1) % n * n * n, ya = y0 * n, za = z0 * n * n; s += a * lerp(lerp(lerp(g[za + ya + x0], g[za + ya + x1], u), lerp(g[za + y1 + x0], g[za + y1 + x1], u), v), lerp(lerp(g[z1 + ya + x0], g[z1 + ya + x1], u), lerp(g[z1 + y1 + x0], g[z1 + y1 + x1], u), v), w); a *= .5; } nz[i++] = clamp(s) * 255; } }
  const n3 = new T.Data3DTexture(nz, NN, NN, NN); n3.format = T.RedFormat; n3.minFilter = n3.magFilter = T.LinearFilter; n3.wrapS = n3.wrapT = n3.wrapR = T.RepeatWrapping; n3.unpackAlignment = 1; n3.needsUpdate = true;
  const rt = (o = {}) => new T.WebGLRenderTarget(4, 4, { type: T.HalfFloatType, depthBuffer: false, ...o }), main = rt({ depthBuffer: true, samples: phone ? 2 : 4 }), vol = rt(), past = [rt(), rt()], full = rt(), mips = [0, 1, 2, 3, 4].map(() => rt()), ups = [0, 1, 2, 3].map(() => rt()); main.depthTexture = new T.DepthTexture(4, 4, T.UnsignedIntType);
  const V = { ...L, tDepth: { value: main.depthTexture }, invP: { value: cam.projectionMatrixInverse }, invV: { value: cam.matrixWorld }, amb: { value: new T.Vector3() }, mixh: { value: 1 }, run: { value: 1 }, hug: { value: .1 }, turn: { value: 0 } }, fsq = (u, f) => new T.ShaderMaterial({ uniforms: u, vertexShader: FULL, fragmentShader: f, depthTest: false, depthWrite: false });
  const STEPS = phone ? 22 : 34, volM = fsq({ ...V, fm: { value: fm }, n3: { value: n3 } }, `precision highp sampler3D;${RAY}${SKY}uniform sampler2D fm;uniform sampler3D n3;uniform vec4 slot;uniform vec3 amb;uniform float time,mixh,run,hug,turn;
    const vec2 W=vec2(.93,.37); // the wind blows from the north-west fields towards the city
    float base(vec3 p){float k=p.y/mixh,l=1.+3.6*sqrt(clamp(k,0.,1.));vec2 q=p.xz-W*run*pow(k,.8);float s=dot(textureLod(fm,(q-vec2(${OX.toFixed(2)},${OZ.toFixed(2)}))/${AREA.toFixed(1)}+.5,l),slot);
      s*=exp2(l*1.25)*exp(-k*2.1)*(1.-smoothstep(.8,1.25,k));vec2 c=p.xz-vec2(-.25,-.1);c=vec2(dot(c,W),dot(c,vec2(-W.y,W.x)));float h=exp(-dot(c*vec2(.62,1.),c*vec2(.62,1.))*.95)*exp(-p.y/(.13+.14*mixh));return s*1.8+h*hug*1.15;}
    float dens(vec3 p){float b=base(p);if(b<.004)return 0.;vec3 f=p*vec3(1.,1.35,1.)-vec3(W.x,.25,W.y)*time*.022;float n=texture(n3,f*1.5).r*.62+texture(n3,f*4.3+.3).r*.38;return b*smoothstep(.36,.72,n+.1*min(b,1.))*1.5;}
    void main(){vec3 rd=far(uv0);float L=length(rd);rd/=L;float end=min(reach(uv0),17.),top=min(mixh*1.25+.15,2.4),a=0.;
      if(eye.y>top){if(rd.y>=-.001){gl_FragColor=vec4(0,0,0,1);return;}a=(top-eye.y)/rd.y;}else if(rd.y>.001)end=min(end,(top-eye.y)/rd.y);
      if(a>=end){gl_FragColor=vec4(0,0,0,1);return;}
      float j=fract(sin(dot(gl_FragCoord.xy+turn*61.7,vec2(12.9898,78.233)))*43758.5453),T=1.,m=dot(rd,sunD);vec3 C=vec3(0.);
      float ph=.32+.85*(1.-.42)/pow(1.+.42-1.3*m,1.5)*.55;float prev=a;
      for(int i=0;i<${STEPS};i++){float u=(float(i)+j)/float(${STEPS});float t=a+(end-a)*u*mix(1.,u,.45);float dt=max(t-prev,.001);prev=t;vec3 p=eye+rd*t;float d=dens(p)*smoothstep(7.5,2.8,t);if(d<.002)continue;
        float sh=exp(-(base(p+sunD*.09)+base(p+sunD*.24)*1.6)*.85);vec3 glow=vec3(1.,.3,.06)*textureLod(fm,(p.xz-vec2(${OX.toFixed(2)},${OZ.toFixed(2)}))/${AREA.toFixed(1)}+.5,2.2).x*exp(-p.y*13.)*mix(.8,5.,night);
        vec3 li=sunC*si*.36*ph*(sh*.9+.08)+amb*vec3(.86,.78,.68)+glow+vec3(1.,.5,.2)*night*.16*exp(-dot(p.xz,p.xz)*3.2)*exp(-p.y*7.);
        float x=exp(-d*dt*2.1);C+=T*(1.-x)*li*vec3(.78,.73,.68);T*=x;if(T<.03)break;}
      gl_FragColor=vec4(C,T);}`);
  const keepM = fsq({ a: { value: null }, b: { value: null }, k: { value: 1 } }, `uniform sampler2D a,b;uniform float k;varying vec2 uv0;void main(){gl_FragColor=mix(texture2D(a,uv0),texture2D(b,uv0),k);}`);
  const joinM = fsq({ ...V, tMain: { value: main.texture }, tVol: { value: vol.texture }, vp: { value: new T.Vector2() } }, `#define DISC ${phone ? "0." : "1."}\n${RAY}${SKY}${NOISE}uniform sampler2D tMain,tVol;uniform vec2 vp;void main(){vec3 rd=normalize(far(uv0));float d=reach(uv0);vec3 s=sky(rd),c=texture2D(tMain,uv0).rgb;
      if(d>9e3){c=mix(sky(normalize(vec3(rd.x,.015,rd.z)))*.92,s,smoothstep(-.004,.05,rd.y));float d2=dot(rd,sunD);c+=sunC*vec3(1.,.8,.7)*si*1.5*DISC*smoothstep(.99984,.9999,d2);}
      else{float f=1.-exp(-pow(d*.082,1.9));c=mix(c,sky(normalize(vec3(rd.x,.015,rd.z)))*.92,f);}
      vec4 v=texture2D(tVol,uv0)*.28;v+=.18*(texture2D(tVol,uv0+vec2(1.1,.4)*vp)+texture2D(tVol,uv0+vec2(-.4,1.1)*vp)+texture2D(tVol,uv0+vec2(-1.1,-.4)*vp)+texture2D(tVol,uv0+vec2(.4,-1.1)*vp));gl_FragColor=vec4(c*v.a+v.rgb,1.);}`);
  const downM = fsq({ t: { value: null }, p: { value: new T.Vector2() }, first: { value: 0 } }, `uniform sampler2D t;uniform vec2 p;uniform float first;varying vec2 uv0;void main(){vec3 c=.25*(texture2D(t,uv0+p).rgb+texture2D(t,uv0-p).rgb+texture2D(t,uv0+vec2(p.x,-p.y)).rgb+texture2D(t,uv0+vec2(-p.x,p.y)).rgb);if(first>.5){c=min(c,vec3(9.));float l=max(c.r,max(c.g,c.b));c*=smoothstep(.75,1.7,l);}gl_FragColor=vec4(c,1.);}`);
  const upM = fsq({ a: { value: null }, b: { value: null }, p: { value: new T.Vector2() } }, `uniform sampler2D a,b;uniform vec2 p;varying vec2 uv0;void main(){vec3 c=texture2D(b,uv0).rgb*.28;c+=.18*(texture2D(b,uv0+p).rgb+texture2D(b,uv0-p).rgb+texture2D(b,uv0+vec2(p.x,-p.y)).rgb+texture2D(b,uv0+vec2(-p.x,p.y)).rgb);gl_FragColor=vec4(texture2D(a,uv0).rgb+c,1.);}`);
  const endM = fsq({ t: { value: full.texture }, g: { value: ups[0].texture }, ex: { value: 1 }, time: L.time }, `uniform sampler2D t,g;uniform float ex,time;varying vec2 uv0;
    vec3 film(vec3 x){x=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777)*x;x=(x*(x+.0245786)-.000090537)/(x*(.983729*x+.432951)+.238081);return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*x,0.,1.);}
    void main(){vec3 c=texture2D(t,uv0).rgb+texture2D(g,uv0).rgb*.2;c=film(c*ex*1.55);float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,1.06);vec2 q=uv0-.5;c*=1.-dot(q,q)*.42;c=mix(c*12.92,1.055*pow(max(c,1e-5),vec3(1./2.4))-.055,step(.0031308,c));
      c+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233))+fract(time)*7.)*43758.5453)-.5)*.014;gl_FragColor=vec4(c,1.);}`);

  // ---------- size, pose, loop ----------
  let w = 0, h = 0, small = false, quality = phone ? .8 : 1, shown = null, on = true, last = 0, t = 0, dirty = true, slow = 0, cnt = 0, mx = 0, my = 0, sx = 0, sy = 0, lastH = -1, fresh = true, flip = 0;
  function size() {
    w = stage.clientWidth; h = stage.clientHeight; if (!w || !h) return; small = w < 900; const pr = Math.min(devicePixelRatio, 1.5) * quality; R.setPixelRatio(pr); R.setSize(w, h, false); const W = Math.max(8, Math.round(w * pr)), H = Math.max(8, Math.round(h * pr)); cam.aspect = w / h;
    main.setSize(W, H); full.setSize(W, H); const k = Math.min(1, Math.sqrt((phone ? 90e3 : 230e3) * quality / (W * H)) ), vw = Math.round(W * k), vh = Math.round(H * k); [vol, ...past].forEach(q => q.setSize(vw, vh)); fresh = true; joinM.uniforms.vp.value.set(1 / vw, 1 / vh); mips.forEach((m, i) => { const a = Math.max(2, W >> i + 1), b = Math.max(2, H >> i + 1); m.setSize(a, b); if (i < 4) ups[i].setSize(a, b); }); dirty = true;
  }
  const dir = (az, el) => { const a = az * Math.PI / 180, e = el * Math.PI / 180; return [Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)]; };
  function pose(x) {
    const k = mixKeys(KEYS, x), v = mixKeys(VIEW, x), s = clamp((x - 9.5) / 3, 0, 3), j = Math.min(2, Math.floor(s)), f = s - j;
    L.zen.value.set(...k.zen); L.hor.value.set(...k.hor); L.sunC.value.set(...k.sun); L.sunD.value.set(...dir(k.az, k.el)); L.si.value = k.si; L.night.value = k.night; L.slot.value.set(0, 0, 0, 0).setComponent(j, 1 - f); L.slot.value.setComponent(j + 1, f);
    V.amb.value.set(...k.amb); V.mixh.value = k.mix; V.run.value = k.run; V.hug.value = lerp(ratios[j], ratios[j + 1], f) / 6.7 * .62; endM.uniforms.ex.value = k.ex;
    sun.color.setRGB(...k.sun, T.LinearSRGBColorSpace); sun.intensity = k.si; sun.position.copy(L.sunD.value).multiplyScalar(7).add(sun.target.position); amb.color.setRGB(...k.amb.map(c => c * 1.9), T.LinearSRGBColorSpace); amb.groundColor.setRGB(...k.amb.map((c, i) => c * [.75, .6, .42][i]), T.LinearSRGBColorSpace); amb.intensity = 1.7; mats.forEach(m => m.emissiveIntensity = m.userData.glow * k.night * 3.4);
    const [a, b, c] = dir(v.az + sx * 3 + (still ? 0 : Math.sin(t * .06) * 1.6), v.el + sy * 1.4), r = v.d * (small ? 1.25 : 1); cam.position.set(a * r, v.y + b * r, c * r); cam.lookAt(0, v.y, 0); small ? cam.setViewOffset(w, h, 0, -h * .2, w, h) : cam.setViewOffset(w, h, -w * .2, -h * .1, w, h); cam.updateMatrixWorld(); L.eye.value.copy(cam.position);
    if (Math.abs(x - lastH) > .01) { R.shadowMap.needsUpdate = true; lastH = x; } onHour(x);
  }
  const el = LABELS.map(([n, x, z, y]) => { const e = document.createElement("span"); e.textContent = n; if (n === "Lahore") e.className = "home"; labels.append(e); return { e, p: new T.Vector3(x, y, z), n }; });
  function tags() { const used = []; for (const { e, p, n } of el) { v3.copy(p).project(cam); const X = (v3.x * .5 + .5) * w, Y = (.5 - v3.y * .5) * h, ok = v3.z < 1 && Y > 60 && Y < h - 70 && X < w - 60 && (small ? Y > h * .5 && X > 40 && n === "Lahore" : X > w * .5) && used.every(q => Math.abs(q[0] - X) > 96 || Math.abs(q[1] - Y) > 44); if (ok) used.push([X, Y]); e.style.opacity = ok ? 1 : 0; if (ok) e.style.transform = `translate(${X.toFixed(1)}px,${Y.toFixed(1)}px) translate(-50%,-100%)`; } }
  function frame() {
    pose(shown); L.time.value = 20 + t; R.info.reset(); R.setRenderTarget(main); R.render(S, cam); const n = still ? 14 : 1, moving = Math.abs(shown - hour()) > .02; for (let i = 0; i < n; i++) { V.turn.value = (V.turn.value + .61803) % 1; pass(volM, vol); keepM.uniforms.a.value = past[flip].texture; keepM.uniforms.b.value = vol.texture; keepM.uniforms.k.value = fresh ? 1 : still ? 1 / (i + 1) : moving ? .3 : .07; flip ^= 1; pass(keepM, past[flip]); fresh = still && i === n - 1; } joinM.uniforms.tVol.value = past[flip].texture; pass(joinM, full);
    let src = full; mips.forEach((m, i) => { downM.uniforms.t.value = src.texture; downM.uniforms.p.value.set(.5 / src.width, .5 / src.height).multiplyScalar(i ? 2 : 1); downM.uniforms.first.value = i ? 0 : 1; pass(downM, m); src = m; });
    for (let i = 3; i >= 0; i--) { upM.uniforms.a.value = mips[i].texture; upM.uniforms.b.value = src.texture; upM.uniforms.p.value.set(1 / src.width, 1 / src.height); pass(upM, ups[i]); src = ups[i]; } pass(endM, null); tags();
  }
  function draw(ms) {
    if (!on) return; requestAnimationFrame(draw); const raw = ms - last, dt = Math.min(.05, raw / 1000 || 0); last = ms; const to = hour(); if (shown === null) shown = to; else if (still) { if (shown !== to) { shown = to; dirty = true; } } else shown += (to - shown) * (1 - Math.exp(-dt * 6));
    if (still && !dirty) return; dirty = false; if (!still) { t += dt; sx += (mx - sx) * dt * 2.5; sy += (my - sy) * dt * 2.5; }
    frame(); if (!still && raw < 400 && ++cnt > 20) { slow = slow * .94 + raw * .06; if (cnt > 70 && slow > 25 && quality > .5) { quality = Math.max(.5, quality * .84); cnt = 0; slow = 0; size(); } }
  }
  const run = v => { if (v && !on) { on = true; last = performance.now(); requestAnimationFrame(draw); } else if (!v) on = false; }; let seen = true;
  new IntersectionObserver(([x]) => { seen = x.isIntersecting; run(seen && !document.hidden); }).observe(stage); document.addEventListener("visibilitychange", () => run(seen && !document.hidden)); new ResizeObserver(size).observe(stage); size();
  if (!still) addEventListener("pointermove", e => { mx = e.clientX / innerWidth * 2 - 1; my = e.clientY / innerHeight * 2 - 1; }, { passive: true });
  canvas.addEventListener("webglcontextlost", () => { on = false; stage.classList.add("still"); });
  shown = hour(); frame(); stage.classList.add("ready"); if (gl.getError()) console.warn("WebGL reported an error on the first frame"); requestAnimationFrame(draw);
  return { info: () => ({ quality, ms: slow, calls: R.info.render.calls, tris: R.info.render.triangles, buildings: B.length, trees: TR.length, fires: fires.length }) };
}
