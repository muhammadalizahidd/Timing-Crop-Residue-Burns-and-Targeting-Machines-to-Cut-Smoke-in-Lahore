"""Exploratory (after scoring): how much could the model overstate late-day smoke before the midday rule stops beating the ban? All eight seasons, rule-based farmers."""
import sys, json, importlib, itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src"); import sim; m = importlib.import_module("21_more_seasons")
F = (1, .75, .5, .25, .15, .1, 0)
def job(a):
    p, y, s = a
    if y < 2023: m.ready()
    R = sim.run(p, y, None, None, s, sim.rule_table(), sim.PK, Kmean=sim.slot_means(y), **m.FROZEN); return dict(policy=p, year=y, seed=s, **{f"s{i}": v for i, v in enumerate((R["E"]*sim.loadK(y)[1])[sim.PK].sum((0, 1)))})
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as x: r = pd.DataFrame(x.map(job, itertools.product(("ban", "midday"), range(2018, 2026), range(5))))
    g = r.groupby(["policy", "year"])[["s0", "s1", "s2", "s3"]].mean(); out = {}
    def chg(w): b, q = (g.loc[p].values @ np.array(w) for p in ("ban", "midday")); return 100*(q/b-1)
    for name, w in (("evening", lambda f: (1, 1, 1, f)), ("afternoon_and_evening", lambda f: (1, 1, f, f))):
        out[name] = {str(f): [round(float(chg(w(f)).mean()), 1), round(float(chg(w(f)).max()), 1)] for f in F}
        z = np.linspace(1, 0, 1001); c = np.array([chg(w(f)).mean() for f in z]); out[name]["break_even"] = round(float(z[np.argmax(c >= 0)]), 3) if (c >= 0).any() else None
    b = g.loc["ban"]; out["ban_share_by_slot"] = [round(float(v), 1) for v in (100*b.div(b.sum(1), axis=0)).mean()]
    json.dump(out, open("results/break_even.json", "w"), indent=1); print(json.dumps(out, indent=0))
