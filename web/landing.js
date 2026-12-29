// Landing page: a 3D model of the 22 districts. Heights are the smoke one field sends to Lahore in each time slot (same numbers as the planner).
import * as T from "three";
const $ = s => document.querySelector(s), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, t) => a + (b - a) * t;
const still = matchMedia("(prefers-reduced-motion:reduce)").matches, day = $("#day"), stage = $("#stage");
const onScroll = () => $("header").classList.toggle("on", scrollY > day.offsetHeight - 90); addEventListener("scroll", onScroll, { passive: true }); onScroll();

const D = await fetch("/api/public").then(r => r.json()).catch(() => null);
if (D) { evidence(D.evidence); try { scene(D); } catch (e) { console.warn("3D is not available:", e.message); stage.classList.add("still"); clockOnly(); } } else stage.classList.add("still");

function hourNow() {                      // one screen of scrolling per time slot; text k is centred when its slot is reached
  const p = clamp((scrollY - day.offsetTop) / innerHeight, 0, 4), at = [7, 9.5, 12.5, 15.5, 18.5], i = Math.min(3, Math.floor(p)); return lerp(at[i], at[i + 1], p - i);
}
function clock(h) { const m = Math.round(h * 4) * 15, H = Math.floor(m / 60), t = (h - 7) / 11.5; $("#hour").textContent = `${(H + 11) % 12 + 1}:${String(m % 60).padStart(2, "0")} ${H < 12 ? "am" : "pm"}`; const s = $("#sun"); s.setAttribute("cx", (1 - t) ** 2 * 4 + 2 * t * (1 - t) * 110 + t * t * 216); s.setAttribute("cy", (1 - t) ** 2 * 22 - 2 * t * (1 - t) * 14 + t * t * 22); }
function clockOnly() { const f = () => clock(hourNow()); addEventListener("scroll", f, { passive: true }); f(); }

