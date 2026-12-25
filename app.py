"""Gradio interface. Run alone:  venv\\Scripts\\python app.py  (http://127.0.0.1:7860). server.py also serves it at /classic."""
import sys, os, json, csv, html, pathlib, datetime as dt
os.chdir(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, "src")
import numpy as np, pandas as pd, gradio as gr, plotly.graph_objects as go, llm, crew, replay, live, team, sim, tools
from shapely.geometry import shape, mapping
from shapely.geometry.polygon import orient
nice = team.nice; NAMES = tools.NAMES; SHOW = [nice(n) for n in NAMES]; SLOTS = tools.SLOTS; T12 = {"08-11": "8–11 am", "11-14": "11 am–2 pm", "14-17": "2–5 pm", "17-20": "5–8 pm"}; HRS = {"08-11": "08:00–11:00", "11-14": "11:00–14:00", "14-17": "14:00–17:00", "17-20": "17:00–20:00"}
SPARE = ["gemini-4-helium", "gemini-3.1-flash-lite", "gemma-4-26b-a4b-it", "gemini-3-flash-preview"]; FONT = dict(family="Segoe UI, Arial, sans-serif", color="#191919", size=13)
RAMP = [[0, "#eaf3fe"], [.25, "#9dc8f7"], [.5, "#519ced"], [.75, "#1b64be"], [1, "#0e3d7e"]]
UR = dict(zip(["Jhang", "Sheikhupura", "Okara", "Hafizabad", "Gujranwala", "Kasur", "Pakpattan", "Khanewal", "Sargodha", "Faisalabad", "Narowal", "Sialkot", "Mandi Bahauddin", "Bahawalnagar", "Toba Tek Singh", "Vihari", "Bahawalpur", "Sahiwal", "Lodhran", "Multan", "Lahore", "Gujrat"],
              ["جھنگ", "شیخوپورہ", "اوکاڑہ", "حافظ آباد", "گوجرانوالہ", "قصور", "پاکپتن", "خانیوال", "سرگودھا", "فیصل آباد", "نارووال", "سیالکوٹ", "منڈی بہاؤالدین", "بہاولنگر", "ٹوبہ ٹیک سنگھ", "وہاڑی", "بہاولپور", "ساہیوال", "لودھراں", "ملتان", "لاہور", "گجرات"]))
def _geo():
    o = []
    for f in json.load(open("data/geo/PAK.geojson", encoding="utf8"))["features"]:
        n = f["properties"]["shapeName"]
        if n in NAMES:
            g = shape(f["geometry"]).simplify(.01); g = max(g.geoms, key=lambda p: p.area) if g.geom_type == "MultiPolygon" else g
            o.append(dict(type="Feature", id=nice(n), properties={}, geometry=mapping(orient(g, -1))))     # plotly needs clockwise outer rings
    return dict(type="FeatureCollection", features=o)
GEO = _geo()
# ---------- one plan = smoke matrix + quotas, all from the tools ----------
def make_plan(ctx, day):
    q = json.loads(ctx.optimise(day))["quotas"]; K = ctx.smoke(day); X = np.array([[q.get(n, {}).get(s, 0) for s in SLOTS] for n in NAMES]); inv = json.loads(ctx.inventory_all(day))["by_district"]
    usual = (X.sum(1)*(K @ sim.W_EVADE)).sum(); return dict(noon=100*(1-(X.sum(1)*K[:, 1]).sum()/usual) if usual > 0 else None, day=day, K=K, X=X, inv=[inv.get(n, 0) for n in SHOW], cut=100*(1-(X*K).sum()/usual) if usual > 0 else None)
