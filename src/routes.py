"""HTTP routes of the planning system. Every rule that matters is enforced here or in store.py, not only in the browser."""
import json, functools, threading, time, collections, datetime as dt, numpy as np
from fastapi import APIRouter, HTTPException, Request, Response, Depends, Query
from pydantic import BaseModel, Field
import planner as P, workspace as W, store, sample, advisor, report_pdf, simlab, sim, team

r = APIRouter(prefix="/api"); GEO = {}; UR = {}          # filled by server.py
WS = {}; WLK = threading.Lock(); CACHE = collections.OrderedDict(); CLK = threading.Lock(); TRIES = collections.defaultdict(list)
def ws(name):
    if name not in ("live", "practice"): raise HTTPException(404, "Unknown workspace.")
    with WLK:
        if name not in WS: WS[name] = W.Live() if name == "live" else W.Practice(); WS[name].db.backup()
        return WS[name]
def accounts(): return ws("live").db
def person(req: Request):
    u = accounts().user(req.cookies.get("burn_session"))
    if not u: raise HTTPException(401, "Please sign in.")
    return u
def officer(u=Depends(person)):
    if u["role"] != "officer": raise HTTPException(403, "Only an EPA officer can do this.")
    return u
def guard(f):
    @functools.wraps(f)
    def g(*a, **k):
        try: return f(*a, **k)
        except store.Conflict as e: raise HTTPException(409, str(e))
    return g
def date_of(s):
    try: return dt.date.fromisoformat(s)
    except ValueError: raise HTTPException(400, "The date is not valid.")
def cached(key, f):
    with CLK:
        if key in CACHE: CACHE.move_to_end(key); return CACHE[key]
    v = f()
    with CLK:
        CACHE[key] = v
        while len(CACHE) > 60: CACHE.popitem(last=False)
    return v
def plannable(w, d):
    if d not in w.days(): raise HTTPException(400, f"Plans can be made for {w.days()[0]}" + (f" to {w.days()[-1]}." if len(w.days()) > 1 else "."))

# ---------- people ----------
class Account(BaseModel): name: str = Field(max_length=80); password: str = Field(max_length=200); role: str = "officer"
class SignIn(BaseModel): name: str = Field(max_length=80); password: str = Field(max_length=200)
@r.get("/me")
def me(req: Request): db = accounts(); return dict(user=db.user(req.cookies.get("burn_session")), first=db.one("SELECT 1 FROM users") is None)
def cookie(res, t): res.set_cookie("burn_session", t, httponly=True, samesite="strict", max_age=12 * 3600, path="/")
@r.post("/account/first")
@guard
def first(b: Account, res: Response): accounts().add_user(b.name, "officer", b.password, first=True); cookie(res, accounts().login(b.name, b.password)); return dict(ok=True)
@r.post("/account")
@guard
def add(b: Account, u=Depends(officer)):
    if b.role not in ("officer", "staff"): raise HTTPException(400, "Choose a role.")
    accounts().add_user(b.name, b.role, b.password); return dict(ok=True)
@r.get("/accounts")
def people(u=Depends(officer)): return accounts().rows("SELECT name, role, created FROM users ORDER BY name")
@r.post("/login")
def login(b: SignIn, res: Response):
    k = b.name.strip().lower()[:80]; t0 = time.time(); TRIES[k] = [t for t in TRIES[k] if t0 - t < 300]
    if len(TRIES[k]) >= 6: raise HTTPException(429, "Too many wrong attempts. Try again in five minutes.")
    t = accounts().login(b.name, b.password)
    if not t: TRIES[k].append(t0); raise HTTPException(401, "The name or the password is wrong.")
    TRIES.pop(k, None); cookie(res, t); return dict(ok=True)
@r.post("/logout")
def logout(req: Request, res: Response): accounts().logout(req.cookies.get("burn_session")); res.delete_cookie("burn_session", path="/"); return dict(ok=True)

# ---------- one day ----------
def setup(w, d):
    w.prepare(d); q = w.queue(d); K, n, label = w.weather(d); s = w.db.settings(); return q, K, n, label, s
def recommend(w, d, q, K, label, s):
    k = (w.kind, "rec", str(d), q.tobytes(), K.tobytes(), s["budget"], s["machines"], label)
    return cached(k, lambda: P.day_plan(q, K[:, :3], s["budget"] * P.ban_day(), s["machines"], midday=label == "average"))