function scene({ geo, names, smoke }) {
  const R = new T.WebGLRenderer({ canvas: $("#scene"), antialias: true, alpha: true, powerPreference: "high-performance" }); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.outputColorSpace = T.SRGBColorSpace;
  const S = new T.Scene(), cam = new T.PerspectiveCamera(32, 1, .1, 100), K = 2.3, C = Math.cos(31 * Math.PI / 180), XZ = ([lo, la]) => [(lo - 74.34) * C * K, (la - 31.55) * K];
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const amb = new T.HemisphereLight(0xffffff, 0x8a7a5c, 1.5), sun = new T.DirectionalLight(0xfff1d0, 3); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); Object.assign(sun.shadow.camera, { left: -9, right: 6, top: 8, bottom: -9, near: 1, far: 40 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; S.add(amb, sun, sun.target); sun.target.position.set(-2, 0, 2);

  // districts, with straw standing on them
  const level = v => .1 + .5 * clamp((Math.log10(Math.max(v, 1)) - .6) / 3) ** 1.6 * 2.2, low = new T.Color("#d9ba74"), high = new T.Color("#6d4a34"), plates = [], fires = [];
  const stalk = new T.ConeGeometry(.012, .11, 4); stalk.translate(0, .055, 0); const straw = new T.MeshLambertMaterial({ color: "#d3a53f" }), m4 = new T.Matrix4(), q = new T.Quaternion(), e = new T.Euler();
  const inside = (p, r) => { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > p[1]) !== (r[j][1] > p[1]) && p[0] < (r[j][0] - r[i][0]) * (p[1] - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) c = !c; return c; };
  geo.features.forEach(f => {
    const n = names.indexOf(f.id), raw = f.geometry.coordinates[0].map(XZ), cx = raw.reduce((a, p) => a + p[0], 0) / raw.length, cy = raw.reduce((a, p) => a + p[1], 0) / raw.length, r = raw.map(([x, y]) => { const l = Math.hypot(x - cx, y - cy) || 1; return [x - (x - cx) / l * .022, y - (y - cy) / l * .022]; });
    const g = new T.ExtrudeGeometry(new T.Shape(r.map(p => new T.Vector2(...p))), { depth: 1, bevelEnabled: false }); g.rotateX(-Math.PI / 2);
    const mat = new T.MeshLambertMaterial({ color: low }), mesh = new T.Mesh(g, mat); mesh.castShadow = mesh.receiveShadow = true; S.add(mesh);
    const xs = r.map(p => p[0]), ys = r.map(p => p[1]), box = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)], pts = [], want = f.id === "Lahore" ? 40 : Math.round(60 + 70 * (box[1] - box[0]) * (box[3] - box[2]));
    for (let k = 0; pts.length < want && k < want * 8; k++) { const p = [lerp(box[0], box[1], rnd()), lerp(box[2], box[3], rnd())]; if (inside(p, r) && Math.hypot(...p) > .42) pts.push(p); }
    const I = new T.InstancedMesh(stalk, straw, pts.length); pts.forEach((p, i) => { q.setFromEuler(e.set((rnd() - .5) * .5, rnd() * 6, (rnd() - .5) * .5)); const s = .7 + rnd() * .7; I.setMatrixAt(i, m4.compose(new T.Vector3(p[0], 0, -p[1]), q, new T.Vector3(s, s, s))); }); S.add(I);
    plates.push({ mesh, mat, I, v: smoke[n].map(level), c: smoke[n].map(v => clamp((Math.log10(Math.max(v, 1)) - .6) / 3)) });
    const near = clamp(1.25 - Math.hypot(cx, cy) / 5, .12, 1); for (let k = 0; k < Math.round(9 * near) && k < pts.length; k++) fires.push([...pts[Math.floor(rnd() * pts.length)], plates.length - 1]);
  });

  // Lahore: rooftops and the Minar-e-Pakistan
  const city = new T.Group(), wall = new T.MeshLambertMaterial({ color: "#f6f2e8" }), brick = new T.MeshLambertMaterial({ color: "#b5664a" }), add = (g, m, x, y, z) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; city.add(o); return o; };
  for (let k = 0; k < 70; k++) { const a = rnd() * 6.283, d = .13 + rnd() * .3, h = .04 + rnd() * .13 * (1.2 - d * 2), w = .035 + rnd() * .04; add(new T.BoxGeometry(w, h, w), rnd() < .3 ? brick : wall, Math.cos(a) * d, h / 2, Math.sin(a) * d); }
  [[.13, .15, .03, .015], [.1, .12, .03, .045]].forEach(([a, b, h, y]) => add(new T.CylinderGeometry(a, b, h, 10), wall, 0, y, 0)); for (let k = 0; k < 10; k++) { const a = k * .6283, o = add(new T.ConeGeometry(.026, .12, 4), wall, Math.cos(a) * .062, .11, Math.sin(a) * .062); o.rotation.set(Math.sin(a) * .35, 0, -Math.cos(a) * .35); }
  add(new T.CylinderGeometry(.02, .044, .56, 12), wall, 0, .34, 0); add(new T.CylinderGeometry(.036, .026, .035, 12), wall, 0, .62, 0); add(new T.CylinderGeometry(.021, .021, .06, 12), wall, 0, .66, 0); add(new T.SphereGeometry(.03, 14, 10), new T.MeshLambertMaterial({ color: "#f3b21b" }), 0, .7, 0); S.add(city);

  // flames
  const flame = new T.InstancedMesh(new T.ConeGeometry(.03, .12, 6).translate(0, .06, 0), new T.MeshBasicMaterial({ color: "#f2741b" }), fires.length); S.add(flame);

  // smoke: every puff starts at a fire. At midday it climbs and thins; in the evening it stays low and drifts to the city.
  const N = innerWidth < 900 ? 1100 : 2200, o = new Float32Array(N * 3), a = new Float32Array(N * 4); for (let i = 0; i < N; i++) { const f = fires[i % fires.length]; o.set([f[0], f[2], -f[1]], i * 3); a.set([rnd(), rnd() - .5, rnd() - .5, .6 + rnd() * .8], i * 4); }
  const pg = new T.BufferGeometry(); pg.setAttribute("position", new T.BufferAttribute(o, 3)); pg.setAttribute("a", new T.BufferAttribute(a, 4)); pg.boundingSphere = new T.Sphere(new T.Vector3(), 50);
  const U = { t: { value: 0 }, lift: { value: 1 }, drift: { value: 0 }, dens: { value: .3 }, px: { value: 1 }, cy: { value: 1 }, tint: { value: new T.Color() }, hts: { value: new Float32Array(22) } };
  const pm = new T.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, vertexShader: `uniform float t,lift,drift,px,cy;uniform float hts[22];attribute vec4 a;varying float v;
    void main(){float l=fract(a.x+t*.055*a.w);vec3 p=position;p.y=hts[int(position.y+.5)]+.08;float s=l*l*(3.-2.*l);
      p.xz=mix(p.xz,vec2(a.y,a.z)*.9,s*drift);p.x+=(1.-drift)*s*.9+sin(t*.4+a.x*40.)*.05*l;p.y=mix(p.y,cy+.12+abs(a.z)*.5,sqrt(l)*drift)+lift*pow(l,.75)*(.8+a.y*.5);p.xz+=vec2(a.y,a.z)*l*(.35+.5*lift);
      v=smoothstep(0.,.08,l)*(1.-smoothstep(.55,1.,l));vec4 m=modelViewMatrix*vec4(p,1.);gl_PointSize=px*(.16+l*(.5+.3*lift+.35*drift))/-m.z;gl_Position=projectionMatrix*m;}`,
    fragmentShader: `uniform vec3 tint;uniform float dens;varying float v;void main(){float d=length(gl_PointCoord-.5)*2.;float k=exp(-d*d*3.2)*(1.-smoothstep(.75,1.,d));gl_FragColor=vec4(tint,k*v*dens);if(gl_FragColor.a<.003)discard;
      #include <colorspace_fragment>
    }` }); S.add(new T.Points(pg, pm));

  const home = geo.features.findIndex(f => f.id === "Lahore");
  // the look at 7, 9:30, 12:30, 15:30 and 18:30
  const H = [7, 9.5, 12.5, 15.5, 18.5], col = L => L.map(x => new T.Color(x)), sky = [[223, 233, 234], [214, 230, 235], [190, 222, 234], [232, 214, 178], [214, 160, 112]], lift = [.7, .9, 2.6, 1, .16], drift = [.35, .45, .08, .55, .97], dens = [.11, .14, .05, .14, .13], sunC = col(["#ffe2b0", "#fff0d2", "#ffffff", "#ffe0a3", "#ff9f56"]), smk = col(["#8d9490", "#858c88", "#a3acab", "#7a7064", "#4d4038"]), li = [2.3, 2.5, 2.5, 2.6, 2.2], am = [1.4, 1.35, 1.35, 1.4, 1.3], slotAt = h => clamp((h - 9.5) / 3, 0, 3);
  const c1 = new T.Color(); let shown = null, w = 0, h = 0, small = false, on = true, last = 0, clockT = 0, dirty = true;
  const size = () => { w = stage.clientWidth; h = stage.clientHeight; small = w < 900; R.setPixelRatio(Math.min(devicePixelRatio, 1.5)); R.setSize(w, h, false); cam.aspect = w / h; U.px.value = h * R.getPixelRatio() * 1.75; dirty = true; }; new ResizeObserver(size).observe(stage); size();
  function pose(x) {
    const i = Math.min(3, Math.max(0, H.findIndex((v, k) => x <= H[k + 1]))), t = clamp((x - H[i]) / (H[i + 1] - H[i])), L = A => lerp(A[i], A[i + 1], t), p = (x - 7) / 11.5;
    stage.style.setProperty("--sky", `rgb(${[0, 1, 2].map(k => Math.round(lerp(sky[i][k], sky[i + 1][k], t))).join()})`);
    U.lift.value = L(lift); U.drift.value = L(drift); U.dens.value = L(dens); U.tint.value.copy(smk[i]).lerp(smk[i + 1], t); sun.color.copy(sunC[i]).lerp(sunC[i + 1], t); sun.intensity = L(li); amb.intensity = L(am);
    const g = lerp(.2, 2.95, p); sun.position.set(-2 + Math.cos(g) * 14, 2.5 + Math.sin(g) * 13, 6);
    const s = slotAt(x), j = Math.min(2, Math.floor(s)), k = s - j; plates.forEach((d, n) => { const y = lerp(d.v[j], d.v[j + 1], k); d.mesh.scale.y = y; d.I.position.y = y; d.mat.color.copy(low).lerp(high, lerp(d.c[j], d.c[j + 1], k)); U.hts.value[n] = y; });
    city.position.y = U.cy.value = U.hts.value[home];
    const a = lerp(-.62, -.34, p), r = (small ? 19.5 : 15.4) * lerp(1, .86, p), el = lerp(.72, .56, p), tx = lerp(-2, -1.5, p), tz = lerp(1.7, 1.1, p); cam.position.set(tx + Math.sin(a) * r * Math.cos(el), Math.sin(el) * r, tz + Math.cos(a) * r * Math.cos(el)); cam.lookAt(tx, 0, tz);
    small ? cam.setViewOffset(w, h, 0, -h * .31, w, h) : cam.setViewOffset(w, h, -w * .215, -h * .03, w, h); clock(x);
  }
  function draw(ms) {
    if (!on) return; requestAnimationFrame(draw); const dt = Math.min(.05, (ms - last) / 1000 || 0); last = ms; const target = hourNow(); if (shown === null || still) shown = shown === null ? target : (dirty ||= shown !== target, target); else shown += (target - shown) * (1 - Math.exp(-dt * 7));
    if (still && !dirty) return; dirty = false; clockT += still ? 0 : dt; U.t.value = 40 + clockT; pose(shown);
    fires.forEach((f, i) => { const s = still ? 1 : .8 + .35 * Math.sin(clockT * 9 + i * 1.7); flame.setMatrixAt(i, m4.makeScale(1, s, 1).setPosition(f[0], U.hts.value[f[2]], -f[1])); }); flame.instanceMatrix.needsUpdate = true; R.render(S, cam);
  }
  const run = v => { if (v && !on) { on = true; last = performance.now(); requestAnimationFrame(draw); } else if (!v) on = false; }; let seen = true; new IntersectionObserver(([x]) => { seen = x.isIntersecting; run(seen && !document.hidden); }).observe(stage); document.addEventListener("visibilitychange", () => run(seen && !document.hidden));
  $("#scene").addEventListener("webglcontextlost", () => { on = false; stage.classList.add("still"); }); requestAnimationFrame(draw);
}