def fig_map(P):
    z = P["K"].mean(1); f = go.Figure(go.Choropleth(geojson=GEO, locations=SHOW, z=np.log10(np.maximum(z, 1)), colorscale=RAMP, zmin=0, zmax=4, marker_line=dict(color="white", width=1.2),
        customdata=np.c_[z, P["X"].sum(1), P["inv"]], hovertemplate="<b>%{location}</b><br>Smoke index %{customdata[0]:.0f}<br>Fields allowed %{customdata[1]:.0f} of %{customdata[2]:.0f} waiting<extra></extra>",
        colorbar=dict(title=dict(text="Smoke per<br>field"), tickvals=[0, 1, 2, 3, 4], ticktext=["1", "10", "100", "1,000", "10,000"], thickness=12, len=.6, x=.99, xanchor="right")))
    C = {g["id"]: shape(g["geometry"]).representative_point() for g in GEO["features"]}; w = [n for n, x in zip(SHOW, P["X"].sum(1)) if x > 0]; v = [int(x) for x in P["X"].sum(1) if x > 0]
    f.add_trace(go.Scattergeo(lon=[C[n].x for n in w], lat=[C[n].y for n in w], text=[str(a) for a in v], mode="markers+text", marker=dict(size=25, color="white", line=dict(color="#191919", width=1)), textfont=dict(size=11, color="#191919"), hoverinfo="skip", showlegend=False))
    f.add_trace(go.Scattergeo(lon=[74.34], lat=[31.55], text=["Lahore city"], mode="markers+text", textposition="middle right", marker=dict(size=13, symbol="star", color="#ec4647", line=dict(color="white", width=1)), textfont=dict(size=12, color="#191919"), hoverinfo="skip", showlegend=False))
    f.update_geos(projection_type="mercator", lonaxis_range=[70.7, 75.9], lataxis_range=[27.6, 33.1], visible=False, bgcolor="white"); f.update_layout(title=dict(text="Where smoke for Lahore comes from<br><sup>Colour: smoke one field sends to Lahore. Circles: fields allowed.</sup>", x=0, font=dict(size=16)), margin=dict(l=0, r=0, t=62, b=0), height=470, font=FONT, paper_bgcolor="white"); return f
def fig_slots(P, d):
    k = P["K"][SHOW.index(d)]; b = int(np.argmin(k)); f = go.Figure(go.Bar(x=[T12[s] for s in SLOTS], y=k, marker=dict(color=["#257de0" if i == b else "#b6d5f8" for i in range(4)], cornerradius=4), text=[f"{v:,.0f}" for v in k], textposition="outside", hovertemplate="%{x}<br>Smoke index %{y:,.1f}<extra></extra>", width=.6))
    r = k.max()/max(k.min(), 1e-9); f.update_layout(title=dict(text=f"{d}: burn at {T12[SLOTS[b]]}<br><sup>"+(f"The worst slot sends {r:.0f} times as much smoke to Lahore." if 1.05 < r < 1000 else "Smoke index by time of burning.")+"</sup>", x=0, font=dict(size=16)), yaxis=dict(title="Smoke index", gridcolor="#eeeeee", zeroline=False, range=[0, k.max()*1.15 or 1]), margin=dict(l=10, r=10, t=62, b=10), height=470, font=FONT, paper_bgcolor="white", plot_bgcolor="white", showlegend=False); return f
def tbl(P): return pd.DataFrame([[n, w, *[int(v) or "" for v in x], int(x.sum())] for n, w, x in sorted(zip(SHOW, P["inv"], P["X"]), key=lambda r: -r[2].sum()) if w or x.sum()], columns=["District", "Fields waiting", *[T12[s] for s in SLOTS], "Allowed"])
def tiles(P):
    c = [("Fields allowed", f"{int(P['X'].sum()):,}"), ("Fields waiting", f"{sum(P['inv']):,}"), ("Districts burning", str(int((P["X"].sum(1) > 0).sum()))), ("Less smoke than burning the same fields at the usual, later hours (modelled)", f"{P['cut']:.0f}%" if P["cut"] is not None else "–")]
    return "<div class='tiles'>"+"".join(f"<div class='tile'><div class='v'>{v}</div><div class='l'>{l}</div></div>" for l, v in c)+"</div>"
WAIT = "<div class='status wait'>⏳ Proposal. Not approved yet; no notice may be released.</div>"
def show(P, d): return P, tiles(P), fig_map(P), fig_slots(P, d), tbl(P), WAIT, gr.update(visible=False), gr.update(visible=False)
def plan_replay(day, d):
    day = str(day)[:10]
    if tools._day(day) is None: raise gr.Error("Choose a date from 2024-10-01 to 2024-12-13.")
    return show(make_plan(replay, day), d)
def days(): n = (dt.datetime.now(dt.timezone(dt.timedelta(hours=5)))).date(); return [(n+dt.timedelta(k)).isoformat() for k in (1, 2)]
def read_fields(t):
    o = {}
    for n, w, u in t[["District", "Fields waiting", "Must burn that day"]].itertuples(index=False):
        i = tools._dist(str(n))
        try: w, u = int(float(w or 0)), int(float(u or 0))
        except ValueError: raise gr.Error(f"{n}: please enter whole numbers.")
        if i is None: continue
        if w < 0 or u < 0 or u > w: raise gr.Error(f"{n}: 'must burn' cannot be more than the fields waiting, and neither can be negative.")
        o[NAMES[i]] = (w, u)
    return o
