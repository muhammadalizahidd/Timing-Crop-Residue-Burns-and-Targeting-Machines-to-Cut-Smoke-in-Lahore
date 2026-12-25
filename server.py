"""Web app. Run:  venv\\Scripts\\python server.py   then open http://127.0.0.1:7860   (the Gradio version is at /classic)"""
import json, uuid, importlib, collections, threading, datetime as dt, re, os
import app as G                                                          # planning, approval and Gradio code; sets the folder and path
import numpy as np, pandas as pd, gradio as gr, uvicorn, kb, team, live, replay, llm, tools
from fastapi import FastAPI, HTTPException, Request; from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, RedirectResponse; from fastapi.staticfiles import StaticFiles; from pydantic import BaseModel, Field
api = FastAPI(title="Burn planner"); PLANS = collections.OrderedDict(); LK = threading.Lock(); BOT = kb.KB()
@api.middleware("http")
async def local_only(r: Request, go):
    """The app writes approvals and uses the owner's API key, so other websites may not call it."""
    o = r.headers.get("origin")
    if r.method == "POST" and o and o.split("//")[-1] != r.headers.get("host"): return JSONResponse(dict(detail="Not allowed"), 403)
    return await go(r)
def keep(ctx, P):
    i = uuid.uuid4().hex[:12]
    with LK:
        PLANS[i] = (ctx, P)
        while len(PLANS) > 300: PLANS.popitem(last=False)
    return i
def pack(ctx, P): return dict(id=keep(ctx, P), day=P["day"], cut=P["cut"], noon=P["noon"], districts=[dict(name=n, smoke=[round(float(v), 1) for v in k], quota=[int(v) for v in x], waiting=int(w)) for n, k, x, w in zip(G.SHOW, P["K"], P["X"], P["inv"])])
def season():
    o = []
    for k in range((dt.date(2024, 12, 13)-dt.date(2024, 10, 1)).days+1): d = (dt.date(2024, 10, 1)+dt.timedelta(k)).isoformat(); P = G.make_plan(replay, d); o.append([d, int(sum(P["inv"])), int(P["X"].sum())])
    return o
def evidence():
    f = importlib.import_module("13_figures"); H = pd.read_csv("results/holdout_2025.csv").fillna({"mode": ""}); pol = []
    for k, l in f.LAB: m, lo, hi = f.boot(H, k); pol.append(dict(name=l, mean=round(float(m)), lo=round(float(lo)), hi=round(float(hi)), sched=k[0] == "sched"))
    sm = [np.mean(tools.sim.loadK(y), 0)[tools.sim.PK].mean((0, 1)) for y in (2023, 2024, 2025)]; sl = [round(float(np.mean([a[s]/a[1] for a in sm])), 1) for s in range(4)]
    d = json.load(open("results/district_share.json")); dist = sorted(([replay.nice(n), *v] for n, v in d.items()), key=lambda r: -r[1])[:6]; ag = []; p = "results/team_test_runs.jsonl"
    if os.path.exists(p):
        r = pd.read_json(p, lines=True)
        if "score" in r and r.score.notna().all():
            for s, n in (("verified", "Verified agent team"), ("single_verified", "Single agent, same checks"), ("single_tools", "Single agent with tools"), ("code_only", "Code only, no AI"), ("multi", "First team, no checks"), ("single_no_tools", "Single agent, no tools")): q = r[r.system == s]; ag.append([n, int((q.score >= 4).sum()), len(q)])
    r = pd.concat(pd.read_csv(q).fillna({"mode": ""}) for q in ("results/machines_dev.csv", "results/holdout_2025.csv")); r = r[r.machines == 0].groupby(["policy", "year"]).pak.mean(); t = pd.read_csv("results/more_seasons_table.csv", index_col=0)
    yrs = [[y, *[round(float(t.loc[n, str(y)] if y < 2023 else 100*(r[(k, y)]/r[("ban", y)]-1))) for n, k in (("Wind rule", "wind"), ("Midday rule", "midday"), ("Agentic schedule", "sched"))]] for y in range(2018, 2026)]
    return dict(seasons=yrs, policy=pol, slots=sl, districts=dist, agents=ag)
