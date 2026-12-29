"""Checks of the planning system: planner, records, routes and PDF. No language model and no internet needed. Uses temporary databases only."""
import sys, os, json, tempfile, pathlib, datetime as dt, numpy as np
sys.path[:0] = [".", "src"]
import planner as P, workspace as W, store, advisor, kb, live, tools, sim, routes
bad = 0
def ok(name, cond, more=""):
    global bad; bad += not cond; print("ok  " if cond else "FAIL", name, "" if cond else more)
rng = np.random.default_rng(3); kb.MODELS.clear()

# ---- the planner without budget and machines is the paper's planner ----
L = live.Live.__new__(live.Live); L.names, L.clim, L.day = P.NAMES, P.CLIM, "x"; same = True
for t in range(3):
    K = P.blend(P.CLIM[:, None] * rng.lognormal(0, .8, (P.N, 3, 4))); w = rng.integers(0, 600, P.N); u = (w * rng.random(P.N) * .3).astype(int); L.K = K; L.fields = {n: (int(a), int(b)) for n, a, b in zip(P.NAMES, w, u)}
    q = json.loads(L.optimise("x"))["quotas"]; old = np.array([[q.get(n, {}).get(s, 0) for s in P.SLOTS] for n in P.NAMES]); Q = np.zeros((P.N, P.HORIZON), int); Q[:, 0] = u; Q[:, 10] = w - u; same &= np.array_equal(old, P.day_plan(Q, K)[0])
ok("no budget, no machines: same quotas as the paper's live planner", same)
r = json.loads(tools.optimise("2024-11-10"))["quotas"]; m = (tools.F["ready"] <= 40) & (tools.F["obs"] >= 40) & sim.PK[tools.F["d"]]; Q = np.zeros((P.N, P.HORIZON), int); pos = {j: i for i, j in enumerate(P.IDX)}
for d, x in zip(tools.F["d"][m], tools.F["dead"][m]): Q[pos[d], max(0, min(x - 40, 21))] += 1
G, dfr = tools.plan_costs(40, 3); cap = np.array([max(5, 1.5 * np.bincount(tools.F["obs"][tools.F["d"] == i], minlength=1).max(initial=0)) for i in P.IDX]); x = sim.lp(P.buckets(Q, 3), G[P.IDX], dfr[P.IDX], cap)[:, 0]
ok("2024-11-10 quotas unchanged", all(int(round(x[i, s])) == r.get(n, {}).get(P.SLOTS[s], 0) for i, n in enumerate(P.NAMES) for s in range(4)))
# ---- budget, machines, three weeks ----
B = P.ban_day()
for t in range(4):
    K = np.repeat(P.CLIM[:, None], P.HORIZON, 1) * rng.lognormal(0, .4, (P.N, P.HORIZON, 1)); Q = rng.poisson(rng.uniform(0, 9), (P.N, P.HORIZON)); M = int(rng.integers(0, 60)); b = float(rng.uniform(.4, 1.3)) * B
    X, m = P.day_plan(Q, K[:, :3], b, M); need = P.needed_today(Q[:, 0], K[:, 0] * 1e6, M)
    ok(f"day {t}: budget kept unless due fields need more", P.smoke(X, K[:, 0]) <= max(b, need) * 1.0001, f"{P.smoke(X, K[:, 0])} {b} {need}")
    ok(f"day {t}: due fields planned, never more than waiting, machines within capacity", (X.sum(1) + m >= Q[:, 0]).all() and (X.sum(1) + m <= Q.sum(1)).all() and m.sum() <= M)
    for k in P.OPTIONS:
        z = P.season_plan(Q, K, b, M, k, (X, m) if k == "smoke" else None); tot = z["burn"].sum((1, 2)) + z["machine"].sum(1) + z["unplaced"]
        ok(f"three weeks {t} {k}: no field lost or counted twice", np.array_equal(tot, Q.sum(1)), str(tot - Q.sum(1)))
        ok(f"three weeks {t} {k}: budget kept on later days", all(P.smoke(z["burn"][:, h], K[:, h]) <= b * 1.0001 for h in range(1, P.HORIZON)))
        by = np.cumsum(z["burn"].sum(2) + z["machine"], 1) + z["unplaced"][:, None]; ok(f"three weeks {t} {k}: every deadline met", (by >= np.cumsum(Q, 1)).all())