def pct(v): return round(100 * v / P.ban_day(), 1)
def warnings(q, X, M, k0, s):
    o = []; v = pct(P.smoke(X, k0)); due = np.maximum(0, q[:, 0] - M - X.sum(1)); cap = np.maximum(P.caps(), q[:, 0])
    if v > 100 * s["budget"]: o.append(dict(code="budget", text=f"The plan uses {v}% smoke and the limit is {100 * s['budget']:.0f}%."))
    if due.sum(): o.append(dict(code="due", text=f"{int(due.sum())} fields that are due today are not in the plan: " + ", ".join(P.SHOW[i] for i in np.where(due)[0]) + "."))
    hot = [P.SHOW[i] for i in np.where(X.sum(1) > np.floor(cap))[0]]
    if hot: o.append(dict(code="district", text=f"More fields than 1.5 times the busiest fire day of 2023-24: {', '.join(hot)}."))
    late = np.where(k0[:, 3] > 1.5 * k0.min(1), X[:, 3], 0)                  # some far districts send almost nothing to Lahore at any hour
    if late.sum(): o.append(dict(code="evening", text=f"{int(late.sum())} fields would burn after 17:00, when more of their smoke reaches Lahore: {', '.join(P.SHOW[i] for i in np.where(late)[0])}."))
    return o
def shape_plan(p):
    if not p: return None
    b = json.loads(p["body"]) if isinstance(p["body"], str) else p["body"]; return {k: p[k] for k in ("id", "day", "version", "source", "reason", "who", "at", "approved", "note", "officer", "decided")} | dict(body=b)
@r.get("/w/{name}")
def overview(name: str, u=Depends(person)):
    w = ws(name); return dict(user=u, today=str(w.today()), days=[str(d) for d in w.days()], settings=w.db.settings(), ban_day=P.ban_day(), geo=GEO["v"], names=P.SHOW, urdu=UR["v"], caps=[int(c) for c in P.caps()], spans=[s[0] for s in W.SPANS], season=in_season(w.today()), pdf=report_pdf.browser() is not None)
def in_season(d): return (10, 1) <= (d.month, d.day) <= (12, 13)
@r.get("/w/{name}/day/{day}")
def one_day(name: str, day: str, u=Depends(person)):
    w = ws(name); d = date_of(day); plannable(w, d); q, K, n, label, s = setup(w, d); k0 = K[:, 0]; X, M = recommend(w, d, q, K, label, s); L = P.limits(q, X, M, k0, s["budget"] * P.ban_day()); p = shape_plan(w.db.latest(day)); c = w.db.one("SELECT * FROM closes WHERE day=?", day)
    wait = q.sum(1).tolist(); stale = bool(p and (p["body"]["waiting"] != wait or p["body"]["due"] != q[:, 0].tolist()) and not c)
    return dict(day=day, weather=label, forecast_days=n, season=in_season(d), settings=s, k0=(k0 * 1e6).round(3).tolist(), usual=(P.BAD * 1e6).round(3).tolist(),
                spans=[[int(q[i, (0 if a is None else a + 1):b + 1].sum()) for _, a, b in W.SPANS] for i in range(P.N)], waiting=wait, due=q[:, 0].tolist(), limits=L,
                recommended=dict(burn=X.tolist(), machine=M.tolist(), smoke=pct(P.smoke(X, k0)), warnings=warnings(q, X, M, k0, s)), plan=p, stale=stale, closed=c and dict(body=json.loads(c["body"]), who=c["who"], at=c["at"]), open_before=w.db.open_before(day))
class Report(BaseModel): day: str; rows: list[tuple[str, int, int]] = Field(max_length=200)        # district, span, fields
@r.post("/w/{name}/report")
@guard
def report(name: str, b: Report, u=Depends(person)):
    w = ws(name); d = date_of(b.day); plannable(w, d); w.prepare(d); o = []
    for n, k, v in b.rows:
        if n not in W.IDN: raise HTTPException(400, f"Unknown district: {n[:40]}")
        if not 0 <= k < len(W.SPANS) or not 0 <= v <= 100000: raise HTTPException(400, f"{n}: enter a whole number from 0 to 100,000.")
        _, a, z = W.SPANS[k]; o.append((n, "" if a is None else str(d + dt.timedelta(a)), str(d + dt.timedelta(z)), v))
    w.db.report(b.day, o, u["name"]); return dict(ok=True)
