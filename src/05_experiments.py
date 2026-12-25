"""Main scenario comparison. Usage: python 05_experiments.py <rule|path to LLM table .npy> <outfile> [seeds]"""
import sys, itertools, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
def job(a):
    pol, plan, year, scope, seed, tab = a
    T = sim.rule_table() if tab == "rule" else np.load(tab); Kt = sim.loadK(year)[1]
    base = plan.split("+")[0]; kp, kc = sim.planner(base, year) if pol == "sched" else (None, None)
    ctrl = sim.PK if scope == "PAK" else np.ones(len(sim.D), bool)
    R = sim.run(pol, year, kp, kc, seed, T, ctrl, sim.wind_away(year) if pol == "wind" else None,
                aware="+aware" in plan, blend=0.5 if "+blend" in plan else 0.0, Kmean=sim.slot_means(year))
    X = (R["E"]*Kt).sum(2); day = X.sum(0)
    return dict(policy=pol+("" if pol != "sched" else "_"+plan), year=year, scope=scope, seed=seed, exposure=X.sum(), pak=X[sim.PK].sum(), ind=X[~sim.PK].sum(),
                peak=np.sort(day)[-7:].mean(), burned=R["burned"], burned_pak=R["E"][sim.PK].sum(), mach=int(R["mach"]), unauth=R["unauth"], uncleared=int(R["left"]))
if __name__ == "__main__":
    tab, out = sys.argv[1], sys.argv[2]; S = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    P = [("none", ""), ("ban", ""), ("wind", ""), ("midday", ""), ("sched", "clim"), ("sched", "forecast"), ("sched", "forecast+aware"), ("sched", "forecast+blend"), ("sched", "forecast+aware+blend"), ("sched", "perfect"), ("sched", "perfect+aware")]
    jobs = [(p, q, y, s, k, tab) for (p, q), y, s, k in itertools.product(P, (2023, 2024), ("PAK", "BOTH"), range(S))]
    with ProcessPoolExecutor(8) as ex: r = pd.DataFrame(ex.map(job, jobs, chunksize=4))
    r.to_csv(out, index=False)
    b = r[r.policy == "ban"].set_index(["year", "scope", "seed"])
    for c in ("exposure", "pak", "peak"): r[c+"_chg"] = [100*(v/b.loc[(y, s, k), c]-1) for v, y, s, k in zip(r[c], r.year, r.scope, r.seed)]
    print(r.groupby(["scope", "year", "policy"])[["exposure_chg", "pak_chg", "peak_chg", "burned_pak", "mach", "unauth", "uncleared"]].mean().round(2).to_string())
    print("sd", r.groupby(["scope", "year", "policy"]).exposure_chg.std().max())
