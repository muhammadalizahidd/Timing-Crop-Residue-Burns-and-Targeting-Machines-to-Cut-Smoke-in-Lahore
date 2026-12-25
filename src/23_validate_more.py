"""Modelled smoke against measured PM2.5 for all seasons with data (rules in results/PROTOCOL_EXTENSION.md). V2: after removing stagnant air and a linear trend."""
import glob, json, numpy as np, pandas as pd
from scipy.stats import rankdata, spearmanr
W = np.array([.10, .25, .40, .25]); LAG = np.array([[0, 0, 1, 1], [0, 1, 1, 2], [0, 1, 1, 2], [0, 1, 1, 2]])       # as in 04_validate.py
D = pd.read_csv("data/districts.csv"); ix = {(r.country, r.district): i for i, r in D.iterrows()}; pk = (D.country == "PAK").values
f = pd.concat([pd.read_csv("data/fires.csv"), pd.read_csv("data/ext/fires.csv")]); f = f[f.type == 0]
p = pd.concat(pd.read_csv(x) for x in glob.glob("data/pm25/*.csv")+glob.glob("data/ext/pm25/*.csv") if len(open(x).read().strip()) > 9); p = p[(p.parameter == "pm25") & (p.value > 0)]; p["day"] = p.datetime.str[:10]
g = p.groupby("day").value.agg(["mean", "count"]); pm = g[g["count"] >= 18]["mean"]
def partial(a, b, Z):
    X = np.column_stack([np.ones(len(a))]+[rankdata(z) for z in Z]); r = [rankdata(v)-X@np.linalg.lstsq(X, rankdata(v), rcond=None)[0] for v in (a, b)]; return float(np.corrcoef(*r)[0, 1])
S = {}; out = {}
for y in range(2018, 2026):
    days = pd.date_range(f"{y}-10-01", periods=74).strftime("%Y-%m-%d"); di = {d: i for i, d in enumerate(days)}; E = np.zeros((len(D), 74)); q = f[f.acq_date.str[:4] == str(y)]
    for c, d, a in zip(q.country, q.district, q.acq_date):
        if (c, d) in ix and a in di: E[ix[c, d], di[a]] += 1
    A = np.load(f"data/K_{y}.npz")["A"]; s = np.zeros(76); src = E[:, :, None, None]*A[..., :4]*W[None, None, :, None]
    for sl in range(4):
        for b in range(4):
            for t in range(74): s[t+LAG[sl, b]] += src[:, t, sl, b].sum()
    m = [r for k in range(0, 88, 22) for r in json.load(open(f"data/{'ext/' if y < 2023 else ''}era5/{y}_{k}.json"))]; pt = min(m, key=lambda r: abs(r["latitude"]-31.5)+abs(r["longitude"]-74.5))["hourly"]
    vent = (np.array(pt["wind_speed_100m"], float)*np.array(pt["boundary_layer_height"], float)).reshape(-1, 24).mean(1)[:74]
    x = pd.DataFrame(dict(smoke=s[:74], stag=1/vent, t=np.arange(74), fires=E.sum(0)), index=days).join(pm.rename("pm")).dropna(); share = float(src[pk].sum()/src.sum())
    out[y] = dict(days=len(x), pak_share_of_smoke=round(share, 3), pak_share_of_fires=round(float(E[pk].sum()/E.sum()), 3))
    if len(x) >= 30: S[y] = x; out[y].update(smoke=round(float(spearmanr(x.smoke, x.pm)[0]), 3), stagnation=round(float(spearmanr(x.stag, x.pm)[0]), 3), partial=round(partial(x.smoke, x.pm, [x.stag, x.t]), 3))
rng = np.random.default_rng(0)
def boot(fn):
    v = []
    for _ in range(2000):
        z = []
        for x in S.values(): n = len(x); i = ((rng.integers(0, n, n//7+1)[:, None]+np.arange(7)) % n).ravel()[:n]; z.append(fn(x.iloc[i]))
        v.append(np.mean(z))
    return [round(float(q), 3) for q in np.percentile(v, [2.5, 97.5])]
v1 = lambda x: spearmanr(x.smoke, x.pm)[0]; v2 = lambda x: partial(x.smoke.values, x.pm.values, [x.stag.values, x.t.values])
out["mean"] = dict(seasons=len(S), V1=round(float(np.mean([v1(x) for x in S.values()])), 3), V1_ci=boot(v1), V2=round(float(np.mean([v2(x) for x in S.values()])), 3), V2_ci=boot(v2))
new = {y: x for y, x in S.items() if y < 2023}; keep = S; S = new; out["mean_new_seasons"] = dict(seasons=len(S), V1=round(float(np.mean([v1(x) for x in S.values()])), 3), V1_ci=boot(v1), V2=round(float(np.mean([v2(x) for x in S.values()])), 3), V2_ci=boot(v2))
json.dump(out, open("results/validation_more.json", "w"), indent=1); [print(k, v) for k, v in out.items()]
