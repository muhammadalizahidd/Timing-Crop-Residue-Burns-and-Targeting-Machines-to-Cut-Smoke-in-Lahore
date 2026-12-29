"""Web app. Run:  venv\\Scripts\\python server.py   then open http://127.0.0.1:7860   (landing page; the planner is at /app, the earlier Gradio version at /classic)"""
import json, importlib, mimetypes, os
import app as G                                                          # planning, approval and Gradio code; sets the folder and path
import numpy as np, pandas as pd, gradio as gr, uvicorn, kb, team, replay, llm, tools, planner, routes
from fastapi import FastAPI, HTTPException, Request, Depends; from starlette.middleware.trustedhost import TrustedHostMiddleware; from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, RedirectResponse; from fastapi.staticfiles import StaticFiles; from pydantic import BaseModel, Field
api = FastAPI(title="Burn planner"); BOT = kb.KB(); mimetypes.add_type("text/javascript", ".js")
api.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
@api.middleware("http")
async def local_only(r: Request, go):
    """The app writes approvals and uses the owner's API key, so other websites may not call it."""
    o = r.headers.get("origin")
    if r.method not in ("GET", "HEAD") and o and o.split("//")[-1] != r.headers.get("host"): return JSONResponse(dict(detail="Not allowed"), 403)
    return await go(r)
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
EV = evidence(); routes.GEO["v"], routes.UR["v"] = G.GEO, G.UR; api.include_router(routes.r)
@api.get("/api/public")
def public():
    """What the landing page needs: the map, the average smoke by district and hour, and the results of the study."""
    k = planner.CLIM*1e6; return dict(geo=G.GEO, names=G.SHOW, smoke=k.round(1).tolist(), evidence=EV)
class AskIn(BaseModel): q: str = Field(max_length=600); ws: str = ""; day: str = ""
@api.post("/api/ask")
def ask(b: AskIn, u=Depends(routes.person)):
    if not b.q.strip(): raise HTTPException(400, "Type a question first.")
    ctx = replay
    if b.ws: w = routes.ws(b.ws); d = routes.date_of(b.day); routes.plannable(w, d); ctx = routes.PlanCtx(w, d)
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
@api.get("/app")
def planner_app(): return FileResponse("web/app.html", headers={"Cache-Control": "no-cache"})
@api.get("/classic")
def classic(): return RedirectResponse("/classic/?__theme=light")
api.mount("/web", StaticFiles(directory="web"), name="web")
api = gr.mount_gradio_app(api, G.ui, path="/classic", css=G.CSS, theme=gr.themes.Default(primary_hue="blue", font=["Segoe UI", "Arial", "sans-serif"]))
if __name__ == "__main__": print(f"Open http://127.0.0.1:{os.environ.get('PORT', 7860)}"); uvicorn.run(api, host="127.0.0.1", port=int(os.environ.get("PORT", 7860)), log_level="warning")
