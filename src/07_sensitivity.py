"""Does the ranking survive the assumptions? Pakistan-only control. Usage: 07_sensitivity.py <rule|table.npy> <out.csv> [seeds]"""
import sys, itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim
EV = {"late": sim.W_EVADE, "same_as_free": sim.W_FREE, "midday_heavy": np.array([.10, .45, .35, .10])}
CASES = [("base", {})]+[(f"ban/unauthorised timing: {k}", dict(ev=k)) for k in ("same_as_free", "midday_heavy")]+[(f"notice reach {int(r*100)}%", dict(reach=r)) for r in (.25, .5, .75)]+[("mixing-height floor 300 m", dict(h300=1))]+[(f"ban obeyed by {int(c*100)}% of burners", dict(obey=c)) for c in (.25, .5, .75)]
def job(a):
    (name, o), (pol, plan), y, s, tab = a; T = sim.rule_table() if tab == "rule" else np.load(tab)
    K = np.load(f"data/K_{y}_h300.npz")["K"].astype(float) if o.get("h300") else sim.loadK(y)[1]
    kp, kc = sim.planner("forecast", y) if pol == "sched" else (None, None)
    R = sim.run(pol, y, kp, kc, s, T, sim.PK, sim.wind_away(y) if pol == "wind" else None, aware=True, blend=.7, Kmean=sim.slot_means(y), reach=o.get("reach", 1.0), W_ev=EV[o.get("ev", "late")])
    e = (R["E"]*K).sum(2)[sim.PK].sum()*(1-o.get("obey", 0) if pol == "ban" else 1)
    return dict(case=name, policy="agentic schedule" if pol == "sched" else pol, year=y, seed=s, pak=e)
if __name__ == "__main__":
    tab, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 5
    J = list(itertools.product(CASES, [("ban", ""), ("none", ""), ("wind", ""), ("midday", ""), ("sched", "x")], (2023, 2024, 2025), range(n), [tab]))
    with ProcessPoolExecutor(8) as x: r = pd.DataFrame(x.map(job, J, chunksize=5))
    b = r[r.policy == "ban"].set_index(["case", "year", "seed"]).pak; r["chg"] = [100*(p/b.loc[(c, y, s)]-1) for p, c, y, s in zip(r.pak, r.case, r.year, r.seed)]
    r.to_csv(out, index=False); print(r[r.policy != "ban"].pivot_table(index="case", columns=["year", "policy"], values="chg", sort=False).round(1).to_string())
