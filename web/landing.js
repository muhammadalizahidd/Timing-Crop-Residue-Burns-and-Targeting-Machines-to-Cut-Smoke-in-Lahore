// Landing page: scrolling moves the scene from 7 am to dusk. The 3D itself is in scene.js.
import { makeScene } from "/web/scene.js";
const $ = s => document.querySelector(s), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, t) => a + (b - a) * t;
const still = matchMedia("(prefers-reduced-motion:reduce)").matches, day = $("#day"), stage = $("#stage");

const D = await fetch("/api/public").then(r => r.json()).catch(() => null);
if (D) { evidence(D.evidence); try { window.scene3d = makeScene({ canvas: $("#scene"), stage, labels: $("#tags"), geo: D.geo, names: D.names, smoke: D.smoke, ratios: D.evidence.slots, hour: hourNow, still, onHour: clock }); } catch (e) { console.warn("3D is not available:", e.message); stage.classList.add("still"); clockOnly(); } } else { stage.classList.add("still"); clockOnly(); }

function hourNow() {                      // one screen of scrolling per time slot; text k is centred when its slot is reached
  const p = clamp(scrollY / stage.clientHeight, 0, 4), at = [7, 9.5, 12.5, 15.5, 18.5], i = Math.min(3, Math.floor(p)); return lerp(at[i], at[i + 1], p - i);
}
function clock(h) { const m = Math.round(h * 4) * 15, H = Math.floor(m / 60), t = (h - 7) / 11.5; $("#hour").textContent = `${(H + 11) % 12 + 1}:${String(m % 60).padStart(2, "0")} ${H < 12 ? "am" : "pm"}`; const s = $("#sun"); s.setAttribute("cx", (1 - t) ** 2 * 4 + 2 * t * (1 - t) * 110 + t * t * 216); s.setAttribute("cy", (1 - t) ** 2 * 22 - 2 * t * (1 - t) * 14 + t * t * 22); }
function clockOnly() { const f = () => clock(hourNow()); addEventListener("scroll", f, { passive: true }); f(); }

function evidence(E) {
  document.querySelectorAll("[data-x]").forEach(b => b.textContent = `${E.slots[b.dataset.x]} times`);
  const P = E.policy.filter(p => ["Wind rule", "Midday rule", "Agentic schedule", "Agentic schedule + targeted machines"].includes(p.name)), N = { "Wind rule": "Burn only when the wind blows away", "Midday rule": "Burn from 11 am to 2 pm", "Agentic schedule": "Optimizer's schedule", "Agentic schedule + targeted machines": "Schedule and machines where they help most" };
  const x = v => -v; $("#chart").innerHTML = P.map(p => `<div class="${p.sched ? "sched" : ""}" title="${N[p.name]}: ${p.mean}%, interval ${p.hi}% to ${p.lo}%"><span>${N[p.name]}</span><span class="tr"><i class="ci" style="left:${x(p.hi)}%;width:${x(p.lo) - x(p.hi)}%"></i><i class="pt" style="left:${x(p.mean)}%"></i></span><span class="v">${p.mean}%</span></div>`).join("") + `<div class="axis"><span></span><span class="tr"><i>No change</i><i>-50%</i><i>No crop smoke</i></span><span></span></div>`;
  $("#seasons").innerHTML = `<thead><tr><th>Season</th><th>Wind rule</th><th>11 am to 2 pm rule</th><th>Optimizer's schedule</th></tr></thead><tbody>${E.seasons.map(r => `<tr><td>${r[0]}</td>${r.slice(1).map(v => `<td>${v}%</td>`).join("")}</tr>`).join("")}</tbody>`;
}