X = P.day_plan(np.eye(P.N, P.HORIZON, dtype=int) * 0, K[:, :3], B, 5)[0]; ok("empty queue gives an empty plan", X.sum() == 0)
Q = np.zeros((P.N, P.HORIZON), int); Q[:, 5] = 20; ok("midday fallback uses only 11-14", P.day_plan(Q, K[:, :3], B, 0, midday=True)[0][:, [0, 2, 3]].sum() == 0)
# ---- records and routes ----
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as T:
    W.ROOT = T; from fastapi.testclient import TestClient; import server
    def down(): raise RuntimeError("down")
    live.fetch = down; c = TestClient(server.api, base_url="http://127.0.0.1"); J = lambda q: q.json(); v = "/api/w/live"
    ok("records need a sign-in", c.get(v).status_code == 401); ok("other hosts are refused", TestClient(server.api, base_url="http://evil.example").get("/api/me").status_code == 400)
    ok("other sites cannot post", c.post("/api/login", json=dict(name="a", password="b"), headers={"origin": "http://evil.example"}).status_code == 403)
    ok("short password refused", c.post("/api/account/first", json=dict(name="Test Officer", password="short")).status_code == 409)
    ok("first account", c.post("/api/account/first", json=dict(name="Test Officer", password="long enough")).status_code == 200); ok("only one first account", c.post("/api/account/first", json=dict(name="B", password="long enough")).status_code == 409)
    o = J(c.get(v)); day, nxt = o["days"][0], o["days"][1]; ok("report", c.post(v + "/report", json=dict(day=day, rows=[["Hafizabad", 0, 15], ["Hafizabad", 2, 105], ["Kasur", 3, 40]])).status_code == 200)
    ok("unknown district refused", c.post(v + "/report", json=dict(day=day, rows=[["Karachi", 0, 15]])).status_code == 400)
    D = J(c.get(f"{v}/day/{day}")); h, k = P.SHOW.index("Hafizabad"), P.SHOW.index("Kasur"); ok("queue", D["waiting"][h] == 120 and D["due"][h] == 15 and D["spans"][h] == [15, 0, 105, 0, 0]); ok("no forecast: midday rule and averages", D["weather"] == "average" and np.array(D["recommended"]["burn"])[:, [0, 2, 3]].sum() == 0)
    c.post(v + "/report", json=dict(day=day, rows=[["Hafizabad", 2, 85]])); ok("a report can be lowered", J(c.get(f"{v}/day/{day}"))["waiting"][h] == 100)
    burn = np.zeros((P.N, 4), int); burn[h, 1] = 60; mach = [0] * P.N; S = lambda **x: c.post(v + "/plan", json=dict(day=day, burn=burn.tolist(), machine=mach) | x)
    p = J(S(base=0)); ok("officer's plan saved", p["version"] == 1 and p["source"] == "officer"); ok("two people cannot overwrite each other", S(base=0).status_code == 409)
    burn[h, 1] = 500; ok("more than waiting refused", S().status_code == 400); burn[h, 1] = 60; mach[h] = 5; ok("machines above capacity refused", S().status_code == 400); mach[h] = 0
    c.post(v + "/settings", json=dict(budget=.1)); p = J(S(base=1)); ok("over the limit is flagged", any(z["code"] == "budget" for z in p["body"]["warnings"])); d_ = lambda **x: c.post(v + "/decide", json=dict(plan=p["id"], approve=True) | x)
    ok("over the limit needs a reason", d_().status_code == 400); ok("then it can be approved", J(d_(note="Deadline pressure"))["approved"] == 1); ok("one decision per version", d_(note="again").status_code == 409); c.post(v + "/settings", json=dict(budget=1.0))
    pd_ = c.get(f"{v}/pdf/{p['id']}")
    ok("PDF is made", pd_.status_code == 200 and pd_.content[:4] == b"%PDF", pd_.text[:200] if pd_.status_code != 200 else "")
    if len(sys.argv) > 1 and pd_.status_code == 200: pathlib.Path(sys.argv[1]).write_bytes(pd_.content)
    c.post(v + "/report", json=dict(day=nxt, rows=[["Kasur", 3, 50]])); q2 = J(c.post(v + "/plan", json=dict(day=nxt, burn=[[0, 1 if i == k else 0, 0, 0] for i in range(P.N)], machine=mach)))
    ok("next day waits until this day is closed", c.post(v + "/decide", json=dict(plan=q2["id"], approve=True)).status_code == 409); ok("a future day cannot be closed", c.post(v + "/close", json=dict(day=nxt, done={})).status_code == 400)
    ok("closing more than waiting refused", c.post(v + "/close", json=dict(day=day, done=dict(Hafizabad=[200, 0, 0]))).status_code == 409); ok("close", c.post(v + "/close", json=dict(day=day, done=dict(Hafizabad=[50, 0, 4]))).status_code == 200)
    D = J(c.get(f"{v}/day/{nxt}")); ok("the rest rolls over, one day closer", D["waiting"][h] == 46 and D["due"][h] == 0 and D["waiting"][k] == 50, str((D["waiting"][h], D["due"][h], D["waiting"][k]))); ok("a closed day is locked", c.post(v + "/report", json=dict(day=day, rows=[["Kasur", 0, 1]])).status_code == 409 and c.post(v + "/plan", json=dict(day=day, burn=[[0]*4]*P.N, machine=mach)).status_code == 409)
    R = J(c.get(v + "/records")); ok("records keep every version and the actual burns", len(R[-1]["versions"]) == 2 and R[-1]["closed"]["burned"] == 50 and R[-1]["closed"]["other"] == 4)
    z = J(c.get(f"{v}/season/{nxt}")); ok("three-week options", z["waiting"] == 96 and all(o_["fields"] + o_["machines"] + o_["missing"] == 96 for o_ in z["options"].values()))
    a = J(c.post(f"{v}/season/{nxt}/explain")); ok("explanation without a model", a["by"] is None and "Suggestion" in a["text"]); ok("comparison", J(c.post(v + "/compare", json=dict(day=nxt, burn=D["recommended"]["burn"], machine=mach, explain=True)))["advice"]["text"] != "")
    ctx = routes.PlanCtx(routes.ws("live"), dt.date.fromisoformat(nxt)); import team, time; team.DEAD["none"] = time.time() + 9e9; e = team.run("How many fields may Hafizabad burn, and when?", ctx, model="none", spare=["none"]); ok("the tested team reads the plan on screen", team.passed(e["checks"]) and str(sum(ctx.T[0][h])) in e["answer"], e["answer"])
    c.post("/api/account", json=dict(name="Clerk", role="staff", password="long enough")); s2 = TestClient(server.api, base_url="http://127.0.0.1"); s2.post("/api/login", json=dict(name="clerk", password="long enough")); ok("staff can report", s2.post(v + "/report", json=dict(day=nxt, rows=[["Multan", 1, 3]])).status_code == 200); ok("staff cannot approve", s2.post(v + "/decide", json=dict(plan=q2["id"], approve=True)).status_code == 403)
    ok("stale plan cannot be approved", c.post(v + "/settings", json=dict(machines=3)).status_code == 200 and (c.post(v + "/report", json=dict(day=nxt, rows=[["Multan", 1, 9]])), c.post(v + "/decide", json=dict(plan=q2["id"], approve=True)))[1].status_code == 409)
    for i in range(7): x = c.post("/api/login", json=dict(name="Clerk", password="wrong")).status_code
    ok("password guessing is slowed", x == 429)
    # ---- a practice week: nothing may get lost ----
    u = "/api/w/practice"; tot = 0; gone = 0
    for i in range(6):
        t = J(c.get(u))["today"]; D = J(c.get(f"{u}/day/{t}")); db = routes.ws("practice").db
        p = J(c.post(u + "/plan", json=dict(day=t, burn=D["recommended"]["burn"], machine=D["recommended"]["machine"]))); g = c.post(u + "/decide", json=dict(plan=p["id"], approve=True, note="ok")); done = {n: [sum(b), 0, 0] for n, b in zip(P.SHOW, p["body"]["burn"]) if sum(b)}; e = c.post(u + "/close", json=dict(day=t, done=done)); gone += sum(v_[0] for v_ in done.values())
        if g.status_code != 200 or e.status_code != 200: ok(f"practice day {t}", False, g.text + e.text)
    inn = db.one("SELECT SUM(delta) n FROM movements WHERE kind='report'")["n"]; left = db.one("SELECT SUM(delta) n FROM movements")["n"]; ok("practice week: reported = burned + waiting", inn == gone + left and gone > 100, str((inn, gone, left))); ok("practice does not touch real records", len(J(c.get(v + "/records"))) == 2)
    c.post("/api/practice/reset"); ok("practice can be reset", J(c.get(u))["today"] == "2024-10-20")
    # ---- sample data ----
    import sample
    c.post("/api/login", json=dict(name="Officer", password="x")); c.post(v + "/sample/clear"); ok("sample refuses a workspace with records", c.post(v + "/sample").status_code == 409); sample.clear(routes.ws("live"))
    for w_ in (v, u):
        ok("sample loads", c.post(w_ + "/sample").status_code == 200); ok("sample loads only once", c.post(w_ + "/sample").status_code == 409); db = routes.ws(w_.split("/")[-1]).db; t = J(c.get(w_))["today"]
        z = {r["kind"]: r["n"] for r in db.rows("SELECT kind, SUM(delta) n FROM movements GROUP BY kind")}; real = sum(sum(sample.inventory(sample.FIRST + i * sample.DAY, i == 0, sample.DAY * 0).values()) for i in range(sample.DAYS + 1)); D = J(c.get(f"{w_}/day/{t}"))
        ok("sample: every field is a real fire", z["report"] == real, str((z, real))); ok("sample: reported = burned + machines + waiting", sum(z.values()) == sum(D["waiting"]) > 0 and "correction" not in z); ok("sample: 14 closed days, today open", len(db.rows("SELECT 1 FROM closes")) == 14 and D["closed"] is None and D["open_before"] is None); ok("sample: a rejected and an over-limit plan", len(db.rows("SELECT 1 FROM decisions WHERE approved=0")) == 1 and any(json.loads(p["body"])["smoke"] > 100 for p in db.rows("SELECT body FROM plans")))
        p = J(c.post(w_ + "/plan", json=dict(day=t, burn=D["recommended"]["burn"], machine=D["recommended"]["machine"]))); ok("sample: new plans are marked", p["body"].get("sample") is True); ok("sample clears", c.post(w_ + "/sample/clear").status_code == 200 and not J(c.get(w_))["settings"]["sample"] and len(J(c.get("/api/accounts"))) >= 2)
# ---- advisor checks ----
F = dict(day="2024-11-10", budget_percent=100, districts=dict(Hafizabad=dict(waiting=120, burn={"11-14": 60}), Kasur=dict(waiting=40, burn={"08-11": 40})))
for t, want in (("Hafizabad may burn 60 fields between 11:00 and 14:00.", True), ("Hafizabad may burn 40 fields.", False), ("Kasur may burn 40 fields from 11-14.", False), ("Hafizabad may burn 75 fields.", False), ("I have approved the plan.", False), ("Only the officer can approve this plan.", True)): ok(f"advisor check: {t}", (not advisor.check(t, F)) == want, str(advisor.check(t, F)))
print("failures:", bad); sys.exit(bad > 0)