class Settings(BaseModel): budget: float | None = Field(None, ge=.1, le=5); machines: int | None = Field(None, ge=0, le=100000); acres: float | None = Field(None, ge=0, le=1000)
@r.post("/w/{name}/settings")
@guard
def settings(name: str, b: Settings, u=Depends(officer)): w = ws(name); w.db.set(u["name"], **b.model_dump(exclude_unset=True)); return w.db.settings()
class PlanIn(BaseModel): day: str; burn: list[tuple[int, int, int, int]]; machine: list[int]; source: str = "officer"; base: int | None = None
def matrix(w, d, b):
    q, K, n, label, s = setup(w, d); X, M = np.array(b.burn), np.array(b.machine)
    if X.shape != (P.N, 4) or M.shape != (P.N,) or X.min() < 0 or M.min() < 0 or X.max() > 100000 or M.max() > 100000: raise HTTPException(400, "The plan is not complete.")
    over = np.where(X.sum(1) + M > q.sum(1))[0]
    if len(over): raise HTTPException(400, f"{P.SHOW[over[0]]}: the plan has more fields than are waiting.")
    if M.sum() > s["machines"]: raise HTTPException(400, f"The machines can clear {s['machines']} fields a day; the plan uses {int(M.sum())}.")
    return q, K, n, label, s, X, M
def plan_body(q, X, M, k0, s, label, R):
    return dict(burn=X.tolist(), machine=M.tolist(), k0=(k0 * 1e6).round(3).tolist(), waiting=q.sum(1).tolist(), due=q[:, 0].tolist(), budget=s["budget"], machines=s["machines"], acres=s["acres"], weather=label, smoke=pct(P.smoke(X, k0)), optimizer=dict(burn=R[0].tolist(), machine=R[1].tolist(), smoke=pct(P.smoke(R[0], k0))), midday=pct(P.smoke(P.at_midday(X), k0)), usual=pct(P.usual(X)), warnings=warnings(q, X, M, k0, s)) | (dict(sample=True) if s["sample"] else {})
@r.post("/w/{name}/plan")
@guard
def save(name: str, b: PlanIn, u=Depends(person)):
    w = ws(name); d = date_of(b.day); plannable(w, d); q, K, n, label, s, X, M = matrix(w, d, b); k0 = K[:, 0]; R = recommend(w, d, q, K, label, s)
    src = "optimizer" if np.array_equal(X, R[0]) and np.array_equal(M, R[1]) else b.source if b.source in ("officer", "fast", "machines", "retimed") else "officer"
    body = plan_body(q, X, M, k0, s, label, R)
    w.db.save_plan(b.day, src, body, "", u["name"], b.base); return shape_plan(w.db.latest(b.day))
class Decide(BaseModel): plan: int; approve: bool; note: str = Field("", max_length=400)
@r.post("/w/{name}/decide")
@guard
def decide(name: str, b: Decide, u=Depends(officer)):
    w = ws(name); p = w.db.one("SELECT * FROM plans WHERE id=?", b.plan)
    if not p: raise HTTPException(404, "This plan does not exist.")
    body = json.loads(p["body"]); note = b.note.strip(); d = date_of(p["day"]); plannable(w, d)
    if not b.approve and not note: raise HTTPException(400, "Give a reason for rejecting the plan.")
    if b.approve:
        o = w.db.open_before(p["day"])
        if o: raise store.Conflict(f"Close {o} first, so that fields already burned are not planned twice.")
        q = w.queue(d)
        if body["waiting"] != q.sum(1).tolist() or body["due"] != q[:, 0].tolist(): raise store.Conflict("The waiting fields changed after this plan was saved. Save the plan again.")
        if not np.sum(body["burn"]) and not np.sum(body["machine"]): raise HTTPException(400, "The plan has no fields.")
        if body["smoke"] > 100 * body["budget"] and not note: raise HTTPException(400, "This plan is over the smoke limit. Write the reason before you approve it.")
    w.db.decide(b.plan, b.approve, note, u["name"]); return shape_plan(w.db.latest(p["day"]))
