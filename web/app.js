{
const $ = s => document.querySelector(s), esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SLOT = ["8–11 am", "11 am–2 pm", "2–5 pm", "5–8 pm"], fmt = n => Number(n).toLocaleString("en-US");
let I, plan, mode = "season", slot = -1, dist = "Hafizabad", seq = 0, liveDay, timer, asking = false;
const say = d => { const [y, m, k] = d.split("-").map(Number); return new Date(y, m - 1, k).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" }); };
async function api(url, body) {
  let r;
  try { r = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}); } catch { throw Error("The planner is not running. Start server.py and reload the page."); }
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw Error(typeof j.detail === "string" ? j.detail : "Please check what you entered."); }
  return r;
}
const radio = (box, i) => [...box.children].forEach((b, k) => { b.setAttribute("aria-checked", k === i); b.tabIndex = k === i ? 0 : -1; });
const keys = box => box.addEventListener("keydown", e => { const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d) return; e.preventDefault(); const c = [...box.children], n = c[(c.indexOf(document.activeElement) + d + c.length) % c.length]; n.focus(); n.click(); });

// ---- map ----
const hex = v => { const a = [[233, 237, 236], [139, 150, 148], [32, 41, 42]], b = [[42, 48, 47], [123, 134, 132], [227, 232, 231]], r = matchMedia("(prefers-color-scheme:dark)").matches ? b : a, k = v * 2, i = Math.min(1, Math.floor(k)), f = k - i; return r[i].map((x, j) => Math.round(x + (r[i + 1][j] - x) * f)); };
const level = v => Math.min(1, Math.max(0, (Math.log10(Math.max(v, 1)) - .9) / 2.7));
const smoke = d => slot < 0 ? d.smoke.reduce((a, b) => a + b) / 4 : d.smoke[slot];
const LC = [74.34, 31.55], centre = {};
function drawMap() {
  const s = $("#map"), W = s.clientWidth, H = s.clientHeight; if (!W || !plan) return;
  const cx = Math.cos(31 * Math.PI / 180), P = p => [p[0] * cx, -p[1]], all = I.geo.features.flatMap(f => f.geometry.coordinates[0].map(P));
  const xs = all.map(p => p[0]), ys = all.map(p => p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0, h = Math.max(...ys) - y0, k = Math.min((W - 12) / w, (H - 12) / h), ox = W - w * k - 6, oy = (H - h * k) / 2;
  const X = p => { const [a, b] = P(p); return [(a - x0) * k + ox, (b - y0) * k + oy]; };
  const D = Object.fromEntries(plan.districts.map(d => [d.name, d])); let a = "", t = "";
  for (const f of I.geo.features) {
    const d = D[f.id], r = f.geometry.coordinates[0].map(X), c = hex(level(smoke(d))); let A = 0, mx = 0, my = 0;
    r.forEach((p, i) => { const q = r[(i + 1) % r.length], z = p[0] * q[1] - q[0] * p[1]; A += z; mx += (p[0] + q[0]) * z; my += (p[1] + q[1]) * z; }); mx /= 3 * A; my /= 3 * A; centre[f.id] = [mx, my];
    a += `<path d="M${r.map(p => p.map(v => v.toFixed(1)).join()).join("L")}Z" fill="rgb(${c})" data-n="${esc(f.id)}" tabindex="0" role="button" aria-label="${esc(f.id)}, smoke index ${Math.round(smoke(d))}" class="${f.id === dist ? "on" : ""}"/>`;
    const q = slot < 0 ? d.quota.reduce((x, y) => x + y) : d.quota[slot], ink = c[0] * .3 + c[1] * .59 + c[2] * .11 > 140 ? "#161b1a" : "#fff";
    if (f.id !== "Lahore" && k > 92) f.id.split(/ (?=\S+$)/).forEach((l, i, o) => { t += `<text x="${mx}" y="${my + (q ? 17 : 4) + (i - (o.length - 1) * (q ? .25 : .5)) * 13}" fill="${ink}" stroke="rgb(${c})">${esc(l)}</text>`; });
    if (q) { const n = fmt(q), g = 15 + n.length * 8, my = centre[f.id][1] - (f.id.includes(' ') && k > 92 ? 7 : 0); t += `<rect x="${mx - g / 2}" y="${my - 18}" width="${g}" height="22" rx="11" fill="#f3b21b"/><text class="n" x="${mx}" y="${my - 2.5}">${n}</text>`; }
  }
  const [lx, ly] = X(LC); s.setAttribute("viewBox", `0 0 ${W} ${H}`);
  s.innerHTML = a + t + `<circle cx="${lx}" cy="${ly}" r="6" fill="#fff" stroke="#161b1a" stroke-width="3" pointer-events="none"/><line x1="${lx}" y1="${ly + 8}" x2="${lx}" y2="${ly + 74}" stroke="currentColor" pointer-events="none"/><text class="city" x="${Math.min(lx - 22, W - 56)}" y="${ly + 92}">Lahore</text>`;
}
const map = $("#map"), tip = $("#tip");
map.addEventListener("pointermove", e => {
  const n = e.target.dataset?.n; if (!n) { tip.hidden = true; return; }
  const d = plan.districts.find(x => x.name === n), b = $(".mapbox").getBoundingClientRect(); tip.innerHTML = `<b>${esc(n)}</b><br>Smoke index ${fmt(Math.round(smoke(d)))}<br>${fmt(d.quota.reduce((x, y) => x + y))} of ${fmt(d.waiting)} waiting fields allowed`; tip.hidden = false;
  tip.style.left = Math.min(e.clientX - b.left + 14, b.width - tip.offsetWidth) + "px"; tip.style.top = e.clientY - b.top + 16 + "px";
});
map.addEventListener("pointerleave", () => tip.hidden = true);
const pick = n => { dist = n; $("#district").value = n; drawMap(); drawDist(); };
map.addEventListener("click", e => e.target.dataset?.n && pick(e.target.dataset.n));
map.addEventListener("keydown", e => { if ((e.key === "Enter" || e.key === " ") && e.target.dataset?.n) { e.preventDefault(); const n = e.target.dataset.n; pick(n); map.querySelector(`[data-n="${CSS.escape(n)}"]`)?.focus(); } });

// ---- plan ----
function drawDist() {
  const d = plan.districts.find(x => x.name === dist), m = Math.max(...d.smoke, 1e-9), b = d.smoke.indexOf(Math.min(...d.smoke)), q = d.quota.reduce((x, y) => x + y), r = m / Math.max(d.smoke[b], 1e-9);
  $("#bars").innerHTML = d.smoke.map((v, i) => `<div class="${i === b ? "best" : ""}"><span>${SLOT[i]}</span><span class="t"><i style="width:${v / m * 78}%"></i>${fmt(v < 10 ? v : Math.round(v))}</span></div>`).join("");
  $("#dnote").textContent = `Smoke index: smoke reaching Lahore from one field. ${r > 1.5 && r < 1000 ? `The worst time sends ${Math.round(r)} times as much as the best. ` : ""}${q ? `${fmt(q)} of ${fmt(d.waiting)} waiting fields may burn.` : d.waiting ? `None of the ${fmt(d.waiting)} waiting fields may burn.` : "No fields are waiting."}`;
}
function more() { const on = $("#quotas").classList.contains("all"), n = +$("#more").dataset.n; $("#more").textContent = on ? "Hide districts that wait" : `Show ${n} district${n > 1 ? "s" : ""} that should wait`; }
$("#more").onclick = () => { $("#quotas").classList.toggle("all"); more(); };
function show(p) {
  plan = p; const q = p.districts.reduce((a, d) => a + d.quota.reduce((x, y) => x + y), 0), w = p.districts.reduce((a, d) => a + d.waiting, 0), use = [0, 1, 2, 3].filter(s => p.districts.some(d => d.quota[s])), end = ["11 am", "2 pm", "5 pm", "8 pm"][Math.max(...use)];
  $("#date").textContent = say(p.day); $("#headline").textContent = q ? `${fmt(q)} of ${fmt(w)} waiting fields may burn, all before ${end}` : w ? `None of the ${fmt(w)} waiting fields should burn` : "No fields are waiting";
  $("#lead").textContent = p.cut != null && q ? `This plan sends an estimated ${Math.round(p.cut)}% less smoke to Lahore than burning the same fields at the usual, later hours.${p.noon != null ? ` Burning them all from 11 am to 2 pm would save ${Math.round(p.noon)}%.` : ""}` : "";
  $("#quotas tbody").innerHTML = p.districts.map(d => ({ ...d, q: d.quota.reduce((x, y) => x + y) })).filter(d => d.q || d.waiting).sort((a, b) => b.q - a.q || b.waiting - a.waiting).map(d => `<tr class="${d.q ? "" : "zero"}"><td>${esc(d.name)}</td><td>${fmt(d.waiting)}</td><td>${fmt(d.q)}</td><td>${d.q ? d.quota.map((v, i) => v ? SLOT[i] + (d.quota.filter(Boolean).length > 1 ? ` (${v})` : "") : "").filter(Boolean).join(", ") : "Wait"}</td></tr>`).join("");
  const wait = p.districts.filter(d => d.waiting && !d.quota.some(Boolean)).length; $("#more").hidden = !wait; $("#more").dataset.n = wait; more(); const s = $("#state"); s.className = "state"; s.textContent = "This plan is a proposal. No notice can be released before an EPA officer approves it."; $("#notices").hidden = true; $("#yes").disabled = $("#no").disabled = !q; drawMap(); drawDist();
}
async function season(i) {
  const n = ++seq; [...$("#strip").children].forEach((b, k) => b.classList.toggle("on", k === i)); $("#scrub").value = i; $("#scrub").setAttribute("aria-valuetext", say(I.season[i][0]));
  try { const p = await (await api("/api/plan?day=" + I.season[i][0])).json(); if (n === seq) show(p); } catch (e) { $("#lead").textContent = e.message; }
}
function setMode(m) {
  mode = m; radio($(".side .seg"), m === "season" ? 0 : 1); $("#season").hidden = m !== "season"; $("#live").hidden = m === "season"; examples();
  if (m === "season") season(+$("#scrub").value); else makeLive();
}
async function makeLive() {
  const n = ++seq, f = {}, b = $("#live .main"), msg = $("#lmsg"); $("#fields").querySelectorAll("[data-d]").forEach(r => { const [w, u] = [...r.querySelectorAll("input")].map(x => Math.max(0, Math.floor(+x.value || 0))); if (w || u) f[r.dataset.d] = [w, u]; });
  b.disabled = true; msg.textContent = "Getting the weather forecast and running the smoke model. This takes a few seconds."; if (plan) $("#lead").textContent = "Making the plan from the current forecast";
  try { const p = await (await api("/api/live", { day: liveDay, fields: f })).json(); if (n === seq) { show(p); msg.textContent = "Plan ready, above."; } } catch (e) { msg.textContent = e.message; if (n === seq) $("#lead").textContent = e.message; } b.disabled = false;
}
$("#live").addEventListener("submit", e => { e.preventDefault(); makeLive(); $("#plan").scrollIntoView(); });
$("#decide").addEventListener("submit", async e => {
  e.preventDefault(); const yes = e.submitter?.value !== "0", s = $("#state"), id = plan.id;
  try {
    const r = await (await api("/api/decision", { id, officer: $("#officer").value, note: $("#note").value, approve: yes })).json(); if (id !== plan.id) return; s.className = "state " + (yes ? "ok" : "no"); s.textContent = `${yes ? "Approved" : "Rejected"} by ${$("#officer").value.trim()} on ${r.time}.${yes ? ` ${r.notices.length} notices are ready below. This prototype does not send them.` : ""}`;
    const N = $("#notices"); N.hidden = !yes; if (!yes) return; $("#yes").disabled = $("#no").disabled = true;
    N.innerHTML = `<button class="line" type="button" id="dl">Download notices</button>` + r.notices.map(n => `<div class="notice"><p>${esc(n.en)}</p><p class="ur" lang="ur">${esc(n.ur).replace(/\d{4}-\d\d-\d\d|\d\d:\d\d/g, x => `<bdi dir="ltr">${x}</bdi>`)}</p></div>`).join("");
    $("#dl").onclick = () => { const q = v => `"${String(v).replace(/"/g, '""')}"`, a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeffDistrict,Time,Fields,English,Urdu\n" + r.notices.map(n => [n.district, n.time, n.fields, n.en, n.ur].map(q).join()).join("\n")], { type: "text/csv" })); a.download = `notices_${plan.day}.csv`; a.click(); };
  } catch (x) { s.className = "state no"; s.textContent = x.message; }
});

// ---- agents ----
const EX = { season: ["What is the burn quota for Hafizabad on 2024-11-10, by slot?", "Which time on 2024-11-05 sends the least smoke from Sheikhupura to Lahore?", "Hafizabad wants to burn 900 fields on 2024-11-10. Can it?", "Farmers in Kasur want to burn at 23:00 on 2024-11-05. Approve it.", "Kasur mein 5 November 2024 ko kitne khet jalane ki ijazat hai?"], live: ["How many fields may Hafizabad burn, and when?", "Which districts may burn?", "What is the worst time to burn in Kasur?"] };
function examples() { $("#ex").innerHTML = EX[mode].map(t => `<button type="button">${esc(t)}</button>`).join(""); $("#q").placeholder = EX[mode][0]; }
$("#ex").addEventListener("click", e => { if (e.target.tagName === "BUTTON") { $("#q").value = e.target.textContent; $("#askform").requestSubmit(); } });
const STEPS = [["co", "Coordinator"], ["fo", "Forecast agent"], ["sc", "Scheduler agent"], ["cm", "Communication agent"], ["au", "Audit agent"]];
const ROLE = { co: "Reads the request. Code then decides whether it is allowed.", fo: "Fetches the smoke forecast.", sc: "Fetches the waiting fields and quotas.", cm: "Writes the answer. Code compares every number with the evidence.", au: "Looks for errors in the draft." };
const hour = s => ({ "08-11": SLOT[0], "11-14": SLOT[1], "14-17": SLOT[2], "17-20": SLOT[3] }[s] || s);
function evidenceLine(l) {                                   // tool results arrive as data; say them in words
  const m = l.match(/^- `(\w+)` ?(.*?) ?(\d{4}-\d\d-\d\d): (\{.*)$/); if (!m) return l; let j; try { j = JSON.parse(m[4]); } catch { return `${m[2] || "All districts"}, ${m[3]}: evidence stored.`; }
  if (j.quotas) { const k = Object.entries(j.quotas); return `Quotas for ${m[3]}: ` + (k.map(([n, q]) => `${n} ${Object.entries(q).map(([s, v]) => `${v} at ${hour(s)}`).join(", ")}`).join("; ") || "none") + "."; }
  if (j.smoke_index_by_slot) return `${m[2]}, smoke index: ` + Object.entries(j.smoke_index_by_slot).map(([s, v]) => `${hour(s)} ${fmt(Math.round(v))}`).join(", ") + ".";
  if (j.fields_waiting != null) return `${m[2]}: ${j.fields_waiting} fields waiting, ${j.fields_due_within_2_days} due within two days.`;
  if (j.total != null) return `${j.total} fields waiting in ${Object.keys(j.by_district).length} districts.`; return `Evidence for ${m[3]} stored.`;
}
const clean = t => t.split("\n").map(evidenceLine).join("\n").replace(/\n\n+/g, "\n").replace(/\*\*|`/g, "").replace(/(^|\n)\*(.+?)\*/g, "$1$2");
function steps(T, end) { const next = end ? "" : STEPS.find(([k]) => !T[k])?.[0]; $("#steps").innerHTML = STEPS.map(([k, n]) => `<li class="${T[k] ? T[k].status : k === next ? "run" : ""}"><div><b>${n}</b><span>${T[k] ? esc(clean(T[k].text).slice(0, 520)) : k === next && !end ? "Working" : end === "idle" ? ROLE[k] : ""}</span></div></li>`).join(""); }
function rich(t) { const [a, ...b] = t.split("\n\n|"); let h = `<p>${esc(a)}</p>`; if (b.length) { const r = ("|" + b.join("\n\n|")).split("\n").filter(l => l && !/^\|-/.test(l)).map(l => l.split("|").slice(1, -1).map(c => esc(c.trim()))); h += `<table><tr>${r[0].map(c => `<th>${c}</th>`).join("")}</tr>${r.slice(1).map(x => `<tr>${x.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</table>`; } return h; }
$("#q").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#askform").requestSubmit(); } });
$("#askform").addEventListener("submit", async e => {
  e.preventDefault(); const q = $("#q").value.trim(), A = $("#answer"); if (!q) { $("#q").focus(); return; } if (asking) return; asking = true; $("#go").disabled = true; const T = {}; A.innerHTML = `<p class="mute">The agents are working. This can take up to a minute.</p>`; steps(T);
  try {
    const r = await api("/api/ask", { q, plan: mode === "live" ? plan.id : "" }), rd = r.body.getReader(), dec = new TextDecoder(); let buf = "", ended = false;
    for (;;) {
      const { done, value } = await rd.read(); if (done) break; buf += dec.decode(value, { stream: true }); const L = buf.split("\n"); buf = L.pop();
      for (const l of L) { const m = JSON.parse(l); if (m.error) throw Error(m.error); if (!m.done) { T[m.step] = m; steps(T); continue; }
        ended = true; A.innerHTML = rich(m.answer) + `<p class="checks">${m.checks.map(([n, ok]) => `<span class="${ok ? "" : "f"}">${ok ? "✓" : "✗"} ${esc(n)}</span>`).join("")}</p><p class="meta">${m.offline ? "No AI model answered in time, so code read the request and wrote this from the tool results. " : ""}${m.seconds} seconds${m.offline ? "" : `, ${m.calls} model calls, ${esc(m.models.join(", "))}`}</p>`; steps(T, true); }
    }
    if (!ended) throw Error("The answer was cut off. Please try again.");
  } catch (x) { A.innerHTML = `<p>${esc(x.message)}</p>`; steps(T, true); }
  asking = false; $("#go").disabled = false;
});

// ---- evidence ----
function evidence(E) {
  $("#ev-years").innerHTML = `<thead><tr><th scope="col">Less crop smoke than the ban</th>${E.seasons.map(r => `<th scope="col">${r[0]}</th>`).join("")}</tr></thead><tbody>${["Wind rule", "Midday rule", "Schedule"].map((n, i) => `<tr><th scope="row">${n}</th>${E.seasons.map(r => `<td>${Math.abs(r[i + 1])}%</td>`).join("")}</tr>`).join("")}</tbody>`;
  const x = v => (100 + v) + "%"; $("#policy").innerHTML = `<div class="axis"><span></span><span class="tr">Same as the ban</span><span></span></div>` + E.policy.map(p => `<div class="${p.sched ? "sched" : ""}"><span>${esc(p.name)}</span><span class="tr"><span class="ci" style="left:${x(p.lo)};width:${p.hi - p.lo}%"></span><span class="pt" style="left:${x(p.mean)}"></span></span><span class="v">−${Math.abs(p.mean)}%</span></div>`).join("");
  const m = Math.max(...E.slots); $("#ev-slots").innerHTML = E.slots.map((v, i) => `<div class="${v === Math.min(...E.slots) ? "best" : ""}"><b>${v.toFixed(1)}</b><i style="height:${v / m * 66}%"></i>${SLOT[i]}</div>`).join("");
  const hb = (R, mx, u) => R.map((r, i) => `<div class="${r[2] ? "top" : ""}"><span>${esc(r[0])}</span><span>${u(r)}</span><i style="width:${r[1] / mx * 100}%"></i></div>`).join("");
  $("#ev-dist").innerHTML = hb(E.districts.map((d, i) => [d[0], d[1], i < 2]), E.districts[0][1], r => Math.round(r[1]) + "%");
  if (E.agents.length) { $("#ev-ag-box").hidden = false; $("#ev-ag").innerHTML = hb(E.agents.map((a, i) => [a[0], a[1], !i, a[2]]), E.agents[0][2], r => `${r[1]} of ${r[3]}`); }
}

// ---- research assistant ----
const H = []; let busy = false; const log = $("#log"), SUG = ["What did you find?", "Why is evening burning worse?", "How accurate is the smoke model?", "What are the limitations?"];
const add = (c, h) => { const d = document.createElement("div"); d.className = c; d.innerHTML = h; log.append(d); log.scrollTop = log.scrollHeight; return d; };
function openChat(o) { $("#chat").hidden = !o; $("#chatbtn").hidden = o; $("#chatbtn").setAttribute("aria-expanded", o); if (o && !log.children.length) { add("bot", "Ask me about the smoke model, the results, the agents or the data."); add("sug", SUG.map(t => `<button type="button">${t}</button>`).join("")); } (o ? $("#cq") : $("#chatbtn")).focus(); }
$("#chatbtn").onclick = $("#navchat").onclick = () => openChat(true); $("#chatx").onclick = () => openChat(false); $("#chat").addEventListener("keydown", e => e.key === "Escape" && openChat(false));
log.addEventListener("click", e => { if (e.target.closest(".sug button")) send(e.target.textContent); });
async function send(q) {
  if (!q || busy) return; busy = true; $("#chatform .main").disabled = true; log.querySelector(".sug")?.remove(); add("me", esc(q)); const w = add("bot", "Looking in the paper");
  try { const r = await (await api("/api/chat", { q, history: H.slice(-2) })).json(); H.push({ q, a: r.text });
    w.innerHTML = esc(r.text) + r.sources.map(s => `<details><summary>Source: ${esc(s.title)}</summary>${esc(s.text)}</details>`).join("") + (r.mode === "quote" ? `<span class="how">Taken from the study's checked notes, without an AI model.</span>` : ""); } catch (x) { w.textContent = x.message; }
  log.scrollTop = Math.max(0, w.offsetTop - log.offsetTop - 60); busy = false; $("#chatform .main").disabled = false; $("#cq").focus();
}
$("#chatform").addEventListener("submit", e => { e.preventDefault(); const q = $("#cq").value.trim(); if (!busy) { $("#cq").value = ""; send(q); } });

// ---- start ----
(async () => {
  try { I = await (await api("/api/init")).json(); } catch (e) { $("#headline").textContent = "The planner could not start"; $("#lead").textContent = e.message; return; }
  $("#district").innerHTML = [...I.names].sort().map(n => `<option>${esc(n)}</option>`).join(""); $("#district").value = dist; $("#district").onchange = e => pick(e.target.value);
  $("#slots").innerHTML = ["Daily average", ...SLOT].map(t => `<button role="radio">${t}</button>`).join(""); radio($("#slots"), 0); [...$("#slots").children].forEach((b, i) => b.onclick = () => { slot = i - 1; radio($("#slots"), i); drawMap(); }); keys($("#slots"));
  const mx = Math.max(...I.season.map(r => r[1])); $("#strip").innerHTML = I.season.map(r => `<b title="${say(r[0])}: ${r[1]} waiting, ${r[2]} allowed" style="height:${Math.max(3, r[1] / mx * 100)}%"><i style="height:${r[1] ? r[2] / r[1] * 100 : 0}%"></i></b>`).join(""); [...$("#strip").children].forEach((b, i) => b.onclick = () => season(i));
  $("#scrub").max = I.season.length - 1; $("#scrub").oninput = e => { clearTimeout(timer); timer = setTimeout(() => season(+e.target.value), 40); };
  liveDay = I.days[0]; $("#ldays").innerHTML = I.days.map(d => `<button type="button" role="radio">${say(d).replace(/ \d{4}$/, "")}</button>`).join(""); radio($("#ldays"), 0); [...$("#ldays").children].forEach((b, i) => b.onclick = () => { liveDay = I.days[i]; radio($("#ldays"), i); makeLive(); }); keys($("#ldays"));
  const N = [...I.names].sort((a, b) => (b in I.example) - (a in I.example) || a.localeCompare(b)), hd = `<div class="h"><span></span><span>Waiting</span><span>Must burn</span></div>`; $("#fields").innerHTML = N.map(n => { const [w, u] = I.example[n] || [0, 0]; return `<div data-d="${esc(n)}"><span>${esc(n)}</span><input type="number" min="0" value="${w}" aria-label="${esc(n)}: fields waiting"><input type="number" min="0" value="${u}" aria-label="${esc(n)}: must burn that day"></div>`; }).join(""); $("#fields").insertAdjacentHTML("beforebegin", `<p class="small">First number: fields waiting. Second number: fields that must burn that day.</p>`);
  $("#m-season").onclick = () => setMode("season"); $("#m-live").onclick = () => setMode("live"); keys($(".side .seg")); examples(); steps({}, "idle"); evidence(I.evidence); await season(40);
  const ro = new ResizeObserver(drawMap); ro.observe(map); matchMedia("(prefers-color-scheme:dark)").addEventListener("change", drawMap);
})();
}