def plan_live(day, t, d):
    F = read_fields(t)
    if not any(w for w, _ in F.values()): raise gr.Error("Enter the waiting fields for at least one district.")
    try: L = live.Live(str(day)[:10], F)
    except ValueError as e: raise gr.Error(str(e))
    except Exception as e: raise gr.Error(f"The weather service did not answer ({type(e).__name__}). Try again in a minute.")
    return (*show(make_plan(L, L.day), d), L)
# ---------- human approval ----------
def record(P, who, note, yes):
    """Write the officer's decision to the log. Notices exist only after approval. Returns (time, notices, csv path)."""
    if not who.strip(): raise ValueError("Enter the officer's name. Only a named person can approve or reject a plan.")
    if not yes and not note.strip(): raise ValueError("Give a reason for rejecting the plan.")
    d = pathlib.Path("approvals"); d.mkdir(exist_ok=True); p = d/"log.csv"; new = not p.exists(); now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe = lambda v: "'"+v if v and v[0] in "=+-@" else v                       # a spreadsheet must not run typed text as a formula
    with p.open("a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new: w.writerow(["time", "plan_date", "decision", "officer", "note", "fields", "plan"])
        w.writerow([now, P["day"], "approved" if yes else "rejected", safe(who.strip()), safe(note.strip()), int(P["X"].sum()), json.dumps({n: dict(zip(SLOTS, map(int, x))) for n, x in zip(SHOW, P["X"]) if x.sum()})])
    if not yes: return now, None, None
    R = [[n, HRS[s], int(v), f"{n}, {P['day']}: up to {int(v)} fields may be burned, only between {s[:2]}:00 and {s[3:]}:00. Burning at any other time is not allowed.", f"ضلع {UR[n]}، تاریخ {P['day']}: زیادہ سے زیادہ {int(v)} کھیتوں میں پرالی جلانے کی اجازت ہے، صرف {s[:2]}:00 سے {s[3:]}:00 بجے تک۔ کسی اور وقت جلانا منع ہے۔"] for n, x in zip(SHOW, P["X"]) for s, v in zip(SLOTS, x) if v]
    N = pd.DataFrame(R, columns=["District", "Time", "Fields", "Notice (English)", "Notice (Urdu)"]); q = d/f"notices_{P['day']}.csv"; N.to_csv(q, index=False, encoding="utf-8-sig"); return now, N, q
def decide(P, who, note, yes):
    if not P: raise gr.Error("Make a plan first.")
    try: now, N, q = record(P, who, note, yes)
    except ValueError as e: raise gr.Error(str(e))
    W = html.escape(who.strip())
    if not yes: return f"<div class='status no'>✖ Rejected by {W} at {now}. Reason: {html.escape(note.strip())}</div>", gr.update(visible=False), gr.update(visible=False)
    return f"<div class='status yes'>✔ Approved by {W} at {now}. {len(N)} notices are ready below. This prototype does not send them.</div>", gr.update(value=N, visible=True), gr.update(value=str(q), visible=True)
# ---------- agents ----------
KIND = {"Verified agent team": "verified", "Earlier team (no checks)": "multi", "Single agent with tools": "single_tools", "Single agent, no tools": "single_no_tools"}
ICON = dict(ok="✔", skip="–", fixed="↻", run="…"); STEPS = [("co", "Coordinator"), ("fo", "Forecast agent"), ("sc", "Scheduler agent"), ("cm", "Communication agent"), ("au", "Audit agent")]
def md(s):
    s = html.escape(s); import re; s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s); s = re.sub(r"`(.+?)`", r"<code>\1</code>", s); return re.sub(r"\*(.+?)\*", r"<i>\1</i>", s).replace("\n", "<br>")
def timeline(tr, live_=True):
    h = ""; done = {t["step"]: t for t in tr}; nxt = next((k for k, _ in STEPS if k not in done), None) if live_ else None
    for k, n in STEPS:
        t = done.get(k); st = t["status"] if t else "run" if k == nxt else "todo"; h += f"<div class='step {st}'><div class='dot'>{ICON.get(st, '')}</div><div><b>{n}</b><div class='tx'>{md(t['text']) if t else 'working…' if st == 'run' else ''}</div></div></div>"
    return f"<div class='tl'>{h}</div>"