class Close(BaseModel): day: str; done: dict[str, tuple[int, int, int]]
@r.post("/w/{name}/close")
@guard
def close(name: str, b: Close, u=Depends(person)):
    w = ws(name); d = date_of(b.day)
    if d > w.today(): raise HTTPException(400, "A day can be closed on that day or later, not before.")
    if any(n not in W.IDN or min(v) < 0 for n, v in b.done.items()): raise HTTPException(400, "Check the numbers entered.")
    o = w.db.open_before(b.day)
    if o: raise store.Conflict(f"Close {o} first.")
    w.db.close(b.day, {n: list(v) for n, v in b.done.items() if any(v)}, u["name"]); return dict(ok=True, today=str(w.today()))
@r.get("/w/{name}/closing/{day}")
def closing(name: str, day: str, u=Depends(person)):
    w = ws(name); d = date_of(day)
    if d > w.today(): raise HTTPException(400, "This day has not started yet.")
    p = shape_plan(w.db.latest(day)); q = w.queue(d).sum(1).tolist(); ok = p and p["approved"]; return dict(day=day, waiting=q, planned=[[sum(x), m] for x, m in zip(p["body"]["burn"], p["body"]["machine"])] if ok else [[0, 0]] * P.N, approved=bool(ok))

# ---------- comparison, three weeks, questions ----------
class Compare(PlanIn): explain: bool = False
@r.post("/w/{name}/compare")
def compare(name: str, b: Compare, u=Depends(person)):
    w = ws(name); d = date_of(b.day); plannable(w, d); q, K, n, label, s, X, M = matrix(w, d, b); k0 = K[:, 0]; R = recommend(w, d, q, K, label, s); T = P.retime(X, k0)
    mk = lambda x, m: dict(fields=int(x.sum()), machine=int(m.sum()), smoke_percent=pct(P.smoke(x, k0))); o = dict(your_plan=mk(X, M), optimizer_plan=mk(*R), same_fields_best_times=mk(T, M), same_fields_at_midday=mk(P.at_midday(X), M), same_fields_at_usual_hours=dict(smoke_percent=pct(P.usual(X))), warnings=[z["text"] for z in warnings(q, X, M, k0, s)], limit_percent=round(100 * s["budget"]))
    return o | dict(retimed=T.tolist()) | (dict(advice=advisor.compare(o)) if b.explain else {})
def three_weeks(w, d):
    q, K, n, label, s = setup(w, d); p = shape_plan(w.db.latest(str(d))); mid = label == "average"; R = recommend(w, d, q, K, label, s); T = (np.array(p["body"]["burn"]), np.array(p["body"]["machine"])) if p and p["approved"] != 0 and p["body"]["waiting"] == q.sum(1).tolist() else R; b = s["budget"] * P.ban_day()
    def go():
        o = {}
        for k, title in P.OPTIONS.items():
            if k == "machines" and not s["machines"]: continue
            z = P.season_plan(q, K, b, s["machines"], k, T if k == "smoke" else None, mid); X, M, U = z["burn"], z["machine"], z["unplaced"]; use = [h for h in range(P.HORIZON) if X[:, h].sum() or M[:, h].sum()]; sm = [pct(P.smoke(X[:, h], K[:, h])) for h in range(P.HORIZON)]
            o[k] = dict(title=title, burn=X.sum(2).tolist(), slots=X.argmax(2).tolist(), machine=M.tolist(), unplaced=U.tolist(), smoke=sm, today=dict(burn=X[:, 0].tolist(), machine=M[:, 0].tolist()), last=str(d + dt.timedelta(use[-1])) if use else None, fields=int(X.sum()), machines=int(M.sum()), missing=int(U.sum()), total=round(sum(sm), 1))
        return o
    O = cached((w.kind, "3w", str(d), q.tobytes(), K.tobytes(), T[0].tobytes(), T[1].tobytes(), s["budget"], s["machines"]), go); best = min(O, key=lambda k: (O[k]["missing"], O[k]["total"]))
    return O, best, n, label, q, s, T, K
@r.get("/w/{name}/season/{day}")
def season(name: str, day: str, u=Depends(person)):
    w = ws(name); d = date_of(day); plannable(w, d); O, best, n, label, q, s, *_ = three_weeks(w, d)
    return dict(day=day, days=[str(d + dt.timedelta(h)) for h in range(P.HORIZON)], options=O, suggested=best, forecast_days=n, weather=label, waiting=int(q.sum()), typical=typical(), done=done(w))
