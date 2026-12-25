"""Frozen design on five seasons that were never opened before (see results/PROTOCOL_EXTENSION.md). Usage: 21_more_seasons.py check | score [seeds]
sim.py is imported unchanged; only its fire list is extended here, and the planner follows the 2023 branch (two-day-old weather as the forecast)."""
import sys, json, itertools, hashlib, re, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
YS = (2018, 2019, 2020, 2021, 2022); T = [f"t{i}" for i in range(74)]; OUT = "results/more_seasons.csv"
FROZEN = dict(aware=True, blend=.7, smooth_km=0, hold=True)
C = [("none", 0, ""), ("ban", 0, ""), ("wind", 0, ""), ("midday", 0, ""), ("sched", 0, "")]+[(p, .1, k) for p in ("midday", "sched") for k in ("random", "target")]
def load():
    f = pd.read_csv("data/ext/fires.csv"); f = f[f.type == 0]; f["d"] = [sim._ix.get(k, -1) for k in zip(f.country, f.district)]; f = f[f.d >= 0]; f["y"] = f.acq_date.str[:4].astype(int)
    f["t"] = (pd.to_datetime(f.acq_date)-pd.to_datetime(f.y.astype(str)+"-10-01")).dt.days; return f[f.t < sim.ND]
_cache = {}
def ready():
    if "f" not in _cache: _cache["f"] = load(); _cache["old"] = sim._f; sim._f = pd.concat([_cache["old"], _cache["f"]])
def planner(y):
    a = sim.loadK(y)[0]; o = sim.slot_means(y); G = np.concatenate([np.repeat(o[:, None], 2, 1), a[:, :-2]], 1); return (lambda t, h: np.repeat(G[:, t:t+1], h, 1)), o.min(1)
def wind_away(y):
    """The 2023 rule: weather of two days earlier. District centroids come from the development seasons only."""
    p = []
    for k in range(0, 88, 22): p += json.load(open(f"data/ext/era5/{y}_{k}.json"))
    sp = np.array([q["hourly"]["wind_speed_100m"] for q in p], float); di = np.radians(np.array([q["hourly"]["wind_direction_100m"] for q in p], float))
    u, v = [w.reshape(88, -1, 24)[:, :, 6:12].mean(2) for w in (-sp*np.sin(di), -sp*np.cos(di))]; out = np.zeros((len(sim.D), sim.ND), bool)
    f = _cache["old"]
    for d, r in f[f.y < 2025].groupby("d")[["latitude", "longitude"]].mean().iterrows():
        i = int(np.clip(round((r.latitude-29.5)/.5), 0, 7))*11+int(np.clip(round((r.longitude-72)/.5), 0, 10))
        w = u[i, :sim.ND]*(74.34-r.longitude)*.85+v[i, :sim.ND]*(31.55-r.latitude) < 0; out[d] = np.concatenate([w[:1], w[:1], w[:-2]])
    return out
def job(a):
    (pol, m, k), y, s = a; ready(); kp, kc = planner(y) if pol == "sched" else (None, None)
    R = sim.run(pol, y, kp, kc, s, sim.rule_table(), sim.PK, wind_away(y) if pol == "wind" else None, Kmean=sim.slot_means(y), mfrac=m, mmode=k or "target", **FROZEN)
    e = (R["E"]*sim.loadK(y)[1]).sum(2)[sim.PK].sum(0); return dict(policy=pol, machines=m, mode=k, year=y, seed=s, pak=e.sum(), burned=R["E"][sim.PK].sum(), unauth=R["unauth"], **{f"t{i}": v for i, v in enumerate(e)})
def check():
    """The copied planner and wind rule must give the 2023 numbers of sim.py exactly."""
    a, b = sim.planner("forecast", 2023), planner(2023); assert all(np.array_equal(a[0](t, 3), b[0](t, 3)) for t in range(70)) and np.array_equal(a[1], b[1])
    ready(); g = globals(); o = open; print("planner identical for 2023")
    import shutil, os
    for k in range(0, 88, 22): shutil.copy(f"data/era5/2023_{k}.json", f"data/ext/era5/2023_{k}.json")
    w = wind_away(2023); [os.remove(f"data/ext/era5/2023_{k}.json") for k in range(0, 88, 22)]; sim._f = _cache["old"]; assert np.array_equal(w, sim.wind_away(2023)); print("wind rule identical for 2023")
def score(n):
    want = re.search(r"sim\.py: (\w+)", open("results/PROTOCOL_EXTENSION.md").read())[1]; assert hashlib.sha256(open("src/sim.py", "rb").read()).hexdigest() == want, "sim.py changed"
    with ProcessPoolExecutor(4) as x: r = pd.DataFrame(x.map(job, itertools.product(C, YS, range(n)), chunksize=4))
    r.to_csv(OUT, index=False); stats(r)
def stats(r):
    r = r.fillna({"mode": ""}); g = r.groupby(["policy", "machines", "mode", "year"])[T].mean(); S = lambda k: np.stack([g.loc[(*k, y)].values for y in YS])       # season x day
    ban, wind, mid, sch = [S((p, 0., "")) for p in ("ban", "wind", "midday", "sched")]; st, sr, mt = S(("sched", .1, "target")), S(("sched", .1, "random")), S(("midday", .1, "target"))
    L = {"No control": S(("none", 0., "")), "Wind rule": wind, "Midday rule": mid, "Agentic schedule": sch, "Midday rule + targeted machines": mt, "Agentic schedule + random machines": sr, "Agentic schedule + targeted machines": st}
    tab = pd.DataFrame({k: 100*(v.sum(1)/ban.sum(1)-1) for k, v in L.items()}, index=YS).T; tab["mean"] = tab.mean(axis=1); print(tab.round(1).to_string()); tab.to_csv("results/more_seasons_table.csv")
    rng = np.random.default_rng(0); ix = ((rng.integers(0, 74, (5, 2000, 11))[..., None]+np.arange(7)) % 74).reshape(5, 2000, -1)[..., :74]; bs = lambda v: np.stack([v[i][ix[i]].sum(1) for i in range(5)])      # season x draw
    def test(a, b): d = (100*(bs(a)-bs(b))/bs(ban)).mean(0); e = 100*(a.sum(1)-b.sum(1))/ban.sum(1); return dict(diff_points=round(e.mean(), 1), ci=[round(float(q), 1) for q in np.percentile(d, [2.5, 97.5])], by_season=[round(float(q), 1) for q in e])
    H = dict(E1=test(sch, ban), E2=test(sch, wind), E3=test(sch, mid), E4=test(st, sr), E5=test(st, mt))
    for h in H.values(): h["supported"] = h["ci"][1] < 0
    q = test(mid, sch); q["supported"] = q["ci"][1] < 5; H["E6"] = q; H["midday_vs_ban"] = test(mid, ban)
    json.dump(H, open("results/more_seasons_tests.json", "w"), indent=1); [print(k, v) for k, v in H.items()]
if __name__ == "__main__":
    a = sys.argv[1]
    if a == "check": check()
    if a == "score": score(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
    if a == "stats": stats(pd.read_csv(OUT))