SE, EV = season(), evidence()
@api.get("/api/init")
def init(): return dict(geo=G.GEO, names=G.SHOW, season=SE, evidence=EV, days=G.days(), example={"Hafizabad": [120, 15], "Sheikhupura": [90, 10], "Kasur": [40, 0], "Gujranwala": [60, 8], "Jhang": [70, 5]})
@api.get("/api/plan")
def plan(day: str):
    if tools._day(day) is None: raise HTTPException(400, "Choose a date from 2024-10-01 to 2024-12-13.")
    return pack(replay, G.make_plan(replay, day))
class LiveIn(BaseModel): day: str; fields: dict[str, tuple[int, int]]
@api.post("/api/live")
def plan_live(b: LiveIn):
    F = {}
    for n, (w, u) in b.fields.items():
        i = tools._dist(n)
        if i is None: raise HTTPException(400, f"Unknown district: {n[:40]}")
        if not 0 <= u <= w <= 100000: raise HTTPException(400, f"{n}: the fields that must burn cannot be more than the fields waiting.")
        F[tools.NAMES[i]] = (w, u)
    if not any(w for w, _ in F.values()): raise HTTPException(400, "Enter the waiting fields for at least one district.")
    try: L = live.Live(b.day, F)
    except ValueError as e: raise HTTPException(400, str(e))
    except Exception: raise HTTPException(503, "The weather service did not answer. Please try again in a minute.")
    return pack(L, G.make_plan(L, L.day))
def get(i):
    if i not in PLANS: raise HTTPException(404, "This plan is no longer open. Please make it again.")
    return PLANS[i]
class Decision(BaseModel): id: str; officer: str = Field(max_length=80); note: str = Field("", max_length=400); approve: bool
@api.post("/api/decision")
def decision(b: Decision):
    _, P = get(b.id)
    try:
        with LK: now, N, _ = G.record(P, b.officer, b.note, b.approve)
    except ValueError as e: raise HTTPException(400, str(e))
    return dict(time=now, notices=[] if N is None else [dict(district=r[0], time=r[1], fields=int(r[2]), en=r[3], ur=r[4]) for r in N.itertuples(index=False)])
class AskIn(BaseModel): q: str = Field(max_length=600); plan: str = ""
@api.post("/api/ask")
def ask(b: AskIn):
    if not b.q.strip(): raise HTTPException(400, "Type a question first.")
    ctx = get(b.plan)[0] if b.plan else replay
    def run():
        try:
            for e in team.stream(b.q.strip(), ctx, model=llm.MODEL, spare=G.SPARE):
                yield json.dumps(dict(done=True, answer=e["answer"], checks=[[n, ok] for n, ok, _ in e["checks"]], seconds=round(e["latency"]), calls=e["calls"], tokens=e["tokens"], offline=e["offline"], models=e["models"]) if e.get("done") else dict(step=e["step"], title=e["title"], text=e["text"], status=e["status"]), ensure_ascii=False)+"\n"
        except Exception as e: print("ask failed:", type(e).__name__); yield json.dumps(dict(error="The agents could not finish this request. Please try again."))+"\n"
    return StreamingResponse(run(), media_type="application/x-ndjson")
class ChatIn(BaseModel): q: str = Field(max_length=600); history: list[dict[str, str]] = Field([], max_length=20)
@api.post("/api/chat")
def chat(b: ChatIn):
    if not b.q.strip(): raise HTTPException(400, "Type a question first.")
    return kb.answer(BOT, b.q, [dict(q=h.get("q", ""), a=h.get("a", "")) for h in b.history])
@api.get("/")
def home(): return FileResponse("web/index.html", headers={"Cache-Control": "no-cache"})
@api.get("/classic")
def classic(): return RedirectResponse("/classic/?__theme=light")
api.mount("/web", StaticFiles(directory="web"), name="web")
api = gr.mount_gradio_app(api, G.ui, path="/classic", css=G.CSS, theme=gr.themes.Default(primary_hue="blue", font=["Segoe UI", "Arial", "sans-serif"]))
if __name__ == "__main__": print("Open http://127.0.0.1:7860"); uvicorn.run(api, host="127.0.0.1", port=7860, log_level="warning")