@functools.lru_cache(None)
def typical():
    """Usual burning by district from satellite fires, 2023-25: share per day, and the busiest three weeks."""
    f = sim._f; o = []; a = dt.date(2024, 10, 1); fmt = lambda t: (a + dt.timedelta(int(t))).strftime("%d %b").lstrip("0")
    for n, j in zip(P.SHOW, P.IDX):
        c = np.mean([np.bincount(f.t[(f.d == j) & (f.y == y)], minlength=sim.ND) for y in (2023, 2024, 2025)], 0); i = int(np.convolve(c, np.ones(21), "valid").argmax()); o.append(dict(name=n, daily=c.round(1).tolist(), start=fmt(i), end=fmt(i + 20), from_=i, share=round(100 * c[i:i + 21].sum() / max(c.sum(), 1))))
    return o
def done(w): return w.db.rows("SELECT day, kind, -SUM(delta) n FROM movements WHERE kind IN('burned','machine','other') GROUP BY day, kind ORDER BY day")
@r.post("/w/{name}/season/{day}/explain")
def explain(name: str, day: str, u=Depends(person)):
    w = ws(name); d = date_of(day); plannable(w, d); O, best, n, label, q, s, *_ = three_weeks(w, d)
    if not q.sum(): raise HTTPException(400, "No fields are waiting. Enter the waiting fields first.")
    f = dict(first_day=day, forecast_until=str(d + dt.timedelta(max(n, 1) - 1)), fields_waiting=int(q.sum()), daily_limit_percent=round(100 * s["budget"]), machine_fields_per_day=s["machines"], suggested=O[best]["title"], fields_without_a_date=O[best]["missing"], options={o["title"]: dict(fields_burned=o["fields"], fields_cleared_by_machine=o["machines"], smoke_percent_total=o["total"], last_day=o["last"], fields_without_a_date=o["missing"]) for o in O.values()}); return advisor.options(f)
class Ask(BaseModel): q: str = Field(min_length=1, max_length=600); day: str
@r.post("/w/{name}/ask")
def ask(name: str, b: Ask, u=Depends(person)):
    w = ws(name); d = date_of(b.day); plannable(w, d); O, best, n, label, q, s, T, K = three_weeks(w, d); X, M = T; k0 = K[:, 0]; p = w.db.latest(b.day); st = "approved" if p and p["approved"] == 1 else "saved, not approved" if p and p["approved"] is None else "proposal of the optimizer, not saved"
    f = dict(day=b.day, plan_status=st, weather_source=label, fields_waiting=int(q.sum()), fields_burning=int(X.sum()), fields_by_machine=int(M.sum()), smoke_percent=pct(P.smoke(X, k0)), budget_percent=round(100 * s["budget"]), machine_fields_per_day=s["machines"], three_week_plan={o["title"]: dict(fields_burned=o["fields"], cleared_by_machine=o["machines"], without_a_date=o["missing"], smoke_percent_total=o["total"], last_day=o["last"]) for o in O.values()},
             districts={P.SHOW[i]: dict(waiting=int(q[i].sum()), due_today=int(q[i, 0]), due_within_a_week=int(q[i, :8].sum()), burn={P.SLOTS[k]: int(v) for k, v in enumerate(X[i]) if v}, machine=int(M[i]), cleanest_time=P.SLOTS[int(k0[i].argmin())]) for i in range(P.N) if q[i].sum()}); return advisor.ask(b.q.strip(), f)
class PlanCtx:
    """Shows the plan on screen to the tested five-agent team, through the same tools the team always had."""
    def __init__(s, w, d):
        _, _, _, _, s.q, _, s.T, K = three_weeks(w, d); s.k0 = K[:, 0] * 1e6; s.names = P.NAMES; s.day = s.first = s.last = str(d); s.today = f"The plan is for {s.day}. Use {s.day} if the request says today, tomorrow or gives no date."; s.i = {n: i for i, n in enumerate(P.NAMES)}
    def _ok(s, day): return None if day == s.day else "ERROR: only " + s.day
    def smoke(s, day=None): return s.k0
    def forecast(s, day, n): return s._ok(day) or json.dumps(dict(district=n, date=day, smoke_index_by_slot={a: round(float(v), 1) for a, v in zip(P.SLOTS, s.k0[s.i[n]])}))
    def ranking(s, day): m = s.k0.mean(1); return s._ok(day) or json.dumps(dict(date=day, ranking=[[P.SHOW[i], round(float(m[i]), 1)] for i in np.argsort(-m)]))
    def inventory(s, day, n): return s._ok(day) or json.dumps(dict(district=n, date=day, fields_waiting=int(s.q[s.i[n]].sum()), fields_due_within_2_days=int(s.q[s.i[n], :3].sum())))
    def inventory_all(s, day): o = {P.SHOW[i]: int(v) for i, v in enumerate(s.q.sum(1)) if v}; return s._ok(day) or json.dumps(dict(date=day, total=sum(o.values()), by_district=o))
    def optimise(s, day): return s._ok(day) or json.dumps(dict(date=day, quotas={P.NAMES[i]: {P.SLOTS[k]: int(v) for k, v in enumerate(x) if v} for i, x in enumerate(s.T[0]) if x.sum()}))

