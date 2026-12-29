"""Sample data for both workspaces: two past weeks that went through the real rules, plus the fields waiting now.
Real: the fires (NASA VIIRS, autumn 2024, one fire = one field) and the archived forecasts. Assumed: when a field is ready and due (the paper's inventory).
Simulated: the officers' decisions and which fields burned (daily risk from the paper's farmer rules)."""
import datetime as dt, json, sqlite3, numpy as np, planner as P, store, sim, tools

WHO, OFFICER, STAFF = "Sample data", "Sample officer", "Sample district staff"
FIRST, DAYS = dt.date(2024, 10, 13), 14; OCT1 = dt.date(2024, 10, 1); iso = lambda d: d.isoformat(); DAY = dt.timedelta(1)
REPLAY = "2024 replay"                                                       # the name practice uses for its own daily reports


def on(w): return bool(w.db.settings().get("sample"))
def clear(w):
    """Empties the workspace but never the accounts. A copy of the file is kept first."""
    p = w.db.path.parent / "backups"; p.mkdir(exist_ok=True); a, b = sqlite3.connect(w.db.path), sqlite3.connect(p / f"{w.kind}_before_clear_{dt.datetime.now():%Y%m%d_%H%M%S}.db")
    try: a.backup(b)
    finally: a.close(); b.close()
    with w.db.open(True) as c:
        for t in ("closes", "decisions", "plans", "movements", "settings"): c.execute(f"DELETE FROM {t}")          # downloaded forecasts are real and stay


def inventory(d24, first, shift):
    """Fields that become ready on a day of 2024 (on the first day: all that are waiting), as {(district, deadline): fields}."""
    F, t = tools.F, (d24 - OCT1).days; m = sim.PK[F["d"]] & ((F["ready"] <= t) & (F["dead"] >= t) & (F["obs"] >= t) if first else F["ready"] == t); pos = {j: i for i, j in enumerate(P.IDX)}; g = {}
    for d, x in zip(F["d"][m], F["dead"][m]): k = (P.SHOW[pos[d]], iso(OCT1 + dt.timedelta(int(max(x, t))) + shift)); g[k] = g.get(k, 0) + 1
    return g


def load(w):
    import routes
    db = w.db
    if on(w): raise store.Conflict("The sample data is already loaded.")
    if db.one("SELECT 1 FROM movements WHERE who<>? LIMIT 1", REPLAY) or db.one("SELECT 1 FROM plans LIMIT 1"): raise store.Conflict("This workspace already has records. Sample data can only be loaded into an empty one.")
    if w.kind == "practice": clear(w)
    today = FIRST + DAYS * DAY if w.kind == "practice" else w.today(); shift = today - (FIRST + DAYS * DAY); rng = np.random.default_rng(7); db.set(WHO, sample=True)
    for i in range(DAYS + 1):
        d24 = FIRST + i * DAY; d = d24 + shift; s = iso(d); reporter = REPLAY if w.kind == "practice" else WHO
        with db.open(True) as c:
            for (n, x), k in sorted(inventory(d24, i == 0, shift).items()): db.move(c, s, n, x, k, "report", reporter)
        if i == DAYS: break
        if i == 5: db.set(OFFICER, machines=25)
        t = (d24 - OCT1).days; K = np.repeat(P.CLIM[:, None], P.HORIZON, 1); K[:, :3] = P.blend(tools._kp(t, 3)[P.IDX]); q = w.queue(d); z = db.settings(); R = P.day_plan(q, K[:, :3], z["budget"] * P.ban_day(), z["machines"], midday=False)
        X, M = (a.copy() for a in R); note, src = "Checked with the districts", "optimizer"
        if i == 3:                                                            # first version rejected, then the optimizer's plan
            B = np.zeros_like(X); B[:, 2] = X.sum(1); db.save_plan(s, "officer", routes.plan_body(q, B, M, K[:, 0], z, "forecast", R), "", STAFF); db.decide(db.latest(s)["id"], False, "Too many fields after 2 pm. Use the cleanest hours.", OFFICER)
        if i == 7: j = int(X.sum(1).argmax()); b = int(X[j].argmax()); m = int(X[j, b] * .15); X[j, b] -= m; src, note = "officer", f"{P.SHOW[j]}: {m} fields fewer, the district asked for more time"
        if i == 0: X[:, P.MIDDAY] += np.maximum(0, q.sum(1) - M - X.sum(1)); src, note = "officer", "Over the limit: many fields were already waiting on the first day"
        db.save_plan(s, src, routes.plan_body(q, X, M, K[:, 0], z, "forecast", R), "", STAFF); db.decide(db.latest(s)["id"], True, note, OFFICER)
        burned = rng.binomial(X.sum(1), .96); other = rng.binomial(np.maximum(0, q.sum(1) - X.sum(1) - M), P.RISK)
        db.close(s, {P.SHOW[j]: [int(burned[j]), int(M[j]), int(other[j])] for j in range(P.N) if burned[j] or M[j] or other[j]}, STAFF)
        with db.open(True) as c:                                              # sample rows carry the time of the day they describe
            for tb, col, h in (("movements", "day", "08:10"), ("plans", "day", "08:30"), ("closes", "day", "18:40")): c.execute(f"UPDATE {tb} SET at=? WHERE {col}=?", (f"{s} {h}:00", s))
            c.execute("UPDATE decisions SET at=? WHERE plan IN (SELECT id FROM plans WHERE day=?)", (f"{s} 09:05:00", s))
    return dict(ok=True, today=str(today), waiting=int(w.queue(today).sum()))