function evidence(E) {
  document.querySelectorAll("[data-x]").forEach(b => b.textContent = `${E.slots[b.dataset.x]} times`);
  const P = E.policy.filter(p => ["Wind rule", "Midday rule", "Agentic schedule", "Agentic schedule + targeted machines"].includes(p.name)), N = { "Wind rule": "Burn only when the wind blows away", "Midday rule": "Burn from 11 am to 2 pm", "Agentic schedule": "Optimizer's schedule", "Agentic schedule + targeted machines": "Schedule and machines where they help most" };
  const phone = innerWidth < 700, W = phone ? 420 : 1200, x0 = phone ? 0 : 400, X = v => x0 + -v * (W - x0 - 70) / 100, rh = phone ? 76 : 58, H = P.length * rh + 34, top = i => i * rh + (phone ? 28 : 12);
  $("#chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${P.map(p => `${N[p.name]}: ${p.mean}%`).join("; ")}">${[0, -25, -50, -75, -100].map(v => `<line x1="${X(v)}" x2="${X(v)}" y1="0" y2="${H - 30}" stroke="#cbd6d1"/><text class="ax" x="${X(v)}" y="${H - 8}" text-anchor="${v || !phone ? "middle" : "start"}">${v}%</text>`).join("")}${P.map((p, i) => `<g class="b"><title>${N[p.name]}: ${p.mean}%, interval ${p.hi}% to ${p.lo}%</title><rect x="0" y="${top(i) - 24}" width="${W}" height="${rh - 4}" style="fill:transparent"/><text x="${phone ? 0 : x0 - 16}" y="${phone ? top(i) - 8 : top(i) + 22}" text-anchor="${phone ? "start" : "end"}">${N[p.name]}</text><path d="M${x0} ${top(i)}H${X(p.mean) - 4}q4 0 4 4v24q0 4 -4 4H${x0}z" fill="#17706b"/><path d="M${X(p.hi)} ${top(i) + 16}H${X(p.lo)}" stroke="#17211f" stroke-width="2"/><text x="${X(p.lo) + 12}" y="${top(i) + 22}" font-weight="650">${p.mean}%</text></g>`).join("")}</svg>`;
  $("#seasons").innerHTML = `<thead><tr><th>Season</th><th>Wind rule</th><th>11 am to 2 pm rule</th><th>Optimizer's schedule</th></tr></thead><tbody>${E.seasons.map(r => `<tr><td>${r[0]}</td>${r.slice(1).map(v => `<td>${v}%</td>`).join("")}</tr>`).join("")}</tbody>`;
}