# ---------- records and PDF ----------
@r.get("/w/{name}/records")
def records(name: str, u=Depends(person)):
    db = ws(name).db; P_ = db.rows("SELECT p.id,p.day,p.version,p.source,p.who,p.at,p.body,d.approved,d.note,d.who officer,d.at decided FROM plans p LEFT JOIN decisions d ON d.plan=p.id ORDER BY p.day DESC,p.version DESC"); C = {c["day"]: c for c in db.rows("SELECT * FROM closes")}; o = {}
    for p in P_: b = json.loads(p.pop("body")); o.setdefault(p["day"], dict(day=p["day"], versions=[], closed=None))["versions"].append(p | dict(fields=int(np.sum(b["burn"])), machine=int(np.sum(b["machine"])), smoke=b["smoke"], budget=round(100 * b["budget"])))
    for d, c in C.items(): b = json.loads(c["body"]); t = np.sum(list(b.values()), 0).tolist() if b else [0, 0, 0]; o.setdefault(d, dict(day=d, versions=[], closed=None))["closed"] = dict(burned=t[0], machine=t[1], other=t[2], who=c["who"], at=c["at"], plan=c["plan"])
    return sorted(o.values(), key=lambda x: x["day"], reverse=True)
def plan_row(db, i):
    p = db.one("SELECT p.*, d.approved, d.note, d.who officer, d.at decided FROM plans p LEFT JOIN decisions d ON d.plan=p.id WHERE p.id=?", i)
    if not p: raise HTTPException(404, "This plan does not exist.")
    return shape_plan(p)
@r.get("/w/{name}/plan/{i}")
def plan(name: str, i: int, u=Depends(person)): db = ws(name).db; p = plan_row(db, i); c = db.one("SELECT * FROM closes WHERE day=? AND plan=?", p["day"], i); return p | dict(closed=c and json.loads(c["body"]))
@r.get("/w/{name}/pdf/{i}")
def pdf(name: str, i: int, u=Depends(person)):
    p = plan_row(ws(name).db, i)
    try: b = report_pdf.pdf(report_pdf.page(p, GEO["v"], UR["v"], name == "practice"))
    except Exception as e: raise HTTPException(503, str(e) if isinstance(e, RuntimeError) else "The PDF could not be made.")
    return Response(b, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="burn_plan_{p["day"]}_v{p["version"]}{"_practice" if name == "practice" else ""}.pdf"'})
@r.post("/practice/reset")
def reset(u=Depends(officer)): ws("practice").reset(); return dict(ok=True)

@r.post("/w/{name}/sample")
@guard
def sample_load(name: str, u=Depends(officer)): return sample.load(ws(name))
@r.post("/w/{name}/sample/clear")
@guard
def sample_clear(name: str, u=Depends(officer)):
    if not sample.on(ws(name)): raise store.Conflict("No sample data is loaded here.")
    sample.clear(ws(name)); return dict(ok=True)

# ---------- simulation ----------
class Sim(BaseModel): year: int = Field(ge=2018, le=2025); policy: str; budget: float | None = Field(None, ge=.1, le=5); machines: float = Field(0, ge=0, le=.3); farmers: str = "rule"; seed: int = Field(0, ge=0, le=99)
@r.get("/sim")
def sim_options(u=Depends(person)): return dict(seasons=simlab.SEASONS, policies=simlab.POLICIES, farmers=simlab.FARMERS, names=P.SHOW, geo=GEO["v"])
@r.post("/sim")
def simulate(b: Sim, u=Depends(person)):
    if b.policy not in simlab.POLICIES or b.farmers not in simlab.FARMERS: raise HTTPException(400, "Choose a policy and a kind of farmer.")
    return simlab.season(b.year, b.policy, b.budget if b.policy == "sched" else None, b.machines, b.farmers, b.seed)