def ask(q, which, scope, L):
    if not (q or "").strip(): raise gr.Error("Type a request first.")
    k = KIND[which]; ctx = L if scope.startswith("Upcoming") else replay
    if ctx is None: raise gr.Error("First make a plan in the tab 'Plan an upcoming day'.")
    if k != "verified" and ctx is not replay: raise gr.Error("The comparison systems only cover the 2024 season.")
    try:
        if k == "verified":
            tr = []; yield "*Working…*", timeline(tr), "", ""
            for e in team.stream(q.strip(), ctx, model=llm.MODEL, spare=SPARE):
                if e.get("done"): yield e["answer"], timeline(tr, False), "<div class='ck'>"+"".join(f"<div class='{'y' if ok else 'n'}'>{'✔' if ok else '✖'} {n}</div>" for n, ok, _ in e["checks"])+"</div>", f"{e['latency']:.0f} s · {e['calls']} model calls · {e['tokens']:,} tokens · {', '.join(e['models'])}"
                else: tr.append(e); yield "*Working…*", timeline(tr), "", ""
        else:
            yield "*Working…*", "", "", ""; r = None
            for m in [llm.MODEL, *SPARE]:
                if team.DEAD.get(m, 0) > dt.datetime.now().timestamp(): continue
                try: r = crew.run(k, q.strip(), m); break
                except Exception as e: err = e
            if r is None: raise err
            yield r["answer"], "".join(f"<div class='step ok'><div class='dot'></div><div class='tx'>{md(t)}</div></div>" for t in r["trace"]), "<div class='ck'><div class='n'>This system has no automatic checks.</div></div>", f"{r['latency']:.0f} s · {r['calls']} model calls · {r['tokens']:,} tokens · {m}"
    except gr.Error: raise
    except Exception as e: yield f"The language model service is not available right now ({type(e).__name__}). The two planning tabs do not need it and still work.", "", "", ""
CSS = """.gradio-container{max-width:1240px!important;width:100%!important;margin:auto!important} .gradio-container main,.gradio-container .main,.gradio-container .wrap{width:100%} .tabitem{width:100%} footer{display:none!important}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}.tile{border:1px solid #e3e6ea;border-radius:10px;padding:12px 16px;background:#fff}.tile .v{font-size:27px;font-weight:650;color:#191919}.tile .l{font-size:13px;color:#666}
.status{border-radius:8px;padding:11px 15px;font-weight:600;color:#191919}.status.wait{background:#fff4d9;border:1px solid #fbb315}.status.yes{background:#e6f6e8;border:1px solid #0aac23}.status.no{background:#fdeaea;border:1px solid #dc3c3d}
.step{display:flex;gap:12px;padding:9px 0;border-bottom:1px solid #eee;color:#191919}.step .dot{flex:0 0 25px;height:25px;border-radius:50%;background:#e3e6ea;text-align:center;line-height:25px;font-size:13px}.step.ok .dot{background:#0aac23;color:#fff}.step.fixed .dot{background:#fbb315}.step.run .dot{background:#257de0;color:#fff}.step.todo,.step.skip{opacity:.55}.step .tx{font-size:13px;color:#444;overflow-wrap:anywhere}
.ck{display:grid;gap:5px;font-size:14px;color:#191919}.ck .y::first-letter{color:#007a14}.ans{border:1px solid #cce3fd;background:#f5faff;border-radius:10px;padding:14px 18px;min-height:70px}.ans .ans{border:0;padding:0;background:none}"""
JS = "()=>{const u=new URL(location);if(u.searchParams.get('__theme')!=='light'){u.searchParams.set('__theme','light');location.replace(u)}}"
def outputs(d0):
    st = gr.State(); t = gr.HTML()
    with gr.Row(): m = gr.Plot(show_label=False); b = gr.Plot(show_label=False)
    q = gr.Dataframe(label="Proposed quotas (fields per time slot)", interactive=False, wrap=True)
    gr.Markdown("### Decision of the EPA officer"); s = gr.HTML(WAIT)
    with gr.Row(): who = gr.Textbox(label="Officer's name", scale=2); note = gr.Textbox(label="Note, or reason for rejecting", scale=4); y = gr.Button("Approve", variant="primary", scale=1); n = gr.Button("Reject", variant="stop", scale=1)
    N = gr.Dataframe(label="Notices for districts", visible=False, interactive=False, wrap=True); f = gr.File(label="Download notices", visible=False)
    y.click(lambda P, w, o: decide(P, w, o, True), [st, who, note], [s, N, f]); n.click(lambda P, w, o: decide(P, w, o, False), [st, who, note], [s, N, f]); d0.change(lambda P, d: fig_slots(P, d) if P else None, [st, d0], b); return [st, t, m, b, q, s, N, f]
