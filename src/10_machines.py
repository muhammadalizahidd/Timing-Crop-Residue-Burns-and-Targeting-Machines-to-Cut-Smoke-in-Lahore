"""Timing plus machine targeting. Usage: 10_machines.py <years,comma> <out.csv> <seeds> [table]"""
import sys, itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
FROZEN = dict(aware=True, blend=.7, smooth_km=0, hold=True)
C = [("ban", 0, ""), ("wind", 0, ""), ("midday", 0, ""), ("sched", 0, "")]+[(p, m, k) for p in ("ban", "midday", "sched") for m in (.05, .10, .20) for k in ("random", "target")]
def job(a):
    (pol, m, k), y, s, tab = a; kp, kc = sim.planner("forecast", y) if pol == "sched" else (None, None); T = sim.rule_table() if tab == "rule" else np.load(tab)
    R = sim.run(pol, y, kp, kc, s, T, sim.PK, sim.wind_away(y) if pol == "wind" else None, Kmean=sim.slot_means(y), mfrac=m, mmode=k or "target", **FROZEN)
    e = (R["E"]*sim.loadK(y)[1]).sum(2)[sim.PK].sum(0); return dict(policy=pol, machines=m, mode=k, year=y, seed=s, pak=e.sum(), peak=np.sort(e)[-7:].mean(), burned=R["E"][sim.PK].sum(), unauth=R["unauth"], **{f"t{i}": v for i, v in enumerate(e)})
if __name__ == "__main__":
    ys, out, n = [int(v) for v in sys.argv[1].split(",")], sys.argv[2], int(sys.argv[3]); tab = sys.argv[4] if len(sys.argv) > 4 else "rule"
    with ProcessPoolExecutor(8) as x: r = pd.DataFrame(x.map(job, itertools.product(C, ys, range(n), [tab]), chunksize=4))
    r.to_csv(out, index=False)
    for c in ("pak", "peak"): b = r[(r.policy == "ban") & (r.machines == 0)].set_index(["year", "seed"])[c]; r[c+"_chg"] = [100*(p/b.loc[(y, s)]-1) for p, y, s in zip(r[c], r.year, r.seed)]
    print(r.pivot_table(index=["policy", "machines", "mode"], columns="year", values=["pak_chg", "peak_chg"], sort=False).round(1).to_string())
