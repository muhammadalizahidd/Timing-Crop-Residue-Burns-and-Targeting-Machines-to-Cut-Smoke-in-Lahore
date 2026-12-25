"""Total Lahore crop-smoke exposure (Pakistani + Indian fires) when only Pakistan, or both sides, follow the policy. Frozen design."""
import sys, itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
def job(a):
    p, sc, y, s = a; kp, kc = sim.planner("forecast", y) if p == "sched" else (None, None)
    R = sim.run(p, y, kp, kc, s, sim.rule_table(), sim.PK if sc == "PAK" else None, sim.wind_away(y) if p == "wind" else None, Kmean=sim.slot_means(y), aware=True, blend=.7)
    return dict(policy=p, scope=sc, year=y, seed=s, total=(R["E"]*sim.loadK(y)[1]).sum())
if __name__ == "__main__":
    with ProcessPoolExecutor(7) as x: r = pd.DataFrame(x.map(job, itertools.product(["ban", "wind", "midday", "sched"], ["PAK", "BOTH"], (2023, 2024, 2025), range(6)), chunksize=4))
    b = r[r.policy == "ban"].groupby(["scope", "year"]).total.mean(); g = r.groupby(["policy", "scope", "year"]).total.mean().reset_index(); g["chg"] = [100*(t/b[(s, y)]-1) for t, s, y in zip(g.total, g.scope, g.year)]
    g.to_csv("results/cross_border.csv", index=False); print(g.pivot_table(index=["scope", "policy"], columns="year", values="chg").round(1).to_string())