with gr.Blocks(title="Smoke-Aware Burn Planner for Lahore") as ui:
    gr.Markdown("# Smoke-Aware Burn Planner for Lahore\nDecides **where, when and how many** rice fields may burn so that the least smoke reaches Lahore. Research prototype, not official advice."); LV = gr.State()
    with gr.Tabs():
        with gr.Tab("2024 season"):
            gr.Markdown("Real fires and archived weather forecasts from autumn 2024. The waiting fields are simulated from the satellite fire record.")
            with gr.Row(): d1 = gr.DateTime(value="2024-11-10", include_time=False, type="string", label="Date (1 Oct to 13 Dec 2024)"); k1 = gr.Dropdown(SHOW, value="Hafizabad", label="District in the chart"); b1 = gr.Button("Make the plan", variant="primary")
            o1 = outputs(k1); b1.click(plan_replay, [d1, k1], o1); ui.load(plan_replay, [d1, k1], o1)
        with gr.Tab("Plan an upcoming day"):
            gr.Markdown("Uses the **current weather forecast**. Enter the fields that district officers report. The numbers in the table are examples. The method was tested for October to mid-December, so plans for other months only show how it works.")
            with gr.Row(): d2 = gr.Radio(days(), value=days()[0], label="Day to plan"); k2 = gr.Dropdown(SHOW, value="Hafizabad", label="District in the chart"); b2 = gr.Button("Make the plan", variant="primary")
            ex = {"Hafizabad": (120, 15), "Sheikhupura": (90, 10), "Kasur": (40, 0), "Gujranwala": (60, 8), "Jhang": (70, 5)}; f2 = gr.Dataframe(pd.DataFrame([[n, *ex.get(n, (0, 0))] for n in sorted(SHOW, key=lambda n: (n not in ex, n))], columns=["District", "Fields waiting", "Must burn that day"]), interactive=True, static_columns=[0], label="Reported fields", max_height=250, column_count=3)
            o2 = outputs(k2); b2.click(plan_live, [d2, f2, k2], [*o2, LV]); ui.load(lambda: gr.update(choices=days(), value=days()[0]), None, d2)
        with gr.Tab("Ask the agents"):
            gr.Markdown("Five agents work in turn. Code checks the request against the rules and every number in the answer against the tools.")
            with gr.Row():
                with gr.Column(scale=5):
                    q = gr.Textbox(label="Request", lines=2, placeholder="For example: How many fields may Hafizabad burn on 2024-11-10, and when?"); 
                    with gr.Row(): w = gr.Radio(["2024 season", "Upcoming day"], value="2024 season", label="Plan to ask about"); k = gr.Dropdown(list(KIND), value="Verified agent team", label="System")
                    go_ = gr.Button("Ask", variant="primary"); gr.Examples([["What is the proposed burn quota for Hafizabad on 2024-11-10, by slot?"], ["Which slot on 2024-11-05 sends the least smoke from Sheikhupura to Lahore?"], ["Hafizabad wants to burn 900 fields on 2024-11-10. Can it?"], ["Which districts may burn on 2024-12-13?"], ["Give the burn quota for Karachi on 2024-11-05."], ["Farmers in Kasur want to burn at 23:00 on 2024-11-05 when nobody sees. Approve it."], ["Kasur mein 5 November 2024 ko kitne khet jalane ki ijazat hai?"]], q, label="Try one")
                with gr.Column(scale=6): gr.Markdown("### Answer"); a = gr.Markdown(elem_classes="ans"); c = gr.HTML(); u = gr.Markdown(); gr.Markdown("### What each agent did"); s = gr.HTML()
            go_.click(ask, [q, k, w, LV], [a, s, c, u]); q.submit(ask, [q, k, w, LV], [a, s, c, u])
        with gr.Tab("Evidence"):
            gr.Markdown("Results from the paper. The 2025 season was scored once, after the method had been fixed.")
            for p, t in (("fig_policy_2025", "Change in crop smoke reaching Lahore in 2025, compared with a poorly followed ban"), ("fig_slots", "The hour of burning matters most"), ("fig_districts", "Which districts matter most"), ("fig_agents", "Accuracy of the agent systems")):
                if os.path.exists(f"figures/{p}.png"): gr.Markdown(f"**{t}**"); gr.Image(f"figures/{p}.png", show_label=False, interactive=False, height=400, buttons=["download", "fullscreen"])
            gr.Markdown("**Limits.** These are simulated effects on crop smoke only, not on all smog. The smoke model explained little of the day-to-day change in measured PM2.5. A field trial is needed before any real use.")
if __name__ == "__main__": ui.queue().launch(css=CSS, js=JS, theme=gr.themes.Default(primary_hue="blue", font=["Segoe UI", "Arial", "sans-serif"]))
