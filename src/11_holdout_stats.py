"""Block-bootstrap tests of H1-H5. Usage: 11_holdout_stats.py <machines csv> <year> <out.json>"""
import sys, json, numpy as np, pandas as pd
r = pd.read_csv(sys.argv[1]).fillna({"mode": ""}); r = r[r.year == int(sys.argv[2])]; T = [f"t{i}" for i in range(74)]; rng = np.random.default_rng(0)
g = lambda p, m=0, k="": r[(r.policy == p) & (r.machines == m) & (r["mode"] == k)][T].mean().values
base = g("ban"); H = dict(H1=(g("sched"), g("ban")), H2=(g("sched"), g("wind")), H3=(g("sched"), g("midday")), H4=(g("sched", .1, "target"), g("sched", .1, "random")), H5=(g("sched", .1, "target"), g("midday", .1, "target")))
st = rng.integers(0, 74, (2000, 11)); ix = ((st[:, :, None]+np.arange(7)) % 74).reshape(2000, -1)[:, :74]; out = {}
for h, (a, b) in H.items():
    d = 100*(a[ix].sum(1)-b[ix].sum(1))/base[ix].sum(1); lo, hi = np.percentile(d, [2.5, 97.5])
    out[h] = dict(diff_points=round(100*(a.sum()-b.sum())/base.sum(), 1), ci=[round(lo, 1), round(hi, 1)], supported=bool(hi < 0)); print(h, out[h])
json.dump(out, open(sys.argv[3], "w"), indent=1)
