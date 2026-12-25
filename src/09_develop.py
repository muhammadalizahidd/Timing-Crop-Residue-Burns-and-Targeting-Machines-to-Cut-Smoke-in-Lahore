"""Design search on the DEVELOPMENT seasons only (2023, 2024). 2025 is never opened here."""
import sys, itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
C = [("midday", {}), ("ban", {})]+[("sched", dict(blend=b, smooth_km=k, hold=h, aware=True)) for b in (.3, .5, .7, .85) for k in (0, 40) for h in (True, False)]
def job(a):
    (pol, o), y, s = a; kp, kc = sim.planner("forecast", y) if pol == "sched" else (None, None)
    R = sim.run(pol, y, kp, kc, s, sim.rule_table(), sim.PK, Kmean=sim.slot_means(y), **o); e = (R["E"]*sim.loadK(y)[1]).sum(2)[sim.PK].sum(0)
    return dict(design=pol+(f" blend={o['blend']} smooth={o['smooth_km']} hold={o['hold']}" if o else ""), year=y, seed=s, pak=e.sum(), peak=np.sort(e)[-7:].mean())
if __name__ == "__main__":
    with ProcessPoolExecutor(7) as x: r = pd.DataFrame(x.map(job, itertools.product(C, (2023, 2024), range(6)), chunksize=4))
    r.to_csv("results/development_grid.csv", index=False)
    for c in ("pak", "peak"): b = r[r.design == "ban"].set_index(["year", "seed"])[c]; r[c] = [100*(p/b.loc[(y, s)]-1) for p, y, s in zip(r[c], r.year, r.seed)]
    t = r.pivot_table(index="design", columns="year", values=["pak", "peak"]).round(1); t["mean_pak"] = t["pak"].mean(axis=1); print(t.sort_values("mean_pak").to_string())
